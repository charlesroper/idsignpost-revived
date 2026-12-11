# AGENTS.md

Repository instructions for coding agents. Check `pyproject.toml` and `.github/workflows/ci.yml` for tool config.

## Environment and checks

- **Toolchain:** Target Python 3.12+ and manage all Python tools exclusively via `uv run` (`uv run ruff check --fix .`, `uv run ruff format .`, `uv run rumdl check .`, `uv run ty check`, `uv run pytest`). Keep tests offline by default using `respx`.
- **Coding standards:** At the start of any coding task, read `CODING_STANDARDS.md` and apply the relevant sections.
- **Cross-platform / PRoot:** Before creating worktrees, handling heredocs or setting up virtual environments on filesystems without symlinks, read `docs/agents/tooling.md`.
- **Web layout checks:** Before editing `src/idsignpost/web/`, `tests/js/`, `idsignpost.json` or `taxonomy.json`, read `docs/agents/browser-verification.md`.

## Documentation and plans

- **Third-party standards:** Before adopting an external taxonomy, dataset or classification, read `docs/agents/provenance.md`.
- **No em-dashes:** Use colons, commas or spaced en-dashes (` \u2013 `) instead of em-dashes (`\u2014`) in Markdown, code, comments, UI assets or commit messages.
- **Editorial pipeline:** Before editing prose or Markdown, read `docs/agents/writing-policy.md` for Section-level Stage 1 routing (`writing-well`, `ste-80`, `project-narrative`) and the Stage 2 `style-guardian` gate. In this repository, prose scope covers `README.md`, `SPEC.md`, `NARRATIVE.md`, `GLOSSARY.md`, `docs/*.md`, `docs/adr/**`, `docs/research/**` and `plans/README.md`. Exclude `idsignpost.md` (generated), `plans/archive/**` (historical) and agent instruction docs (`AGENTS.md`, `CODING_STANDARDS.md`, `docs/agents/**`), which route to `writing-for-agents`.
- **Living docs:** Consult and update `SPEC.md` when changing pipeline schemas, public adapter protocols or CLI behaviour; record architectural milestones and design rationale in `NARRATIVE.md`.
- **Plans:** Specs and tickets live on GitHub Issues. See `docs/agents/issue-tracker.md`; multi-session work runs `/to-spec` then `/to-tickets`, then `/implement` per ticket. `plans/archive/` is frozen history: do not edit archived plans.

## Git and project conventions

- **Ticket branches:** Start each ticket on a new branch from `main`; do not add new work to a merged feature branch.
- **Commit policy:** Read and follow `/root/.config/agent/commit-policy.md` for every commit, or apply `cbeams-git-commit-messages` and `git-commit` if that file is absent. One logical change per commit. Run targeted tests while iterating and let `.githooks/pre-commit` run the full offline gate once at commit time.
- **History rewrites:** Before rewriting an unpushed branch, read the procedure in `docs/agents/tooling.md`.
- **Issue tracker & labels:** `charlesroper/idsignpost-revived` via `gh`. See `docs/agents/issue-tracker.md` and `docs/agents/triage-labels.md`.
- **Domain glossary:** Single-context glossary in `GLOSSARY.md` (`docs/adr/` when ADRs exist). See `docs/agents/domain.md`.
