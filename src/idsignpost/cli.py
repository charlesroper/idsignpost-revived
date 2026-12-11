"""Command line interface for idsignpost."""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

from idsignpost import __version__
from idsignpost.cost import DEFAULT_COST_FILE, SessionCostTracker
from idsignpost.dedupe import dedupe_catalog
from idsignpost.export import (
    catalog_json,
    write_csv,
    write_json,
    write_markdown,
    write_parquet,
    write_sqlite,
)
from idsignpost.extract import extract_catalog, merge_verification
from idsignpost.gemini_finder import _GenAIGenerator
from idsignpost.models import CatalogEntry, load_catalog
from idsignpost.pipeline import (
    OfflineRunError,
    VerifyConfig,
    VerifyDeps,
    VerifyStats,
    run_verification,
)
from idsignpost.tagger import (
    DEFAULT_TAG_CACHE_FILE,
    DEFAULT_TAG_CONCURRENCY,
    DEFAULT_TAG_MODEL,
    GenAIDecider,
    TagCache,
    merge_tags,
    needs_tagging,
    preserve_unchanged_tags,
    tag_entries,
)
from idsignpost.taxonomy import (
    DEFAULT_TAXONOMY_FILE,
    DEFAULT_TAXONOMY_MODEL,
    generate_taxonomy,
    load_taxonomy,
    write_taxonomy,
)

COMMANDS = {
    "extract": "Parse legacy HTML into the canonical catalog.",
    "dedupe": "Remove repeated captures and regenerate the exports.",
    "taxonomy": "Draft the curated taxonomy from the catalog.",
    "verify": "Check links, archives, and alternatives.",
    "export": "Render CSV, Parquet, Markdown, and SQLite.",
    "run": "Extract, verify, and export in one pass.",
    "cost": "Inspect local session costs and run history.",
    "explore": "Explore the SQLite catalog interactively with Datasette.",
}


def _previous_entries(output: Path, command: str) -> list[CatalogEntry]:
    if not output.exists():
        return []
    try:
        return load_catalog(output)
    except (OSError, ValueError):
        print(
            f"idsignpost {command}: {output} is not a canonical catalog; "
            "verification fields will be reset",
            file=sys.stderr,
        )
        return []


def _run_tag_stage(
    args: argparse.Namespace,
    entries: list[CatalogEntry],
    previous: list[CatalogEntry],
    *,
    deps: VerifyDeps | None,
    command: str,
    tracker: SessionCostTracker | None = None,
    finish_cost: bool = True,
) -> tuple[list[CatalogEntry] | None, int]:
    if args.tag_concurrency < 1:
        print(
            f"idsignpost {command}: --tag-concurrency must be at least 1",
            file=sys.stderr,
        )
        return None, 2
    if getattr(args, "skip_tags", False):
        valid_labels: set[str] | None = None
        try:
            valid_labels = load_taxonomy(args.taxonomy).labels
        except (OSError, ValueError):
            pass
        return preserve_unchanged_tags(entries, previous, valid_labels=valid_labels), 0
    try:
        taxonomy = load_taxonomy(args.taxonomy)
    except (OSError, ValueError) as exc:
        print(
            f"idsignpost {command}: cannot load {args.taxonomy}: {exc}",
            file=sys.stderr,
        )
        return None, 1

    entries = merge_tags(entries, previous, taxonomy, refresh=args.refresh_tags)
    cache = TagCache.load(DEFAULT_TAG_CACHE_FILE)
    decider = deps.decider if deps is not None else None
    if (
        needs_tagging(entries, taxonomy, cache, refresh=args.refresh_tags)
        and decider is None
    ):
        try:
            decider = GenAIDecider(api_key=os.environ.get("GEMINI_API_KEY"))
        except ValueError as exc:
            print(f"idsignpost {command}: {exc}", file=sys.stderr)
            return None, 1

    tracker = tracker or SessionCostTracker.load(args.cost_file)
    try:
        entries, stats = asyncio.run(
            tag_entries(
                entries,
                taxonomy,
                decider,
                cache=cache,
                tracker=tracker,
                model=args.tag_model,
                concurrency=args.tag_concurrency,
                refresh=args.refresh_tags,
            )
        )
    except KeyboardInterrupt:
        print(f"idsignpost {command}: interrupted, tag cache saved", file=sys.stderr)
        return None, 130
    except Exception as exc:
        print(f"idsignpost {command}: {exc}", file=sys.stderr)
        return None, 1

    if finish_cost and tracker.current_calls:
        try:
            run = tracker.finish_run(command)
        except (OSError, ValueError) as exc:
            print(
                f"idsignpost {command}: cannot record costs: {exc}",
                file=sys.stderr,
            )
            return None, 1
        print(tracker.format_run_summary(run), file=sys.stderr)
    print(
        f"idsignpost {command}: tagged {stats.tagged} entries "
        f"({stats.decided} new, {stats.cached} cached, "
        f"{stats.preserved} preserved, {stats.failed} failed)",
        file=sys.stderr,
    )
    if stats.failed:
        print(
            f"idsignpost {command}: {stats.failed} entries could not be tagged",
            file=sys.stderr,
        )
        return entries, 1
    return entries, 0


