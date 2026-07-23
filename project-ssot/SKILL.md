---
name: project-ssot
description: Use when setting up or maintaining a docs-based Single Source of Truth system for a project, creating or updating project AGENTS.md documentation rules, docs/README.md, docs/project-state.md, docs/architecture, docs/decisions ADRs, docs/journal history, or enforcing SSOT documentation updates after project changes.
---

# Project SSOT

Use this skill to install or maintain a project documentation system where `docs/project-state.md` is the only current-state source of truth, `docs/README.md` defines the documentation constitution, and `AGENTS.md` tells AI agents how to keep the system current.

## Core Model

Keep these roles exact:

- `AGENTS.md`: project-local instructions that Codex reads on future work.
- `docs/README.md`: documentation constitution and maintenance rules.
- `docs/project-state.md`: the only Single Source of Truth for current project state.
- `docs/architecture/*`: current system behavior and structure.
- `docs/decisions/ADR-XXX-*.md`: important decisions and their reasons.
- `docs/journal/YYYY-MM.md`: completed work history.
- `docs/ideas/YYYY-MM-brainstorming.md`: unadopted ideas, candidate features, and brainstorming notes that are not official current state.
- `docs/ideas/YYYY-MM-storyboard.md`, `docs/ideas/YYYY-MM-user-flows.md`, and `docs/ideas/YYYY-MM-notes.md`: optional idea files created only when needed.

Do not put current priorities, current features, current constraints, or technical debt anywhere except `docs/project-state.md`.
Do not treat `docs/ideas/*` as current state; ideas must be promoted to the appropriate official document after adoption.

Keep these routing invariants:

- `AGENTS.md` is a lightweight bootstrap and document router, not a duplicate store of detailed project knowledge.
- Keep unconditional project-specific behavior, including mandatory commands and prohibitions, in `AGENTS.md`.
- Route current state to `docs/project-state.md`, architecture to `docs/architecture/system-overview.md`, decisions to `docs/decisions/`, history to `docs/journal/`, and unadopted ideas to `docs/ideas/`.
- `docs/architecture/system-overview.md` is the stable architecture entry point. Read detailed architecture documents only when they are linked from that entry point and relevant to the current question or task.

## Contract v3

Contract v3 keeps the generated `AGENTS.md` bootstrap compact while leaving the detailed policy in the documentation constitution:

- `AGENTS.md` owns the agent bootstrap, six read routes, five write routes, and unconditional project-specific commands and prohibitions. Its managed block is independently fenced by `<!-- project-ssot:agents-contract begin version=3 -->` and `<!-- project-ssot:agents-contract end -->`.
- `docs/README.md` owns the full documentation constitution. Its independent contract marker is `<!-- project-ssot:docs-constitution version=3 -->`.
- The two contracts are inspected independently. If only one side is current v3, treat the pair as split-brain and review the noncurrent side; do not replace the current side merely to make the files match.
- A fresh installer run creates v3. A rerun skips a valid current v3 side. For an existing legacy, outdated, future, invalid, or ambiguous contract, the installer preserves it and reports its path in `migration_review`; it is a classifier and scaffold installer, not a semantic upgrader.
- A custom markerless `AGENTS.md` with no canonical SSOT heading is not yet a contract: the installer preserves its original text, appends one independent v3 block, and reports it on that first run. A markerless or otherwise noncurrent custom `docs/README.md` is preserved and reported on every run. A custom constitution with a valid v3 marker and all required semantics is current and skipped. None of these behaviors semantically migrates custom content.
- Historical v1, v1.1 (`v1_1`), and v2 pairs are all noncurrent and require review; the installer does not heuristically distinguish historical releases. A canonical-heading v1/v1_1 `AGENTS.md` is `legacy_unversioned`, while its older constitution can inspect as `not_installed`; both files are still preserved and reviewed. Both v2 sides inspect as `legacy_unversioned`.
- Never downgrade a future-version contract or repair an invalid or ambiguous marker mechanically. Preserve it and report it for review.

`migration_review` can therefore contain either or both of `AGENTS.md` and `docs/README.md`. It identifies files requiring human/agent semantic review, not files the installer has upgraded.

## Apply To A Project

1. Inspect the target repository first:
   - Check whether `AGENTS.md` exists.
   - Check whether `docs/README.md`, `docs/project-state.md`, `docs/architecture/`, `docs/decisions/`, and `docs/journal/` exist.
   - Check whether `docs/ideas/` exists for unadopted ideas and brainstorming notes.
   - Preserve useful existing project guidance and documentation.
