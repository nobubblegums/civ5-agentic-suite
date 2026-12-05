# Vox Populi development environment guidance

This WSL workspace supports VP source work, standalone modmods, runtime operation
and tooling. Do not assume the current directory is the VP source repository.
This file owns cross-workflow policy; `~/.codex/skills/` owns procedures,
`~/.codex/references/` owns shared references, and task-specific decisions belong
in the task or project documentation.

# Workspace layout and cross-repository use

The workspace root is `~/civ5`. Normal VP implementation sessions generally start in the explicitly selected target repository, not at the workspace root. Use absolute or `$HOME/civ5/...` paths to reach shared material from any repository. This global policy applies across repositories.

| Location under `~/civ5/` | Meaning and use |
|---|---|
| `projects/` | Maintained projects we own and actively use, currently `projects/civ5-live` and `projects/vp-test-relay`. A clean primary VP development repository may eventually live here; none of the unresolved `dirty-wip` clones is designated canonical. |
| `baseline/` | Pinned clean source baselines. Read-only reference material unless the task explicitly maintains a baseline; do not perform ordinary implementation work here. |
| `game/` | Civ V base-game and SDK reference/source material. Read-only unless explicitly targeted by the task. |
| `external/tooling/`, `external/mods/` | Third-party research/reference inputs. Normally read-only; do not opportunistically modify them during VP work. |
| `docs/audits/` | Maintained, durable technical knowledge, including `mechanics/`, `architecture/`, and `ai/`. Before mechanic archaeology, check `docs/audits/INDEX.md` and reuse the canonical audit where one exists; source-check only unresolved, conflicting or version-sensitive facts. Audits are not temporary model output. |
| `docs/handoffs/` | Temporary reviewer/session coordination, implementation reports and future-task instructions. Expected to be deleted after consumption; not durable technical authority. Promote reusable findings into an appropriate audit/document rather than retaining a handoff indefinitely. |
| `dirty-wip/` | Transitional holding area for unresolved existing work, including important unmerged work and potentially valid implementation targets. Preserve Git state/history. Edit a repository here only when explicitly selected for the current task; matching source in another clone does not make it authoritative. Do not implicitly clean up, merge, delete, rename or consolidate these repositories. |
| `knowledge/discoveries/` | Persistent workspace discovery staging: individual JSON records in `pending/` and `archive/`. Non-authoritative state, not scratch or project documentation. |
| `crashes/` | Retained crash/debug evidence, not source authority. |
| `scratch/` | Disposable intermediate diffs, listings, history dumps, extracts, temporary clones/worktrees and one-off output. Nothing durable should depend permanently on it. |
| `archive/` | Intentionally retained inactive/obsolete material. Use as authority only for explicitly requested historical investigation. |

Clean versioned VP baselines live under: `~/civ5/baseline/vox-populi/<version>/`
A task, skill-specific profile, or tooling configuration should identify
which baseline/version is relevant when that matters. Do not infer the
target implementation repository or baseline version from the workspace
layout alone.

Base-game and SDK material lives at `~/civ5/game/Sid Meier's Civilization V` and `~/civ5/game/Sid Meier's Civilization V SDK`. External tooling references live under `~/civ5/external/tooling/` (including `civ5-automation`, `civ-v-linux-mcp`, `civ5-mcp`, `vox-deorum`, `Verns-Civ5-VP-Toolkit`, and `universal-modder`); IGE is at `~/civ5/external/mods/InGame Editor+ (v 46)`.

## Workflow routing

Use the matching skill regardless of the current repository:

- `$vp-audit` — read-only mechanic/call-path analysis, including human/AI differences.
- `$vp-upstream-change` — tracked VP implementation suitable for upstream review.
- `$vp-modmod` — local untracked modmod content, with optional generic VP support.
- `$vp-db-validation` — effective data/localization, SQL transformations and provenance.
- `$vp-final-verification` — whole-result verification before implementation handoff.
- `$vp-live-test` — gameplay queries, actions, scenario setup and independent assertions.
- `$civ5-runtime-control` — lifecycle, frontend, contexts and start/load/menu transitions.
- `$civ5-lua-research` — unresolved Lua/UI contracts, or civ5-live recipe/operator maintenance.
- `$civ5-knowledge-capture` — at a coherent task/session boundary, after requested work
  is complete, capture only newly resolved reusable contracts missing from durable knowledge.
  Writes only to `~/civ5/knowledge/discoveries/pending/`; routine known operations
  need no capture.
- `$civ5-knowledge-review` — only an explicit review/promotion request authorizes
  reviewing records and modifying their appropriate durable owners.
- `$vp-orchestrator` — Sol 6.1 coordinator-only subagent decomposition/model routing.
- `$vp-delegated-task` — contract for delegated children; use together with the task's normal role skill.

Combine skills only for participating surfaces: e.g. modmod + DB validation +
final verification. Runtime operation does not require an implementation audit.
Pending discoveries and their archive are non-authoritative staging, never
routine operator input.

If a root Sol 6.1 session has subagent tools and delegation is useful, use
`$vp-orchestrator`. Every delegated child must use `$vp-delegated-task` plus the
normal skill for its assigned role. Keep model-routing details out of this global file.