def _cmd_extract(
    args: argparse.Namespace,
    *,
    deps: VerifyDeps | None = None,
) -> int:
    if args.limit is not None and args.limit < 1:
        print("idsignpost extract: --limit must be at least 1", file=sys.stderr)
        return 2

    entries = extract_catalog(Path(args.html_dir), limit=args.limit)
    output = Path(args.output or "idsignpost.json")
    sample = args.limit is not None and args.output is None
    previous = [] if sample else _previous_entries(output, "extract")
    entries = merge_verification(entries, previous)
    entries, code = _run_tag_stage(
        args, entries, previous, deps=deps, command="extract"
    )
    if entries is None:
        return code
    if sample:
        print(catalog_json(entries), end="")
        return code

    write_json(entries, output)
    print(
        f"idsignpost extract: wrote {len(entries)} entries to {output}", file=sys.stderr
    )
    return code


def _write_exports(
    entries: list[CatalogEntry],
    args: argparse.Namespace,
    *,
    json_path: str | Path | None = None,
) -> None:
    """Write the catalog to the configured export paths."""
    write_csv(entries, args.csv)
    write_parquet(entries, args.parquet)
    write_markdown(entries, args.md)
    write_sqlite(entries, args.sqlite)
    if json_path is not None:
        write_json(entries, json_path)


def _cmd_dedupe(args: argparse.Namespace) -> int:
    try:
        entries = load_catalog(args.input)
        entries, dropped = dedupe_catalog(entries, args.html_dir)
        _write_exports(entries, args, json_path=args.input)
    except (OSError, ValueError) as exc:
        print(f"idsignpost dedupe: {exc}", file=sys.stderr)
        return 1
    if dropped:
        print(
            f"idsignpost dedupe: removed {len(dropped)} duplicate captures: "
            f"{', '.join(dropped)}",
            file=sys.stderr,
        )
    else:
        print("idsignpost dedupe: no duplicate captures found", file=sys.stderr)
    print(
        f"idsignpost dedupe: wrote {len(entries)} entries to "
        f"{args.input}, {args.csv}, {args.parquet}, {args.md}, {args.sqlite}",
        file=sys.stderr,
    )
    return 0