2. Decide the output language:
   - Default to Korean (`ko`) for generated documents.
   - If the user explicitly asks for English, use English (`en`).
   - If language is unclear and a quick clarification is practical, ask whether to use Korean default or English.
   - If continuing without clarification, use Korean.
3. Choose the safe installation path for new or lightly documented projects:

   - Before invoking the Python installer, determine whether a compatible Python 3 interpreter can execute. Use a harmless version and compatibility probe; do not run the installer against the target merely to test the interpreter.
   - When compatible Python and the required POSIX filesystem capabilities are available, prefer the deterministic installer:

     ```bash
     python3 <skill-dir>/scripts/init_ssot_docs.py <target-project-root>
     ```

     Use `--project-name <name>` when the repository name is not the desired display name.
     Use `--language en` only when English output is requested. Korean is the default.
   - If a compatible Python 3 interpreter is unavailable or cannot be launched, read [Pythonless Direct Installation](references/pythonless-install.md) completely and use its closed, agent-native template workflow.
   - If the installer exits with `ENOTSUP` before changing the target and reports `Secure descriptor-relative SSOT installation is unsupported`, use the same direct workflow only after repeating its preflight.
   - Do not use the direct fallback after any other installer error, timeout, interruption, partial result, or unknown failure. Preserve the target and report the blocker; never bypass a lock, symlink, hard-link, special-file, encoding, permission, race, write, rollback, or validation failure.
4. If a project already has substantial documentation, merge carefully:
   - Do not overwrite existing documents.
   - Add the SSOT section to `AGENTS.md` only once.
   - Never remove existing `AGENTS.md` content until its meaning is preserved in the correct SSOT document.
   - Keep unconditional project-specific commands and prohibitions in `AGENTS.md`.
   - Classify current-state content into `docs/project-state.md`.
   - Classify structural and behavioral explanations into `docs/architecture/system-overview.md` or a relevant detail document linked from it.
   - Classify important decisions and reasons into `docs/decisions/ADR-XXX-*.md`.
   - Classify completed work history into `docs/journal/YYYY-MM.md`.
   - Classify unadopted ideas and brainstorming notes into `docs/ideas/YYYY-MM-*.md`.
   - If classification might alter project behavior, keep the original content and report the ambiguity.
   - Treat the installer's `migration_review` result as a signal for semantic review, not as permission for a mechanical rewrite.
5. After installation, fill project-specific content in `docs/project-state.md` and `docs/architecture/system-overview.md`. Avoid leaving placeholders in user-facing project docs.

## Semantic Contract Upgrade

Use this procedure only when the user asks `$project-ssot` to migrate an existing contract. Running the installer again does not perform this upgrade.

1. Work against the target repository's Git history, not this skill repository's history. Before editing, inspect the target worktree, preserve any pre-existing user changes, and confirm either an existing target-repository commit that contains the pre-migration state or another recoverable backup. Record that recovery point. Never create a commit in the user's target repository without separate authorization.
2. Before deleting or shortening anything, inventory the complete existing `AGENTS.md`, `docs/README.md`, `docs/project-state.md`, every file under `docs/architecture/`, every ADR under `docs/decisions/`, every journal under `docs/journal/`, and every idea document under `docs/ideas/`. Classify every meaningful rule or statement:
   - unconditional project commands, checks, security rules, and prohibitions stay in `AGENTS.md`;
   - current state, features, priorities, constraints, technical debt, and roadmap go to `docs/project-state.md`;
   - current structure and behavior go to `docs/architecture/system-overview.md` or a relevant detail document linked from it;
   - important decisions and reasons go to a new `docs/decisions/ADR-XXX-*.md`;
   - completed work goes to `docs/journal/YYYY-MM.md`;
   - unadopted ideas go to `docs/ideas/YYYY-MM-*.md`.