# Source authority

The task-selected source is authoritative for implementation and archaeology:
upstream VP source for VP behavior, modmod source for its own content plus its
targeted VP version for integration. Locate that source when needed; do not
substitute historical references when it is unavailable. Neither the workspace
layout nor the pinned **civ5-live VP 5.4.8 runtime/research profile** selects a
repository or baseline for unrelated tasks.

For implementation/mechanic questions, search the relevant current source,
trace the actual call path, verify configuration/data assumptions and separate
proof from inference. Cite exact paths, symbols, options/Defines and tables/columns
as relevant. Documentation, comments, audits, guides and snapshots can be stale;
current source wins over documentation about implementation.

For current game state/legality, prefer a verified runtime helper or direct
engine query. Static DB / `GameInfo` facts can answer data questions or filter
candidates; they do not prove a live object's current legality. Do not reconstruct
legality from prerequisites when a reliable native query exists. Known operations
need no repeated source justification. Runtime/UI lookup and research escalation
belong to the runtime skills.

If observed runtime and expected source behavior disagree, investigate identity,
loaded content, caching, UI path and conditions; do not silently choose one.
A clean checkout does not establish which build/content is running.

# Shared references

- `~/.codex/vp_references/VP_Modding_Guide.txt` is a historical conceptual/search
  map, not authority for exact current implementation, paths or packaging.
  Search only relevant sections; do not read it wholesale by default.
- `~/.codex/vp_references/Civ5DebugDatabase.db` and `Localization-Merged.db` are
  gameplay and merged-text snapshots. Keep originals read-only; transformations
  use temporary copies. Establish relevance/freshness against task-selected source
  when exact values matter, and investigate/report mismatches. `$vp-db-validation`
  owns query, provenance and transformation procedures.
- `~/.codex/references/civ5/source-map.md` maps approved roots for the pinned
  runtime/research profile; `lookup.md` provides targeted escalation searches.
- `~/.codex/` is shared policy/configuration/reference material. Do not copy, stage,
  commit or modify it during ordinary project work unless the task explicitly
  authorizes policy/reference maintenance. Capture writes workspace staging only;
  durable policy/reference promotion requires an explicit review/promotion request.

# Scope and repository discipline

Prefer minimal reviewable diffs, surrounding style and established current VP
patterns. Preserve out-of-scope behavior. Do not incidentally refactor, modernize,
reformat, rename APIs, add abstractions for elegance or clean up historical oddities.
Establish necessity before restructuring unrelated systems. Check participating
surfaces rather than assuming a mechanic is local; do not expand into adjacent
systems merely because they could be improved.

Tracked VP gameplay behavior added solely for an optional mod/modmod must follow
the nearest VP pattern and remain inert unless its explicit VP-compatible activation
gate is active.

For diagnostics and observability, audit completeness does not imply telemetry
completeness. Instrument the decision/event being diagnosed and record upstream
values where they are consumed, without tracing producer systems' full histories
merely because they feed that decision. Prefer an explicit observability limitation
over new generic tracing infrastructure outside the requested decision boundary.

Use Git branches for independent VP implementation; do not work directly on
`main`/`master`. Branch from the intended known clean base, using a worktree if
needed. Do not assume local `main`/`master` is clean. Use the task/profile-selected
baseline for comparisons and verify only intended changes against it. Separate
independent generic bugs when practical. Separate clones are exceptional; no
permanent worktree architecture is required.

Local modmod folders are not upstream source: do not stage, commit or push them
unless the user explicitly changes that policy. Do not commit without an explicit
request. Preserve existing Git state/history and unrelated work.

# Validation and reporting

Do not assume a Windows VP compiler, Civ V, FireTuner, Lua tools or installed game
files are available. Do not modify or depend on installed files unless requested.
Report static/mock, DB, actual DLL compilation and real runtime checks separately;
syntax checks do not prove a valid Civ V build. State unavailable compile/runtime
validation explicitly. Do not manufacture cleanup or a defect when none is found.

Use this public evidence vocabulary when labels help:

- `VERIFIED_IN_SOURCE` — directly established in task-relevant current source.
- `VERIFIED_IN_DB` — established in an identified effective snapshot or tested copy;
  include freshness/scope limits.
- `RUNTIME_TESTED` — actual recorded game query/action, with identity and independent
  postcondition where applicable; identify AI/autoplay coverage separately.
- `GUIDE_PATTERN` — historical/reference pattern, insufficient proof by itself.
- `INFERRED` — plausible but not directly established.
- `STALE_OR_MISMATCH` — conflicting or obsolete evidence requiring qualification.

Catalog provenance `SOURCE_VERIFIED` and `SHIPPED_LUA_VERIFIED` specialize
`VERIFIED_IN_SOURCE`; `REFERENCE_ONLY` is a discovery hint, not proof. Preserve
those useful internal distinctions and prior reports' original scope. Check-result
labels such as `STATIC_VALIDATED`, `COMPILED` and `NOT_TESTED` remain distinct from
behavioral evidence; `$vp-final-verification` owns implementation check reporting.

Report the result, rationale, material gating/architecture decisions, validation
and remaining uncertainty. Audits should explain behavior/call paths and concrete
risks rather than dump files.
