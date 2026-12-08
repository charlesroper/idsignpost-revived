"""Decisions-based Tag classification, deterministic selection and cache."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from idsignpost.cost import SessionCostTracker
from idsignpost.export import atomic_write
from idsignpost.gemini_finder import BACKOFF, MAX_ATTEMPTS, _retryable
from idsignpost.models import CatalogEntry
from idsignpost.taxonomy import (
    FALLBACK_TAXON_LABEL,
    Taxonomy,
    TaxonomyTag,
)

DEFAULT_TAG_MODEL = "gemini-decision-1"
DEFAULT_TAG_CONCURRENCY = 10
DEFAULT_TAG_CACHE_FILE = ".tag_cache.json"
TAXON_MIN_PROBABILITY = 0.50
TAXON_MAX_TAGS = 3
HABITAT_MIN_PROBABILITY = 0.65
HABITAT_MAX_TAGS = 2
TAG_INPUT_FIELDS = (
    "title",
    "description",
    "authors",
    "keywords",
    "available_as",
    "comment_body",
)


@dataclass(frozen=True, slots=True)
class TagDecision:
    """Calibrated probabilities and usage from one Decisions API call."""

    probabilities: dict[str, float]
    prompt_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    thinking_tokens: int = 0
    tool_use_prompt_tokens: int = 0


class Decider(Protocol):
    async def decide(
        self, entry: CatalogEntry, tags: Sequence[TaxonomyTag], *, model: str
    ) -> TagDecision: ...


def _canonical_json(payload: Any) -> str:
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def entry_content_hash(entry: CatalogEntry) -> str:
    """Hash only the Catalog Entry fields used as tagging input."""
    payload = {field: getattr(entry, field) for field in TAG_INPUT_FIELDS}
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def taxonomy_hash(taxonomy: Taxonomy) -> str:
    """Hash the active Taxonomy so changed labels or descriptions miss the cache."""
    payload = taxonomy.model_dump(mode="json")
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def tag_cache_key(entry: CatalogEntry, taxonomy: Taxonomy) -> str:
    """Return the cache key for one entry and the active taxonomy."""
    return f"{entry_content_hash(entry)}:{taxonomy_hash(taxonomy)}"


def _score(probabilities: Mapping[str, float], label: str) -> float:
    value = probabilities.get(label)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return -1.0
    score = float(value)
    if not math.isfinite(score):
        return -1.0
    return min(1.0, max(0.0, score))


def _ranked(
    tags: Sequence[TaxonomyTag], probabilities: Mapping[str, float]
) -> list[tuple[float, int, TaxonomyTag]]:
    ranked = [
        (_score(probabilities, tag.label), index, tag) for index, tag in enumerate(tags)
    ]
    return sorted(ranked, key=lambda item: (-item[0], item[1]))


def _above_threshold(
    tags: Sequence[TaxonomyTag],
    probabilities: Mapping[str, float],
    minimum: float,
    limit: int,
) -> list[TaxonomyTag]:
    ranked = _ranked(tags, probabilities)
    return [item[2] for item in ranked if item[0] >= minimum][:limit]


def select_tags(taxonomy: Taxonomy, probabilities: Mapping[str, float]) -> list[str]:
    """Select 1 to 3 taxon and 0 to 2 habitat Tags deterministically."""
    taxon_tags = [tag for tag in taxonomy.tags if tag.facet == "taxon"]
    habitat_tags = [tag for tag in taxonomy.tags if tag.facet == "habitat"]

    chosen = _above_threshold(
        taxon_tags,
        probabilities,
        TAXON_MIN_PROBABILITY,
        TAXON_MAX_TAGS,
    )
    if not chosen and taxon_tags:
        best_score, _, best = _ranked(taxon_tags, probabilities)[0]
        if best_score >= 0.0:
            chosen = [best]
        else:
            chosen = [tag for tag in taxon_tags if tag.label == FALLBACK_TAXON_LABEL][
                :1
            ]

    chosen.extend(
        _above_threshold(
            habitat_tags,
            probabilities,
            HABITAT_MIN_PROBABILITY,
            HABITAT_MAX_TAGS,
        )
    )
    chosen_labels = {tag.label for tag in chosen}
    return [tag.label for tag in taxonomy.tags if tag.label in chosen_labels]


def preserve_unchanged_tags(
    entries: Sequence[CatalogEntry],
    previous: Sequence[CatalogEntry],
    *,
    valid_labels: set[str] | None = None,
) -> list[CatalogEntry]:
    """Carry stored Tags forward when tag-input content is unchanged."""
    by_id = {entry.id: entry for entry in previous}
    merged: list[CatalogEntry] = []
    for entry in entries:
        old = by_id.get(entry.id)
        if old is not None and entry_content_hash(old) == entry_content_hash(entry):
            labels = list(old.tags)
            if valid_labels is not None:
                labels = [label for label in labels if label in valid_labels]
            if labels:
                merged.append(entry.model_copy(update={"tags": labels}))
                continue
        merged.append(entry)
    return merged


def merge_tags(
    entries: Sequence[CatalogEntry],
    previous: Sequence[CatalogEntry],
    taxonomy: Taxonomy,
    *,
    refresh: bool = False,
) -> list[CatalogEntry]:
    """Carry Tags forward when tag inputs and stored labels are still valid."""
    if refresh:
        return list(entries)
    valid_labels = taxonomy.labels
    merged: list[CatalogEntry] = []
    for entry in preserve_unchanged_tags(entries, previous):
        if entry.tags and any(label not in valid_labels for label in entry.tags):
            merged.append(entry.model_copy(update={"tags": []}))
        else:
            merged.append(entry)
    return merged


class TagCache:
    """Persist calibrated per-Tag probabilities keyed by entry and taxonomy."""

    def __init__(
        self,
        path: str | Path = DEFAULT_TAG_CACHE_FILE,
        entries: Mapping[str, Mapping[str, float]] | None = None,
    ) -> None:
        self.path = Path(path)
        self._entries: dict[str, dict[str, float]] = {
            key: dict(value) for key, value in (entries or {}).items()
        }

    @classmethod
    def load(cls, path: str | Path = DEFAULT_TAG_CACHE_FILE) -> TagCache:
        target = Path(path)
        try:
            payload = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return cls(path=target)
        if not isinstance(payload, dict):
            return cls(path=target)
        raw = payload.get("entries")
        if not isinstance(raw, dict):
            return cls(path=target)
        entries: dict[str, dict[str, float]] = {}
        for key, value in raw.items():
            if not isinstance(key, str) or not isinstance(value, dict):
                continue
            probabilities = {
                label: float(score)
                for label, score in value.items()
                if isinstance(label, str)
                and isinstance(score, (int, float))
                and not isinstance(score, bool)
            }
            entries[key] = probabilities
        return cls(path=target, entries=entries)

    def get(self, key: str) -> dict[str, float] | None:
        probabilities = self._entries.get(key)
        return dict(probabilities) if probabilities is not None else None

    def put(self, key: str, probabilities: Mapping[str, float]) -> None:
        self._entries[key] = {
            label: float(score) for label, score in probabilities.items()
        }

    def save(self) -> None:
        payload = json.dumps(
            {"version": 1, "entries": self._entries},
            indent=2,
            sort_keys=True,
        )
        atomic_write(self.path, lambda handle: handle.write(payload + "\n"))


def build_entry_input(entry: CatalogEntry) -> str:
    """Render only the extracted Catalog Entry fields used for classification."""
    return "\n".join(
        (
            f"Title: {entry.title}",
            f"Description: {entry.description or 'unknown'}",
            f"Authors: {entry.authors or 'unknown'}",
            f"Keywords: {entry.keywords or 'unknown'}",
            f"Available as: {', '.join(entry.available_as) or 'unknown'}",
            f"Comment: {entry.comment_body or 'unknown'}",
        )
    )


def _question_id(index: int) -> str:
    """Return an API-safe question id for a tag's position in the taxonomy."""
    return f"tag_{index}"