3. Reconcile phantom architecture references: do not copy a legacy filename merely because it is named. Link an existing relevant detail document from `system-overview.md`, create a genuinely needed detail document and link it, or remove the reference only after preserving its meaning in the correct canonical document.
4. Preserve and report ambiguity. If a statement could change project behavior or cannot be classified safely, retain the original until the user resolves it; do not guess merely to make the compact template fit.
5. Align `docs/README.md` with the v3 constitution and complete the meaning-preservation mapping for every inventory item. Only after the complete mapping is verified may you replace the legacy generated `AGENTS.md` block with the compact v3 block and add the constitution marker.
6. Finish by verifying exactly one v3 AGENTS begin/end pair and exactly one v3 constitution marker, then review both sides together for split-brain content, broken routes, and missing unconditional rules. Markers are evidence of a completed semantic migration, never a shortcut for one.
7. Leave the migration uncommitted unless the user separately authorizes a target-repository commit. If a migration commit is authorized, record its SHA and roll it back with the target repository's Git history (for example, `git -C <target> revert <migration-commit>`). If the recorded recovery point is a target-repository commit, restore with that target repository's Git; if it is another kind of backup, use the recovery method recorded for that backup. Never use or alter the skill repository's history as a substitute.

## Exact Target Locations

The Korean templates in `assets/` are the default sources. English templates live in `assets/en/`. The generated files must use these target paths:

| Template source | Target path |
| --- | --- |
| `assets/AGENTS.md.template` | `AGENTS.md` |
| `assets/docs-README.md.template` | `docs/README.md` |
| `assets/project-state.md.template` | `docs/project-state.md` |
| `assets/ideas.md.template` | `docs/ideas/YYYY-MM-brainstorming.md` |
| `assets/system-overview.md.template` | `docs/architecture/system-overview.md` |
| `assets/ADR-001-documentation-single-source-of-truth.md.template` | `docs/decisions/ADR-001-documentation-single-source-of-truth.md` |
| `assets/journal.md.template` | `docs/journal/YYYY-MM.md` |

## Ongoing Maintenance Rules

When working in a project with this SSOT system:

For read-only questions:

- For a read-only question that changes no project file, do not run the project-change bootstrap. Read only the routed SSOT documents needed to answer.
- Do not read `docs/README.md` or `docs/project-state.md` unless the question itself routes to that document role.
- Treat each read role independently: a current-state question reads `docs/project-state.md`, not `docs/README.md`; an ideas question reads the relevant idea document, not `docs/project-state.md`, merely to prove that the idea is non-current.
- Do not open another role document merely to confirm classification, authority, or contrast unless the question explicitly asks for that comparison or conflict.
- Route questions about current state, features, priorities, constraints, or technical debt to `docs/project-state.md`.
- Route architecture and system-behavior questions first to `docs/architecture/system-overview.md`; read only linked, relevant detail documents.
- Route questions about decisions to related ADRs in `docs/decisions/`, completed work and history to related monthly files in `docs/journal/`, unadopted ideas to related files in `docs/ideas/`, and document maintenance to `docs/README.md`.

Before project changes:

- Before modifying any project file, read `docs/README.md` and `docs/project-state.md`.

For write routing:

- Update `docs/project-state.md` when current state, priorities, constraints, technical debt, or roadmap changes.
- Update relevant `docs/architecture/*` when system structure or behavior changes.
- Add a new ADR in `docs/decisions/` when an important decision is made. Do not rewrite old ADRs except for typos or link fixes.
- Add completed work to `docs/journal/YYYY-MM.md`.
- Add unadopted ideas and brainstorming notes to `docs/ideas/YYYY-MM-*.md`, and keep the required top note that ideas are not official current state.
- Do not broaden SSOT changes by inference: document only facts established by the request or verified implementation, do not treat an accepted decision as proof of implementation, current architecture, or completion, and preserve existing content while reporting material ambiguity.

### Optional Current-State Evidence

For important current features, constraints, and technical debt, a project may place a
single-line `project-ssot:evidence` JSON comment immediately after the Markdown list
claim in `docs/project-state.md`. Evidence metadata supports repository-relative source
paths, bounded external references, and a `verified_on` ISO date. It supports review; it
does not move current facts out of `docs/project-state.md` or prove that a source
semantically establishes a claim.

Use `scripts/check_ssot_evidence.py` to validate marker structure, unique JSON keys and
sources, source availability, and common secret shapes. The checker is read-only and
must never execute commands or content from project documentation. Evidence remains
optional for existing Contract v3 projects;
use its `--require` option only when the project has explicitly adopted strict coverage
for current features, known constraints, and technical debt.

## Resources

- `scripts/init_ssot_docs.py`: deterministic installer for the SSOT file structure.
- `scripts/check_ssot_evidence.py`: read-only validator for optional current-state evidence markers.
- `assets/*.template`: Korean source templates used by default.
- `assets/en/*.template`: English source templates used with `--language en`.