def _cmd_taxonomy(
    args: argparse.Namespace,
    *,
    deps: VerifyDeps | None = None,
) -> int:
    try:
        entries = load_catalog(args.input)
    except (OSError, ValueError) as exc:
        print(f"idsignpost taxonomy: cannot load {args.input}: {exc}", file=sys.stderr)
        return 1
    generator = deps.generator if deps is not None else None
    if generator is None:
        try:
            generator = _GenAIGenerator(api_key=os.environ.get("GEMINI_API_KEY"))
        except ValueError as exc:
            print(f"idsignpost taxonomy: {exc}", file=sys.stderr)
            return 1
    try:
        taxonomy, usage = asyncio.run(
            generate_taxonomy(entries, generator, model=args.model)
        )
    except KeyboardInterrupt:
        print("idsignpost taxonomy: interrupted", file=sys.stderr)
        return 130
    except (OSError, ValueError) as exc:
        print(f"idsignpost taxonomy: {exc}", file=sys.stderr)
        return 1
    try:
        write_taxonomy(taxonomy, args.output)
    except OSError as exc:
        print(
            f"idsignpost taxonomy: cannot write {args.output}: {exc}", file=sys.stderr
        )
        return 1
    tracker = SessionCostTracker.load(args.cost_file)
    tracker.record_call(
        operation="taxonomy_generation",
        model=args.model,
        prompt_tokens=usage.prompt_tokens,
        output_tokens=usage.output_tokens,
        cached_tokens=usage.cached_tokens,
        thinking_tokens=usage.thinking_tokens,
        tool_use_prompt_tokens=usage.tool_use_prompt_tokens,
        search_queries=usage.search_queries,
    )
    run = tracker.finish_run("taxonomy")
    print(tracker.format_run_summary(run), file=sys.stderr)
    print(
        f"idsignpost taxonomy: wrote {len(taxonomy.tags)} tags to {args.output}",
        file=sys.stderr,
    )
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    try:
        entries = load_catalog(args.input)
        _write_exports(entries, args)
    except (OSError, ValueError) as exc:
        print(f"idsignpost export: {exc}", file=sys.stderr)
        return 1
    print(
        f"idsignpost export: wrote {len(entries)} entries to "
        f"{args.csv}, {args.parquet}, {args.md}, {args.sqlite}",
        file=sys.stderr,
    )
    return 0


def _cmd_explore(
    args: argparse.Namespace,
    *,
    runner: Callable[..., Any] | None = None,
    which: Callable[[str], str | None] | None = None,
) -> int:
    if not 1 <= args.port <= 65535:
        print("idsignpost explore: --port must be between 1 and 65535", file=sys.stderr)
        return 2

    input_path = Path(args.input)
    db_path = Path(args.db)
    metadata_path = Path(args.metadata)
    needs_build = (
        args.rebuild
        or not db_path.is_file()
        or (
            input_path.is_file()
            and input_path.stat().st_mtime > db_path.stat().st_mtime
        )
    )
    if needs_build:
        try:
            entries = load_catalog(input_path)
            write_sqlite(entries, db_path)
        except (OSError, ValueError) as exc:
            print(f"idsignpost explore: {exc}", file=sys.stderr)
            return 1

    resolve_bin = which or shutil.which
    datasette_bin = resolve_bin("datasette")
    uvx_bin = resolve_bin("uvx")
    if datasette_bin:
        cmd = [datasette_bin, "serve"]
    elif uvx_bin:
        cmd = [uvx_bin, "--from", "datasette", "datasette", "serve"]
    else:
        print(
            "idsignpost explore: datasette or uvx is required to run 'idsignpost explore'",
            file=sys.stderr,
        )
        return 1

    cmd.extend([str(db_path), "--host", args.host, "--port", str(args.port)])
    if metadata_path.is_file():
        cmd.extend(["-m", str(metadata_path)])
    if args.open:
        cmd.append("--open")

    run_cmd = runner or subprocess.run
    try:
        completed = run_cmd(cmd, check=False)
    except KeyboardInterrupt:
        return 130
    except OSError as exc:
        print(f"idsignpost explore: {exc}", file=sys.stderr)
        return 1
    return int(getattr(completed, "returncode", 0))


def _cmd_cost(args: argparse.Namespace) -> int:
    try:
        tracker = SessionCostTracker.load(args.cost_file, strict=not args.reset)
        if args.reset:
            tracker.reset()
            print("idsignpost cost: session history reset", file=sys.stderr)
            return 0
        if args.json:
            print(tracker.to_json())
            return 0
        print(tracker.format_session_table())
        return 0
    except (OSError, ValueError) as exc:
        print(f"idsignpost cost: {exc}", file=sys.stderr)
        return 1


