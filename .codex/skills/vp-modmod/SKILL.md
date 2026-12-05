---
name: vp-modmod
description: Build or modify a standalone Vox Populi modmod. Use when mod-specific database, localization, Lua, or UI files should live in a separate local modmod folder that must remain untracked/unpushed, while any required VP DLL changes should be generic optional infrastructure suitable to exist without the modmod.
---

# Purpose

Implement a standalone modmod while keeping a strict boundary between:

1. generic tracked VP support, if required; and
2. local modmod-specific content, which must remain untracked and unpushed.

Do not collapse these two layers.

Tracked VP gameplay behavior added solely for the modmod must be inert unless the
modmod's explicit VP-compatible activation gate is active.

# Core architecture rule

Prefer:

```text
tracked VP DLL/support
    generic capability only, safe without the modmod
        ↓
local untracked modmod
    balance/data/localization/Lua/UI/configuration
```

Avoid:

```text
tracked VP DLL
    hardcoded references to one personal modmod's specific buildings/policies/content
```

unless the task explicitly requires such coupling.

# Before implementing

## 1. Decide whether DLL support is required

Ask what can be expressed using existing VP:

- schema;
- SQL/XML data;
- Lua/UI APIs;
- mod actions;
- VFS overrides.

Do not add DLL code if existing generic support is sufficient.

If DLL support is needed, find the closest current VP analogue and implement the
smallest generic capability. Apply `$vp-upstream-change` to that tracked support,
including its DLL, persistence/cache, AI and Lua-binding checks; this skill owns
the separation from mod-specific content.

## 2. Determine absence behavior

The shared VP DLL may run when this modmod is not installed.

Therefore establish:

- the explicit activation gate for any tracked gameplay behavior;
- whether required tables/columns exist without the modmod;
- whether shared schema must be added to CP/VP;
- safe defaults;
- runtime gating;
- whether Lua/localization files are optional.

Shared DLL code must not blindly read modmod-only schema that may not exist.
Do not add schema-probing infrastructure without a demonstrated need.

# Tracked VP changes

Tracked repository changes may include generic:

- DLL support;
- shared schema needed for DLL safety;
- generic Lua API exposure if justified.

They should not contain modmod-specific balance/content unless the user explicitly wants that upstream.

Keep tracked changes minimal and independently understandable.

# Local modmod files

Modmod-specific files may include:

- `.modinfo`;
- SQL/XML balance/content;
- localization;
- Lua;
- UI XML;
- VFS overrides;
- mod-specific assets.

These files are local working content and must remain untracked/unpushed under the user's current workflow.

Do not modify the repository's tracked `.gitignore` merely to hide them unless explicitly requested.

Do not run `git add -A` in a way that stages the modmod.

At the end, verify with `git status --short` that local modmod files remain untracked and unstaged.

# Database/content

Use `$vp-db-validation` whenever effective data or SQL transformation correctness matters.

Prefer explicit, auditable mod SQL over unnecessarily generic algorithms.

When overriding VP data:

- inspect effective baseline rows;
- trace provenance/load order;
- apply the smallest transformation;
- validate against a copy of the baseline DB.

Do not edit upstream VP balance SQL merely because it would be easier than writing the modmod transformation.

# Lua game logic

Lua gameplay logic is acceptable in a modmod when appropriate, but account for the consequences:

- AI may not reason about Lua-only mechanics;
- logic split between DLL and Lua is harder to maintain;
- multiplayer/network behavior may matter.

If the mechanic needs AI understanding or authoritative synchronized gameplay behavior, prefer generic DLL support rather than hiding critical logic in Lua.

# UI / VFS overrides

When overriding VP UI:

- identify non-EUI/EUI paths;
- copy from the current VP version, not an old archived file;
- keep textual changes narrow;
- document that whole-file overrides may need resync after upstream UI changes;
- validate `.modinfo` import/load behavior.

Apply the common [Lua/UI checks](../vp-upstream-change/SKILL.md#luaui) to new or
changed calls and UI code, even when no DLL change is needed. Add any required
binding in tracked generic VP support.

# Mod manifest

Inspect current modmod examples and validate:

- dependency IDs;
- files and required hashes/generated metadata;
- import/VFS settings;
- activation actions/order;
- localization/database loading;
- entry points.

Do not assume files are loaded simply because they exist in the folder.

# AI

Separate two questions:

1. can the game mechanically execute the modmod behavior?
2. can AI understand/value/use it?

If a modmod adds gameplay effects that matter to AI decisions, inspect whether generic DLL AI support is needed.

Do not implement an unrelated AI redesign.

# Validation

Use:

- `$vp-db-validation` for database/localization work;
- targeted source/static checks;
- manifest/VFS checks;
- DLL compile when available;
- Lua/UI runtime test plan;
- `$vp-final-verification` before handoff.

# Final Git-state report

Always report separately:

## Tracked VP changes
List tracked files that may be committed upstream.

## Local modmod
List the modmod folder/files and confirm they remain untracked/unstaged.

## Local reference/tooling
Confirm `.codex/` material was not staged.

# Hard rules

- Never commit/push the modmod under the current workflow unless explicitly asked.
- Never make shared DLL behavior depend unsafely on absent modmod schema/content.
- Never let tracked mod-specific gameplay behavior run without its explicit activation gate.
- Do not move mod-specific balance into upstream VP merely to simplify implementation.
- Do not reuse stale archived VFS/UI copies without resynchronizing them to current VP.
