---
name: vp-db-validation
description: Inspect and validate Vox Populi gameplay/database or localization data using the read-only `~/.codex/vp_references/Civ5DebugDatabase.db` and `~/.codex/vp_references/Localization-Merged.db` snapshots plus repository SQL/XML provenance. Use for DB audits, SQL/XML changes, modmod transformations, localization checks, and effective-value verification.
---

# Purpose

Use the prebuilt database snapshots to answer "what is the effective baseline data?" and to validate proposed database/localization transformations without modifying the reference snapshots.

# Reference files

Use the repository/baseline selected by the task as source authority. These
snapshots do not select a VP version and need not match that source. Consult
[source-map.md](../../references/civ5/source-map.md) only when the pinned
civ5-live runtime/research profile is relevant; it does not route unrelated DB
or implementation work through VP 5.4.8.

```text
~/.codex/vp_references/Civ5DebugDatabase.db
~/.codex/vp_references/Localization-Merged.db
```

Treat both as read-only.

- Gameplay DB: effective game/content tables and schema.
- Localization DB: merged localization, including resolved text keys.

Repository SQL/XML remains necessary for provenance, load order, and deciding which source file should be edited.

Current C++/Lua/UI source remains authoritative for runtime behavior.

# Workflow

## 1. Confirm relevance

Use the DBs when the task depends on effective values, row counts, schema, joins, localization text, or the result of applying SQL.

Do not query them merely for decoration.

## 2. Inspect baseline read-only

Use `sqlite3` or a small script.

Typical checks:

```bash
sqlite3 -readonly ~/.codex/vp_references/Civ5DebugDatabase.db ".schema RelevantTable"
sqlite3 -readonly ~/.codex/vp_references/Civ5DebugDatabase.db "SELECT ...;"
sqlite3 -readonly ~/.codex/vp_references/Localization-Merged.db "SELECT ...;"
```

Never execute UPDATE/INSERT/DELETE/DDL against the originals.

## 3. Trace provenance

Use `rg` against repository SQL/XML for the relevant:

- Type;
- table;
- localization key;
- column;
- UPDATE/DELETE/INSERT.

Establish the current load-order story sufficiently to know where a source change belongs.

If source and effective DB disagree, investigate later overrides or base/DLC interactions.

## 4. Transformation tests

Before applying development SQL:

```bash
cp ~/.codex/vp_references/Civ5DebugDatabase.db /tmp/vp-db-test.db
```

For localization tests when useful:

```bash
cp ~/.codex/vp_references/Localization-Merged.db /tmp/vp-localization-test.db
```

Apply experimental SQL only to temporary copies.

Use unique temporary paths if parallel work could collide.

## 5. Compare before/after

Capture the relevant baseline rows before applying SQL, then query the transformed copy.

Validate invariants specific to the task, for example:

- expected row cardinality;
- no duplicate key combinations;
- intended values changed;
- unrelated rows unchanged;
- foreign references resolve;
- required defaults remain;
- slot/type identifiers remain;
- secondary tables remain unchanged;
- localization keys resolve.

Prefer targeted comparisons over dumping entire large tables.

## 6. Schema-backed DLL work

If a task adds a table/column used by DLL code, verify:

- schema exists in the intended baseline/package;
- default values are safe;
- the relevant `Cv*Entry` or custom query loads it;
- absence behavior is safe for optional modmods.

DB validation does not prove the DLL uses the data correctly; inspect source separately.

# Snapshot freshness

Do not assume the snapshots match the active branch.

When exact correspondence matters:

- sanity-check representative values against current repository source;
- inspect provenance;
- report meaningful mismatch.

If the snapshots are absent or clearly stale, fall back to source reconstruction and state the limitation.

# Localization

For player-facing wording:

- resolve existing `TXT_KEY_*` entries in `Localization-Merged.db`;
- trace the key back to repository localization source when changing it;
- preserve placeholders/icons/pluralization syntax;
- distinguish effective English text from the source file that owns the key.

# Deliverable

Report:

## Baseline
Relevant effective rows/schema.

## Provenance
Where current repository SQL/XML defines or overrides them.

## Transformation
What SQL/XML was tested and against which temporary copy.

## Before/after validation
Task-specific invariants and results.

## Discrepancies
Any source-vs-snapshot mismatch.

## Limitation
Use `VERIFIED_IN_DB` from `~/.codex/AGENTS.md`, identifying the snapshot/copy and
freshness limits. DB validation is not equivalent to launching Civ V/runtime testing.

# Hard rules

- Never modify `~/.codex/vp_references/Civ5DebugDatabase.db` in place.
- Never modify `~/.codex/vp_references/Localization-Merged.db` in place.
- Never commit `.codex` reference material.
- Do not call a temporary SQLite fixture an in-game/runtime test.