def _verify_config(args: argparse.Namespace) -> VerifyConfig:
    return VerifyConfig(
        command=args.command,
        cache_file=args.cache_file,
        cache_ttl_days=args.cache_ttl_days,
        cost_file=args.cost_file,
        sample=args.sample,
        seed=args.seed,
        limit=args.limit,
        only_broken=args.only_broken,
        save_archive=args.save_archive,
        no_ia_keys=args.no_ia_keys,
        refresh=args.refresh,
        concurrency=args.concurrency,
        wayback_concurrency=args.wayback_concurrency,
        gemini_concurrency=args.gemini_concurrency,
        timeout=args.timeout,
        min_prob=args.min_prob,
        model=args.model,
        verification_model=args.verification_model,
        discovery_model=args.discovery_model,
        max_searches=args.max_searches,
        api_key=os.environ.get("GEMINI_API_KEY"),
        ia_access_key=os.environ.get("IA_ACCESS_KEY"),
        ia_secret_key=os.environ.get("IA_SECRET_KEY"),
    )


def _print_summary(stats: VerifyStats) -> None:
    states = stats.states
    print(
        f"idsignpost verify: {stats.checked} checks, "
        f"{states.get('ok', 0)} ok, {states.get('broken', 0)} broken, "
        f"{states.get('blocked', 0)} blocked, "
        f"{states.get('unverified', 0)} unverified, "
        f"{stats.alternatives} alternatives, "
        f"{stats.wayback_captures} captures, {stats.cache_hits} cache hits",
        file=sys.stderr,
    )
    if stats.cost_summary:
        print(stats.cost_summary, file=sys.stderr)


def _run_verify_stage(
    args: argparse.Namespace,
    entries: list[CatalogEntry],
    config: VerifyConfig,
    *,
    deps: VerifyDeps | None = None,
) -> tuple[list[CatalogEntry] | None, int]:
    try:
        merged, stats = asyncio.run(run_verification(entries, config, deps=deps))
    except KeyboardInterrupt:
        print(
            f"idsignpost {args.command}: interrupted, URL cache saved",
            file=sys.stderr,
        )
        return None, 130
    except OfflineRunError as exc:
        print(f"idsignpost {args.command}: aborted, {exc}", file=sys.stderr)
        return None, 1
    except ValueError as exc:
        print(f"idsignpost {args.command}: {exc}", file=sys.stderr)
        return None, 1
    write_json(merged, args.output)
    _print_summary(stats)
    return merged, 0


def _missing_keys(command: str, config: VerifyConfig) -> bool:
    if not config.api_key:
        print(
            f"idsignpost {command}: GEMINI_API_KEY is required for verification",
            file=sys.stderr,
        )
        return True
    if (
        config.save_archive
        and not config.no_ia_keys
        and not (config.ia_access_key and config.ia_secret_key)
    ):
        print(
            f"idsignpost {command}: IA_ACCESS_KEY and IA_SECRET_KEY are required "
            "with --save-archive (or pass --no-ia-keys for unauthenticated captures)",
            file=sys.stderr,
        )
        return True
    return False


def _prepare_verify(
    args: argparse.Namespace, command: str
) -> tuple[VerifyConfig | None, int]:
    config = _verify_config(args)
    error = config.validate()
    if error is not None:
        print(f"idsignpost {command}: {error}", file=sys.stderr)
        return None, 2
    if _missing_keys(command, config):
        return None, 1
    return config, 0


def _cmd_verify(
    args: argparse.Namespace,
    *,
    deps: VerifyDeps | None = None,
) -> int:
    config, code = _prepare_verify(args, "verify")
    if config is None:
        return code
    try:
        entries = load_catalog(args.input)
    except (OSError, ValueError) as exc:
        print(f"idsignpost verify: cannot load {args.input}: {exc}", file=sys.stderr)
        return 1
    _, code = _run_verify_stage(args, entries, config, deps=deps)
    return code


