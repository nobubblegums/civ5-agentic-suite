---
name: civ5-knowledge-capture
description: Record concise non-authoritative Civ V / VP discovery candidates after a completed coherent task. Capture only clearly novel, resolved reusable contracts; skip uncertain or routine facts. No promotion or review.
---

# Capture a resolved contract

Run after requested work is complete, at a coherent task/session boundary.
Prefer false negatives: uncertainty about novelty, evidence or reuse means **skip**.
Do not interrupt execution or research just to produce a candidate.

This skill preserves atomic reusable contracts and isolated discoveries, not a
broad subsystem audit with many interacting findings. In an authorized audit or
consolidation task, merge substantial resolved mechanic knowledge directly into
its canonical `~/civ5/docs/audits/...` owner (route through `INDEX.md`); do not
package an entire subsystem as discovery candidates. Capture itself grants no
authority to change durable owners.

Appropriate: “CustomMod DB options require MOD_OPT_DECL + MOD_OPT_CACHE + public
macro + enabling DB row.” Inappropriate: “the entire city-production decision
pipeline.” Novelty and evidence checks still apply to the atomic example.

A candidate must pass every check:

1. This task resolved an unknown call/context/argument/precondition, reusable
   side effect/failure mode, source mapping or contradiction with current knowledge.
   Successful use of a known recipe does not qualify.
2. The evidence establishes a reusable contract for an identified version/profile.
   Exclude save/session state, object/context IDs, coordinates, balances, turns,
   legal choices, ordinary state-dependent failures, source line numbers and obvious
   search results. Record the resolved contract, not the search history.
3. Check pending records and the obvious existing destination for an equivalent claim,
   using a targeted read/search. Skip duplicates. If novelty cannot be established
   cheaply from the task and those checks, skip. Do not broaden research or
   search/read the archive.

For a qualifying finding, read the [capture fields](references/candidate-format.md#capture-fields).
Create one concise JSON object in `~/civ5/knowledge/discoveries/pending/<id>.json`;
maximum three candidates per coherent task. Use exclusive creation (e.g. Python
`open(path, "x")`); on collision choose a new unique ID/filename, never overwrite.
Use the destination already evident from the task, or `unassigned`; do not
investigate destinations. If a required field cannot be filled confidently, skip.

Create new pending files only: never rewrite/delete existing records, add review
metadata, promote a claim, change durable owners or update runtime status.
Candidates are non-authoritative and reviewed separately through
`$civ5-knowledge-review`. No qualifying discovery means no write.
