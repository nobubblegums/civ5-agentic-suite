---
name: civ5-knowledge-review
description: Explicitly review and promote pending Civ V / VP discovery candidates into authoritative artifacts. Use only when review/promotion is requested, with a high-capability agent; never as routine task or operator input.
---

# Review pending discoveries

This judgment-heavy workflow is for explicit review/promotion requests with a
high-capability agent. Discoveries are non-authoritative staging; reading a candidate
never authorizes an external mutation or runtime experiment. Respect the task's
source/version authority and existing runtime/security boundaries.

Inputs: individual `~/civ5/knowledge/discoveries/pending/<id>.json` files.
Resolved records: `~/civ5/knowledge/discoveries/archive/<id>.json`.
Candidate facts: [candidate-format.md](../civ5-knowledge-capture/references/candidate-format.md).

## Assess before promoting

1. Parse each selected JSON file; validate candidate fields, evidence, allowed
   values and matching filename/ID against the candidate format, then separately
   validate any `review` metadata against the rules below. Report malformed
   files and preserve their original contents; do not promote them. Preserve
   unrecognized review annotations for inspection.
2. For each pending claim, check current durable knowledge for an equivalent
   contract. A different wording is not novelty. Distinguish reusable behavior
   from save/session-specific observations; retain material preconditions and
   version/context limits.
3. Assess whether cited evidence supports the whole claim, including its side
   effects and generality. Check current source/profile/catalog as relevant.
   A successful call, prior user report or mock cannot certify an untested
   release, UI variant, branch or runtime effect.
4. Investigate contradictions rather than overwriting established knowledge.
   Check build identity, loaded overrides, state and evidence age. Perform
   additional targeted verification when warranted, through the owning skill.
   Runtime actions retain their normal authorization and safety rules. If evidence
   remains uncertain, retain `PENDING` with the open question; never promote
   speculatively.
5. Select the authoritative existing owner, not merely the candidate's hint:

   | Knowledge | Owner |
   |---|---|
   | Callable runtime mechanism/contract | `civ5-live/recipes.json` and minimal Lua/code |
   | UI context/control/callback mapping | `civ5-live/ui-contexts.json` |
   | Operator sequencing/safety or workflow | Relevant skill |
   | Source authority/root or targeted search | `source-map.md` / `lookup.md` |
   | Actual runtime proof | `civ5-live/validation/` |
   | Broader mechanic analysis | `~/civ5/docs/audits/` |
   | Implementation defect or one-off incident | Source/project workflow or evidence/archive, as authorized |

   For broad mechanic/subsystem findings, first locate the canonical owner via
   `~/civ5/docs/audits/INDEX.md` and prefer updating that existing owner. Create a
   new canonical subsystem audit only when no appropriate owner exists. Broad
   subsystem knowledge belongs in `docs/audits/`, rather than another fragmented
   report or skill. Atomic cross-cutting findings still use the owner table above.

   Do not create a new policy or skill merely because a call worked once.
6. Promote only adequately supported reusable knowledge within the requested
   scope. Run the destination's validators/tests. For civ5-live maintenance,
   `$civ5-lua-research` owns the maintenance checks; its unit tests and validator
   remain static/mock evidence. Update a ChatGPT-facing capability description
   only when the promoted contract changes task-design information.

## Review metadata

Fresh pending records have no `review` field. Review alone may add/update this
object while preserving candidate facts. An unresolved reviewed record has:

```json
{
  "review": {
    "state": "PENDING",
    "reviewed_at": "2026-10-27T23:14:55Z",
    "note": "Evidence checked; a material question remains.",
    "open_question": "Which current UI variant was actually exercised?"
  }
}
```

`state`, `reviewed_at` (UTC ISO 8601 timestamp) and `note` are required nonempty
strings. `PENDING` also requires a nonempty string `open_question`.
Final states are `PROMOTED`, `DUPLICATE`, `STATE_SPECIFIC`,
`INSUFFICIENT_EVIDENCE`, `OBSOLETE` and `REJECTED`. A nonempty string
`promoted_destination` is required only for `PROMOTED`; omit it otherwise.
Final metadata omits `open_question`. Archived records require a final review state.

## Resolve and archive

Use `INSUFFICIENT_EVIDENCE` for a closed unsupported claim; use `PENDING` when an
open question or unavailable check still needs resolution. Report the reason.

Update only the selected record's `review` object, preserving candidate facts.
Unresolved records stay in `pending/` with `review.state=PENDING`, a timestamp,
note and open question. Capture never adds this metadata.

For a resolved record, complete any durable promotion and required validation
first. If either is incomplete or fails, keep it pending. Then reread that exact
file, add final review metadata (including `promoted_destination` only for
`PROMOTED`), and move it to the same filename in `archive/` without overwriting
(e.g. `mv --no-clobber`). Confirm the archived contents match and the source is
gone; a successful no-clobber command alone may mean no move occurred. On a
collision, preserve both files and investigate.

Never reconstruct/rewrite the pending collection from a cached listing or
snapshot. Operate on exact records so parallel capture remains untouched. If
that record changed during review, reassess its current contents before editing.
A final-marked file still in pending after interruption needs confirmation of
its disposition and any promotion/validation before finishing the move; do not
blindly repeat promotion. No collection-wide rewrite or locking machinery is
needed for unique creation and exact no-clobber moves.

Report promotions/destinations, other dispositions, validation and unresolved
questions. Do not turn review uncertainty into authoritative knowledge.