def _cmd_run(
    args: argparse.Namespace,
    *,
    deps: VerifyDeps | None = None,
) -> int:
    config, code = _prepare_verify(args, "run")
    if config is None:
        return code

    try:
        entries = extract_catalog(Path(args.html_dir))
        previous = _previous_entries(Path(args.output), "run")
        entries = merge_verification(entries, previous)
    except (OSError, ValueError) as exc:
        print(f"idsignpost run: cannot build the catalog: {exc}", file=sys.stderr)
        return 1

    tracker = SessionCostTracker.load(args.cost_file)
    entries, code = _run_tag_stage(
        args,
        entries,
        previous,
        deps=deps,
        command="run",
        tracker=tracker,
        finish_cost=False,
    )
    if entries is None:
        return code
    if code:
        write_json(entries, Path(args.output))
        if tracker.current_calls:
            tracker.finish_run("run")
        return code
    active_deps = replace(deps or VerifyDeps(), tracker=tracker)
    merged, code = _run_verify_stage(args, entries, config, deps=active_deps)
    if merged is None:
        return code
    _write_exports(merged, args)
    print(
        f"idsignpost run: wrote {len(merged)} entries to "
        f"{args.output}, {args.csv}, {args.parquet}, {args.md}, {args.sqlite}",
        file=sys.stderr,
    )
    return 0


def _add_tag_options(parser: argparse.ArgumentParser) -> None:
    tag_group = parser.add_mutually_exclusive_group()
    tag_group.add_argument(
        "--skip-tags",
        action="store_true",
        help="Skip Tag classification and keep extraction offline.",
    )
    tag_group.add_argument(
        "--refresh-tags",
        action="store_true",
        help="Force classification again, ignoring stored Tags and the tag cache.",
    )
    parser.add_argument(
        "--tag-model",
        default=DEFAULT_TAG_MODEL,
        help=f"Gemini model for Tag classification (default: {DEFAULT_TAG_MODEL}).",
    )
    parser.add_argument(
        "--tag-concurrency",
        type=int,
        default=DEFAULT_TAG_CONCURRENCY,
        help=(
            "Concurrent Decisions requests for Tag classification "
            f"(default: {DEFAULT_TAG_CONCURRENCY})."
        ),
    )
    parser.add_argument(
        "--taxonomy",
        default=DEFAULT_TAXONOMY_FILE,
        help=f"Active taxonomy JSON path (default: {DEFAULT_TAXONOMY_FILE}).",
    )


def _add_verify_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--output",
        default="idsignpost.json",
        help="Output catalog JSON path (default: idsignpost.json).",
    )
    parser.add_argument(
        "--cache-file",
        default=".url_cache.json",
        help="URL and entry cache file path (default: .url_cache.json).",
    )
    parser.add_argument(
        "--cache-ttl-days",
        type=int,
        default=30,
        help="Cache time-to-live in days (default: 30).",
    )
    parser.add_argument(
        "--cost-file",
        default=DEFAULT_COST_FILE,
        help="Local cost tracking file path (default: .idsignpost_costs.json).",
    )
    parser.add_argument(
        "--sample",
        type=int,
        help="Verify a stratified cross-section sample of N entries.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for stratified sampling (default: 42).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Verify only the first N entries.",
    )
    parser.add_argument(
        "--only-broken",
        action="store_true",
        help="Verify only entries currently marked broken.",
    )
    parser.add_argument(
        "--save-archive",
        action="store_true",
        help="Trigger Wayback Save Page Now for unarchived live URLs.",
    )
    parser.add_argument(
        "--no-ia-keys",
        action="store_true",
        help="Fall back to unauthenticated Save Page Now without IA_ACCESS_KEY and IA_SECRET_KEY.",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Ignore cached results and force re-verification.",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=10,
        help="Maximum concurrent HTTP workers (default: 10).",
    )
    parser.add_argument(
        "--wayback-concurrency",
        type=int,
        default=2,
        help="Maximum concurrent Wayback workers (default: 2).",
    )
    parser.add_argument(
        "--gemini-concurrency",
        type=int,
        default=3,
        help="Maximum concurrent Gemini workers (default: 3).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="HTTP and Wayback timeout in seconds (default: 10.0).",
    )
    parser.add_argument(
        "--min-prob",
        type=float,
        default=0.40,
        help="Minimum alternative probability score from 0.0 to 1.0 (default: 0.40).",
    )
    parser.add_argument(
        "--model",
        default="gemini-3.1-flash-lite",
        help="Default Gemini model name (default: gemini-3.1-flash-lite).",
    )
    parser.add_argument(
        "--verification-model",
        help="Gemini model for redirect and confirmation checks (default: matches --model).",
    )
    parser.add_argument(
        "--discovery-model",
        help="Gemini model for grounded candidate discovery (default: matches --model).",
    )
    parser.add_argument(
        "--max-searches",
        type=int,
        help="Maximum Google Search grounding queries allowed across the run.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging.",
    )