def _question(tag: TaxonomyTag) -> str:
    return (
        f"Does this identification resource cover the {tag.facet} tag "
        f'"{tag.label}"? {tag.description} '
        f"Standard reference: {tag.standard_ref}. "
        "Answer yes only when the resource's own subject matter clearly matches."
    )


def _usage_int(usage: Any, name: str) -> int:
    value = getattr(usage, name, 0) if usage is not None else 0
    return int(value) if isinstance(value, int) and not isinstance(value, bool) else 0


class GenAIDecider:
    """Google GenAI Decisions adapter issuing one noul question per Tag."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        client: Any = None,
        timeout: float = 30.0,
        max_attempts: int = MAX_ATTEMPTS,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if client is not None:
            self._client = client
        else:
            if not api_key:
                raise ValueError("GEMINI_API_KEY is required for entry tagging")
            from google import genai

            self._client = genai.Client(api_key=api_key)
        self.timeout = timeout
        self.max_attempts = max_attempts
        self._sleep = sleep

    async def decide(
        self, entry: CatalogEntry, tags: Sequence[TaxonomyTag], *, model: str
    ) -> TagDecision:
        questions: dict[str, Any] = {
            _question_id(index): {"type": "noul", "instructions": _question(tag)}
            for index, tag in enumerate(tags)
        }
        for attempt in range(self.max_attempts):
            try:
                response = await asyncio.wait_for(
                    self._client.aio.decisions.create(
                        input=build_entry_input(entry),
                        model=model,
                        questions=questions,
                        api_version="v1beta",
                    ),
                    timeout=self.timeout,
                )
                break
            except Exception as exc:
                if not _retryable(exc) or attempt == self.max_attempts - 1:
                    raise
                await self._sleep(BACKOFF[min(attempt, len(BACKOFF) - 1)])
        else:
            raise RuntimeError("decision request was not attempted")

        answers = getattr(response, "answers", None) or {}
        if not answers:
            raise ValueError("decision response contained no answers")
        probabilities: dict[str, float] = {}
        for index, tag in enumerate(tags):
            answer = answers.get(_question_id(index))
            score = getattr(answer, "noul", None)
            if score is None and isinstance(answer, dict):
                score = answer.get("noul")
            if isinstance(score, (int, float)) and not isinstance(score, bool):
                probabilities[tag.label] = min(1.0, max(0.0, float(score)))
        usage = getattr(response, "usage", None)
        return TagDecision(
            probabilities=probabilities,
            prompt_tokens=_usage_int(usage, "total_input_tokens"),
            output_tokens=_usage_int(usage, "total_output_tokens"),
            cached_tokens=_usage_int(usage, "total_cached_tokens"),
            thinking_tokens=_usage_int(usage, "total_thought_tokens"),
            tool_use_prompt_tokens=_usage_int(usage, "total_tool_use_tokens"),
        )


def needs_tagging(
    entries: Sequence[CatalogEntry],
    taxonomy: Taxonomy,
    cache: TagCache,
    *,
    refresh: bool = False,
) -> bool:
    """Return whether any entry needs a Decisions call after preservation."""
    if refresh:
        return bool(entries)
    valid_labels = taxonomy.labels
    return any(
        (not entry.tags or any(label not in valid_labels for label in entry.tags))
        and cache.get(tag_cache_key(entry, taxonomy)) is None
        for entry in entries
    )


@dataclass
class TaggingStats:
    """Counts for one tagging pass."""

    decided: int = 0
    cached: int = 0
    preserved: int = 0
    failed: int = 0

    @property
    def tagged(self) -> int:
        return self.decided + self.cached + self.preserved


async def tag_entries(
    entries: Sequence[CatalogEntry],
    taxonomy: Taxonomy,
    decider: Decider | None,
    *,
    cache: TagCache,
    tracker: SessionCostTracker | None = None,
    model: str = DEFAULT_TAG_MODEL,
    concurrency: int = DEFAULT_TAG_CONCURRENCY,
    refresh: bool = False,
    save_every: int = 25,
) -> tuple[list[CatalogEntry], TaggingStats]:
    """Classify entries concurrently, reusing and persisting calibrated scores."""
    if concurrency < 1:
        raise ValueError("tag concurrency must be at least 1")
    semaphore = asyncio.Semaphore(concurrency)
    results = list(entries)
    stats = TaggingStats()
    completed = 0
    valid_labels = taxonomy.labels

    async def classify(index: int, entry: CatalogEntry) -> None:
        nonlocal completed
        async with semaphore:
            try:
                if (
                    entry.tags
                    and not refresh
                    and all(label in valid_labels for label in entry.tags)
                ):
                    stats.preserved += 1
                    return
                if entry.tags and not all(
                    label in valid_labels for label in entry.tags
                ):
                    entry = entry.model_copy(update={"tags": []})
                    results[index] = entry
                key = tag_cache_key(entry, taxonomy)
                probabilities = None if refresh else cache.get(key)
                if probabilities is not None:
                    stats.cached += 1
                else:
                    if decider is None:
                        raise ValueError(
                            "a Decider is required for uncached Catalog Entries"
                        )
                    decision = await decider.decide(entry, taxonomy.tags, model=model)
                    if isinstance(decision, TagDecision):
                        probabilities = decision.probabilities
                        prompt_tokens = decision.prompt_tokens
                        output_tokens = decision.output_tokens
                        cached_tokens = decision.cached_tokens
                        thinking_tokens = decision.thinking_tokens
                        tool_use_prompt_tokens = decision.tool_use_prompt_tokens
                    else:
                        probabilities = getattr(decision, "probabilities", decision)
                        prompt_tokens = getattr(decision, "prompt_tokens", 0)
                        output_tokens = getattr(decision, "output_tokens", 0)
                        cached_tokens = getattr(decision, "cached_tokens", 0)
                        thinking_tokens = getattr(decision, "thinking_tokens", 0)
                        tool_use_prompt_tokens = getattr(
                            decision, "tool_use_prompt_tokens", 0
                        )
                    if tracker is not None:
                        tracker.record_call(
                            operation="entry_tagging",
                            model=model,
                            prompt_tokens=prompt_tokens,
                            output_tokens=output_tokens,
                            cached_tokens=cached_tokens,
                            thinking_tokens=thinking_tokens,
                            tool_use_prompt_tokens=tool_use_prompt_tokens,
                        )
                    cache.put(key, probabilities)
                    stats.decided += 1
                results[index] = entry.model_copy(
                    update={"tags": select_tags(taxonomy, probabilities)}
                )
                completed += 1
                if save_every > 0 and completed % save_every == 0:
                    cache.save()
            except Exception as exc:
                if not _retryable(exc):
                    raise
                stats.failed += 1

    tasks = [
        asyncio.create_task(classify(index, entry))
        for index, entry in enumerate(entries)
    ]
    try:
        await asyncio.gather(*tasks)
    except (KeyboardInterrupt, asyncio.CancelledError):
        for task in tasks:
            task.cancel()
        cache.save()
        raise
    cache.save()
    return results, stats
