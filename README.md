# HOOMANS
This is made for Codex running inside a hardened WSL instance, for muh safety.  For development, that shouldn’t matter much, the skills and references should be agnostic to the environment and the particular harness you use, though some paths and instructions might need adjusting.

I was last working on proper subagenting, especially for live tests, aiming to use the cheapest feasible agent for a given task. It can handle basic modmod testing, but small-model subagents can sometimes stall the tests. That needs more work.
Another planned feature is a visual analysis and development pipeline, especially for UI adjustments, model ports through Blender, etc.

For live testing on Windows, this "safe" design requires Codex to send requests through a relay hooked to FireTuner. Codex can request game start, stop, and restart, but those operations are owned by the relay, Codex doesn’t run commands in the main Windows shell. It can also request reads of game logs. 

Honestly, I’m not sure how necessary this setup is. You can probably run the agent on your main OS with properly scoped permissions. Porting it for that purpose should be fairly easy for any agent.

# Civ V agentic development suite

Custom Codex skills, development policy, technical knowledge, and the maintained
Civ V / Vox Populi testing tools. The runtime/research profile pins VP **5.4.8**
at `7307aefdf985a4f401a7996a896283557b896e2b`; it does not select the source
repository for unrelated development tasks.

## Contents

| Location | Purpose |
|---|---|
| [.codex/AGENTS.md](.codex/AGENTS.md) | Cross-workflow development policy |
| [.codex/skills/](.codex/skills/) | All 12 custom skills, including capture/review schemas |
| [.codex/references/civ5/](.codex/references/civ5/) | Source authority map and focused lookup recipes |
| [civ5/docs/audits/INDEX.md](civ5/docs/audits/INDEX.md) | Maintained mechanic, architecture, and AI knowledge |
| [civ5/projects/civ5-live/](civ5/projects/civ5-live/) | Recipe runner, Lua, catalogs, examples, mock tests, and redacted historical evidence |
| [civ5/projects/vp-test-relay/](civ5/projects/vp-test-relay/) | Authenticated Windows FireTuner relay, setup, launchers, and mock tests |
| [civ5/knowledge/discoveries/](civ5/knowledge/discoveries/) | Non-authoritative pending and archived discovery records |
| [civ5/scripts/export-chatgpt-sources.sh](civ5/scripts/export-chatgpt-sources.sh) | Existing flat ChatGPT-context exporter; this is not a GitHub sanitizer |

The directory layout mirrors two locations under a user's home directory:
`~/.codex/` and `~/civ5/`. Relative links work in this checkout and after installing
into that layout. Keep support files with their skills, not just `SKILL.md`.

## Installation

Python 3.10+ is required for the helper and export tools; WSL/Linux is the operator
environment and Windows hosts Civ V and FireTuner. Start with a plan:

```bash
python3 scripts/check_export.py
python3 scripts/install.py
```

The installer prints a plan by default. `--apply` copies only the files listed in
the export manifest into `~/.codex/` and `~/civ5/`. It refuses to overwrite different
existing files unless `--overwrite` is explicitly supplied. Custom destinations
are available with `--codex-root` and `--workspace-root`; the existing operator
documentation and full source validator expect the conventional home layout.
It does not install an application configuration, approval rules, plugins,
credentials, reference checkouts, databases, or game files.

Review [the policy](.codex/AGENTS.md) for your workspace before using it as global
agent instructions. Configure the Windows relay using
[its setup instructions](civ5/projects/vp-test-relay/README.md), then install the
matching token locally in WSL. Generate a new token; no real token is distributed.

The helper's read-only CLI and mock tests run directly from this checkout.
Actual gameplay testing requires your own Civ V/FireTuner installation, CP/VP,
and the configured relay. Read each recipe's guards and evidence limits before
dispatching gameplay changes.

## Local dependencies

The source corpus and full validator use separately supplied material:

- The pinned upstream VP checkout; identify it using the revision above.
- Your own game and SDK files for shipped UI/API research.
- Read-only reference checkouts identified by
  [helper-sources.json](civ5/projects/civ5-live/helper-sources.json) and
  [corpus.json](civ5/projects/civ5-live/corpus.json).
- Optional locally generated gameplay/localization snapshots and the separately
  obtained historical modding guide; see
  [.codex/vp_references/README.md](.codex/vp_references/README.md).

Original recovered source and crash artifacts cited by audits are historical
evidence, not bundled dependencies. The full `validate.py` additionally requires
the installed skills and corpus roots, including historical crash evidence. It
cannot pass against this export alone. Do not fetch proprietary game files from
untrusted mirrors or treat a reference database as current runtime state.

## Checks

```bash
python3 scripts/check_export.py
python3 -m unittest discover -s civ5/projects/civ5-live/tests -v
```

Run the relay suite **from `civ5/projects/vp-test-relay/`**, so its local imports
resolve:

```bash
python3 -m unittest discover -s tests -v
```

Some mock tests execute Lua 5.1 and skip those cases when that interpreter is
unavailable. The mock suites do not launch Civ V. The full source validator,
after installing the external corpus, is:

```bash
python3 "$HOME/civ5/projects/civ5-live/validate.py"
```

These are static/mock checks, not a DLL compilation or a fresh gameplay run.
Historical `RUNTIME_TESTED` records retain their original scope; several recipe
branches remain untested or blocked for research.

## Publication scope and provenance

This is a fresh export with no inherited Git history. Personal home paths and
local relay endpoints in evidence were normalized. Links to included files are
relative; omitted historical artifacts are marked as external evidence. No
conversation transcripts, account state, credentials, local approval rules,
large databases, installations, compiled binaries, or old toolkit are included.

[EXPORT_MANIFEST.json](EXPORT_MANIFEST.json) records original source hashes and
the exported hashes. Hashes embedded inside historical observations refer to
their original private artifacts; the manifest identifies the publication bytes.
Normalization is not a new verification of those observations. Pending discovery
records remain non-authoritative; this export does not promote or resolve them.

Adapted code retains its
[third-party notices](civ5/projects/civ5-live/THIRD_PARTY_NOTICES.md) and provenance.
A license for the original suite material has not yet been selected.