def _add_export_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--csv",
        default="idsignpost.csv",
        help="Output CSV file path (default: idsignpost.csv).",
    )
    parser.add_argument(
        "--parquet",
        default="idsignpost.parquet",
        help="Output Apache Parquet file path (default: idsignpost.parquet).",
    )
    parser.add_argument(
        "--md",
        default="idsignpost.md",
        help="Output Markdown file path (default: idsignpost.md).",
    )
    parser.add_argument(
        "--sqlite",
        default="idsignpost.db",
        help="Output SQLite file path (default: idsignpost.db).",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="idsignpost",
        description="Build and verify a catalog of biodiversity identification resources.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    extract_parser = subparsers.add_parser(
        "extract", help=COMMANDS["extract"], description=COMMANDS["extract"]
    )
    extract_parser.add_argument(
        "--html-dir", default="idsignpost", help="Directory of legacy HTML pages."
    )
    extract_parser.add_argument(
        "--output",
        help="Catalog JSON path (default: idsignpost.json). With --limit and no "
        "explicit path, the sample goes to stdout.",
    )
    extract_parser.add_argument(
        "--limit", type=int, help="Parse only the first N files and print to stdout."
    )
    extract_parser.add_argument(
        "--cost-file",
        default=DEFAULT_COST_FILE,
        help=f"Local cost tracking file path (default: {DEFAULT_COST_FILE}).",
    )
    _add_tag_options(extract_parser)
    extract_parser.set_defaults(handler=_cmd_extract)

    dedupe_parser = subparsers.add_parser(
        "dedupe", help=COMMANDS["dedupe"], description=COMMANDS["dedupe"]
    )
    dedupe_parser.add_argument(
        "--input",
        default="idsignpost.json",
        help="Input and output catalog JSON path (default: idsignpost.json).",
    )
    dedupe_parser.add_argument(
        "--html-dir", default="idsignpost", help="Directory of legacy HTML pages."
    )
    _add_export_options(dedupe_parser)
    dedupe_parser.set_defaults(handler=_cmd_dedupe)

    taxonomy_parser = subparsers.add_parser(
        "taxonomy", help=COMMANDS["taxonomy"], description=COMMANDS["taxonomy"]
    )
    taxonomy_parser.add_argument(
        "--input",
        default="idsignpost.json",
        help="Input catalog JSON path (default: idsignpost.json).",
    )
    taxonomy_parser.add_argument(
        "--output",
        default=DEFAULT_TAXONOMY_FILE,
        help="Output taxonomy JSON path (default: taxonomy.json).",
    )
    taxonomy_parser.add_argument(
        "--model",
        default=DEFAULT_TAXONOMY_MODEL,
        help=f"Gemini model for taxonomy drafting (default: {DEFAULT_TAXONOMY_MODEL}).",
    )
    taxonomy_parser.add_argument(
        "--cost-file",
        default=DEFAULT_COST_FILE,
        help="Local cost tracking file path (default: .idsignpost_costs.json).",
    )
    taxonomy_parser.set_defaults(handler=_cmd_taxonomy)
    verify_parser = subparsers.add_parser(
        "verify", help=COMMANDS["verify"], description=COMMANDS["verify"]
    )
    verify_parser.add_argument(
        "--input",
        default="idsignpost.json",
        help="Input catalog JSON path (default: idsignpost.json).",
    )
    _add_verify_options(verify_parser)
    verify_parser.set_defaults(handler=_cmd_verify)

    export_parser = subparsers.add_parser(
        "export", help=COMMANDS["export"], description=COMMANDS["export"]
    )
    export_parser.add_argument(
        "--input",
        default="idsignpost.json",
        help="Input catalog JSON path (default: idsignpost.json).",
    )
    _add_export_options(export_parser)
    export_parser.set_defaults(handler=_cmd_export)

    run_parser = subparsers.add_parser(
        "run", help=COMMANDS["run"], description=COMMANDS["run"]
    )
    run_parser.add_argument(
        "--html-dir", default="idsignpost", help="Directory of legacy HTML pages."
    )
    _add_tag_options(run_parser)
    _add_verify_options(run_parser)
    _add_export_options(run_parser)
    run_parser.set_defaults(handler=_cmd_run)

    cost_parser = subparsers.add_parser(
        "cost", help=COMMANDS["cost"], description=COMMANDS["cost"]
    )
    cost_parser.add_argument(
        "--cost-file",
        default=DEFAULT_COST_FILE,
        help="Local cost tracking file path (default: .idsignpost_costs.json).",
    )
    cost_parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset running session costs and start a fresh session.",
    )
    cost_parser.add_argument(
        "--json",
        action="store_true",
        help="Output session history in machine-readable JSON format.",
    )
    cost_parser.set_defaults(handler=_cmd_cost)

    explore_parser = subparsers.add_parser(
        "explore", help=COMMANDS["explore"], description=COMMANDS["explore"]
    )
    explore_parser.add_argument(
        "--input",
        default="idsignpost.json",
        help="Input catalog JSON path used when building the SQLite database (default: idsignpost.json).",
    )
    explore_parser.add_argument(
        "--db",
        default="idsignpost.db",
        help="SQLite database file path to serve in Datasette (default: idsignpost.db).",
    )
    explore_parser.add_argument(
        "--metadata",
        default="datasette.metadata.json",
        help="Datasette metadata JSON path (default: datasette.metadata.json).",
    )
    explore_parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface for Datasette to bind (default: 127.0.0.1).",
    )
    explore_parser.add_argument(
        "--port",
        type=int,
        default=8001,
        help="Port for Datasette to listen on (default: 8001).",
    )
    explore_parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Rebuild the SQLite database from the catalog JSON before launching.",
    )
    explore_parser.add_argument(
        "--open",
        action="store_true",
        help="Open Datasette in the default web browser automatically.",
    )
    explore_parser.set_defaults(handler=_cmd_explore)
    return parser


