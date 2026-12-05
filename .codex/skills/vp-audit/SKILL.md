---
name: vp-audit
description: Read-only audit and archaeology of Vox Populi mechanics. Use when the user wants to understand how a current VP system works, including data/configuration, runtime call paths, human vs AI behavior, UI/Lua exposure, caching, serialization, triggers, and edge cases, before deciding on a bugfix, improvement, VP feature, or modmod.
---

# Purpose

The task-selected repository/baseline governs the audit. For the pinned
civ5-live runtime/research profile, use the approved roots in
[source-map.md](../../references/civ5/source-map.md). For one unknown Lua/UI
operation use `$civ5-lua-research`; for an already-recorded operation use
`$vp-live-test` or `$civ5-runtime-control` directly. This skill owns broader
mechanic/call-path analysis, not mandatory rediscovery before runtime queries.

Establish how the current VP implementation actually behaves.

This skill is read-only with respect to VP/game source unless a separate
implementation task explicitly begins. Audit and consolidation tasks may create
or update durable audit documentation; substantial resolved findings should not
remain only in chats or temporary handoffs.

Do not start by designing a fix. First establish the mechanic, its call paths, and its important edge cases.

# Evidence order

Use:

1. current repository source for runtime behavior;
2. current effective DB snapshots when database state matters;
3. repository SQL/XML for provenance and load order;
4. `~/.codex/vp_references/VP_Modding_Guide.txt` selectively as a search/architecture map;
5. prior audits/reports as starting models, with current-source verification;
   older comments/forums only as supporting historical context.

Use the evidence labels defined in `~/.codex/AGENTS.md` when uncertainty matters.
Perform Phase 0 before source archaeology. Current task-relevant source/data
remain authoritative when maintained knowledge conflicts or differs in version.

# Audit workflow

## Phase 0 — Durable knowledge lookup (mandatory)

1. Search `~/civ5/docs/audits/INDEX.md` for the mechanic, concept, aliases and
   important source symbols. If the index is absent or has no route, search the
   existing audits directly before creating an owner.
2. Read the canonical audit owner(s).
3. Establish what is already source-audited, what has runtime evidence, what is
   instrumented, and what remains uncertain or version-sensitive.
4. Reuse established findings within their recorded evidence/version limits.
5. Source-audit only unresolved or delta-sensitive parts. Do not rediscover an
   entire subsystem that already has a maintained canonical audit.

A detailed canonical audit or high-quality prior audit targeting a nearby VP
version is a starting model. Current source remains authoritative, but nearby
hotfix-scale versions, especially 5.4.x, normally require targeted delta
verification rather than complete subsystem re-archaeology. Expand verification
when actual differences, contradictions or missing evidence warrant it.

## 1. Define the exact question

Restate the mechanic or behavior being investigated in operational terms.

If the user asks a broad question, split it into concrete subquestions such as:

- what triggers this behavior?
- which player/city/object owns the state?
- what data/configuration controls it?
- how does human behavior differ from AI behavior?
- is this automatic, event-driven, per-turn, or manually triggered?
- what happens in exceptional states?

Do not expand into unrelated systems.

## 2. Find the entry points

Use targeted `rg` searches.

Look for:

- public functions/APIs named by the user;
- database column/table getters;
- Lua bindings;
- UI callbacks;
- AI callers;
- event/turn-processing callers;
- process/add/remove/update functions.

Prefer call-path reconstruction over a file-name dump.

## 3. Trace the lifecycle

For a system-level audit, cover the relevant subset of:

1. database/configuration;
2. `Cv*Entry` loading/caching;
3. persistent or cached runtime state;
4. calculations;
5. triggers/callers;
6. human decision path;
7. AI decision path;
8. Lua/UI exposure;
9. serialization/synchronization;
10. logging/debugging;
11. packaging/gating.

Do not mechanically discuss all eleven if they are irrelevant.

## 4. Separate human and AI behavior

Never assume they share a decision path.

Establish separately:

- how candidates are generated;
- how eligibility is checked;
- how choices are scored/selected;
- how the selected action is applied;
- how often or when the logic runs.

If the final application path is shared between human and AI, identify that explicitly.

## 5. Check current effective DB state when relevant

If the mechanic depends on database values or rows, use `$vp-db-validation`.

Do not infer effective values solely from one SQL source occurrence when later updates/load-order effects may exist.

## 6. Check special states

Audit only the states that materially affect the question. Common examples include:

- human vs AI;
- puppet/occupied/resistance/endangered cities;
- current state vs hypothetical state;
- free vs real buildings;
- EUI vs non-EUI;
- enabled vs disabled runtime options;
- multiplayer;
- save/load;
- missing optional mod content.

## 7. Compare apparently duplicated paths

VP frequently has multiple similar-looking implementations.

Before claiming duplication or inconsistency, verify whether the paths serve different contexts such as:

- UI display vs gameplay;
- AI approximation vs exact runtime calculation;
- city-local vs player-global;
- live vs cached/hypothetical.

# Historical guide usage

Search `~/.codex/vp_references/VP_Modding_Guide.txt` selectively when unfamiliar architecture makes repository search expensive.

Useful topics include:

- DB ↔ DLL plumbing;
- `Cv*Entry::CacheResults`;
- `processBuilding` / object processing;
- caches;
- turn processing;
- AI scoring;
- serialization/sync;
- logging;
- multiplayer.

Treat guide details as `GUIDE_PATTERN` until confirmed in current source.

# Deliverable

Prefer a conceptual report with exact code references. Durable reusable audits
belong in the canonical owner routed through `~/civ5/docs/audits/INDEX.md`.
Merge into that owner; create a new subsystem owner only if none fits. Temporary
reviewer/session coordination belongs under `~/civ5/docs/handoffs/`.

Typical structure:

## Observed behavior
What the game currently does.

## Trigger / call path
What invokes it and when.

## Data/configuration
Tables, columns, Defines, options, and effective values that matter.

## Human behavior
Manual/automatic flow, UI or Lua entry points, safety rules.

## AI behavior
Automatic invocation, scoring/selection, application path.

## State/caching/persistence
Only where relevant.

## Edge cases
Important special states and limitations.

## Intervention points
Where a future fix/feature could be made, without implementing it.

## Uncertainties
Anything not established from available source/data.

# Hard rules

- Do not modify VP/game source during an audit. Documentation maintenance is
  permitted within the audit/consolidation task; implementation requires its own
  explicitly begun task.
- Do not silently turn an audit into a cleanup/refactor.
- Do not infer behavior from function names alone.
- Do not claim runtime verification when only source inspection was performed.