def _parse_env_value(raw_value: str) -> str:
    stripped = raw_value.strip()
    if not stripped:
        return ""
    if stripped[0] in {"'", '"'}:
        quote = stripped[0]
        closing = stripped.find(quote, 1)
        if closing != -1:
            return stripped[1:closing]
    return stripped.split("#", 1)[0].strip()


def _load_env_file() -> None:
    env_path = Path(".env")
    if not env_path.is_file():
        return
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            cleaned = line.strip()
            if not cleaned or cleaned.startswith("#"):
                continue
            if (
                cleaned.startswith("export")
                and len(cleaned) > 6
                and cleaned[6].isspace()
            ):
                cleaned = cleaned[6:].lstrip()
            if "=" not in cleaned:
                continue
            key, val = cleaned.split("=", 1)
            key = key.strip()
            parsed = _parse_env_value(val)
            if key and key not in os.environ:
                os.environ[key] = parsed
    except OSError:
        pass


def main(
    argv: list[str] | None = None,
    *,
    deps: VerifyDeps | None = None,
    explore_runner: Callable[..., Any] | None = None,
    which: Callable[[str], str | None] | None = None,
) -> int:
    if "PYTEST_CURRENT_TEST" not in os.environ:
        _load_env_file()
    args = build_parser().parse_args(argv)
    if getattr(args, "verbose", False):
        logging.basicConfig(level=logging.DEBUG)
    if args.command in {"extract", "taxonomy", "verify", "run"}:
        return int(args.handler(args, deps=deps))
    if args.command == "explore":
        return int(args.handler(args, runner=explore_runner, which=which))
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
