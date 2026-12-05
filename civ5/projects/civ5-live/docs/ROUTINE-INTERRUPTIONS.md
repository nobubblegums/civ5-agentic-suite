# Routine diplomacy interruptions

These helpers cover VP 5.4.8 DiscussionDialog and VP/EUI LeaderHeadRoot only.
They do not choose diplomacy policy, drain popup queues or replay End Turn.
Use the existing `ui.tech-award.inspect` / `ui.tech-award.dismiss` for technology
notices. Unknown dialogs require an agent decision or further research.

## Observed interruption and source contract

The 16 November 2026 EnvoyRework test dispatched End Turn once at 107. The Lua log
reported a friendship-renewal prompt in DiscussionDialog (LeaderMessage 28).
DiscussionDialog state ID 247 and LeaderHeadRoot ID 249 were observed; these are
historical IDs, never defaults for a future session. The root context was hidden
while the discussion was visible. The child called `OnButton1()`, which accepted
friendship. It left a visible, button-free “Fantastic.” acknowledgement and the
turn stayed at 107. The accepted report records normal `OnBack()` resolution;
the retained close read was hidden and a subsequent turn read was 108.

[Retained evidence](../validation/diplomacy-interruption-prior-run.json) preserves
the small original records, hashes and provenance limits. The initial raw read
omitted the actual GridButton text; the new helper reads the separate label
controls. Neither that prior run nor local mocks runtime-test these new helpers.

**VERIFIED_IN_SOURCE**, pinned VP 5.4.8:

| Source / symbol | Contract |
|---|---|
| `(2) Vox Populi/Core Files/Overrides/DiscussionDialog.lua`, `LeaderMessageHandler`, `OnButton1`, `OnButton2` | WORK_WITH_US offers, including renewals, show exactly Button1/2 with localized YES_WORK_TOGETHER / NO_GO_IT_ALONE labels; Back is hidden. Button1 accepts, Button2 declines. The helper recognizes this exact layout and labels, not the numeric state or English prompt. |
| `CvGameCoreDLL_Expansion2/CvDiplomacyAI.cpp`, `FROM_UI_DIPLO_EVENT_WORK_WITH_US_RESPONSE` | Response 1 sets both players' DoF acceptance and reevaluates diplomacy; response 2 sends a disappointed blank-discussion reply without those acceptance writes. Declining renewal still determines whether friendship is renewed, so explicit task authorization is required. |
| DiscussionDialog `OnBack(bForce)` and paired XML | Normal Back without a force argument dequeues the discussion, hides the leader panel and requests leaving the leader. The helper permits only a visible enabled Back, no response buttons, and no war/denounce/leader-panel overlay. This is the noncommittal acknowledgement exit. |
| `(2) Vox Populi/LUA/LeaderHeadRoot.lua`, `OnReturn`; EUI counterpart `OnClose`, `OnReturn = OnClose`; paired XML | Normal Goodbye dequeues the root, clears the root-up flag and requests leaving. The helper excludes visible DiscussionDialog/DiploTrade children and war confirmation; it requires visible root options and enabled Back. |
| EUI `NotificationPanel.lua`, `g_LeaderPopups` | Records `/LeaderHeadRoot/DiscussionDialog` and `/LeaderHeadRoot/DiploTrade` paths. Child contexts must exist and be hidden before Goodbye. |

Exact paths/symbols and applicable variants are indexed in `recipes.json` and
`context-info DiscussionDialog` / `context-info LeaderHeadRoot`.

## Operations

| Recipe | Inputs and result |
|---|---|
| `ui.discussion.inspect` | No inputs. Returns visibility, `title`, `message`, `player`, `turn`, visible choices, and supported `actions`. `kind=friendship` offers only `decline` with authorization required; `kind=ack` offers only `back`. `none` is hidden; `unsupported` advertises no actions. |
| `ui.discussion.resolve` | Required `player`, `turn`, exact `title`, exact `message`, `action=decline` or `back`. Decline additionally needs `authorize_decline=true`, supplied only after task authorization. It calls `OnButton2()` once, then independently requires `kind=ack` with matching title/player/turn. Back calls `OnBack()` once and independently requires hidden. |
| `ui.leader.inspect` | No inputs. Returns root identity/visibility and `root_up`. Only `kind=leader-root` advertises `goodbye`; hidden is `none`, blocked/unknown is `unsupported`. |
| `ui.leader.close` | Required `player`, `turn`, exact `title`, exact `message` from the root read. Calls `OnReturn()` once; independent read must show hidden and `root_up=false`. Use only if this separate root view remains visible. |

Each call discovers current relay context IDs. Dispatch rechecks the context name,
visibility, controls/layout and identity guards in the same Lua request as the
callback. Duplicate/missing contexts fail clearly. Read-only inspection of a
hidden context may return stale text; it never authorizes acting on that text.

## Advance authorization for disposable tests

When the user has authorized disposable gameplay testing **and the assigned test
explicitly permits resolving unrelated diplomatic interruptions**, the executor
may decline recognized routine offers within that scope without requesting
separate approval for each occurrence. Still pass `authorize_decline=true` for
every decline. Authority comes from the original testing assignment; the flag
records it and does not grant permission itself. Disposable status alone is
insufficient, and ordinary gameplay or unspecified sessions have no default
authorization. Exact identity guards, independent verification and no-retry
behavior remain unchanged.

A future testing assignment can say:

> This is authorized disposable single-player gameplay testing. You may decline
> unrelated, recognized friendship offers or renewals using the established
> civ5-live helpers, passing authorize_decline=true, and close their subsequent
> acknowledgements or leader-root screens. Do not accept agreements, declare war,
> trade resources, make promises, or select other consequential responses. Stop
> for investigation on unsupported/ambiguous dialogs, failed postconditions or
> uncertain writes. If diplomacy becomes relevant to the test, return for a task
> decision before responding.

This authorizes only the specified routine declines, not arbitrary dialog
resolution. Keep `turn.end` and `wait-turn` explicit; neither handles popups.

## Normal testing workflow

```bash
LIVE="$HOME/civ5/projects/civ5-live/civ5_live.py"
python3 "$LIVE" run ui.discussion.inspect
```

If this reports `kind=friendship`, check the assignment's authorization. When it
covers the decline, proceed without another approval request; otherwise return
for a task decision. Copy the exact observed values; this is an example only:

```bash
python3 "$LIVE" run ui.discussion.resolve --param action=decline --param authorize_decline=true --param player=0 --param turn=107 --param 'title=Leader - Civilization' --param 'message=Our people have grown close over the years. It would be a shame to see this relationship decay. Shall we renew our Declaration of Friendship?'
```

The successful result includes the independent `observed` acknowledgement.
Use its updated title/message/player/turn to request Back, for example:

```bash
python3 "$LIVE" run ui.discussion.resolve --param action=back --param player=0 --param turn=107 --param 'title=Leader - Civilization' --param 'message=Fantastic.'
python3 "$LIVE" run ui.leader.inspect
# Only if kind=leader-root: copy this read's exact guards, then:
python3 "$LIVE" run ui.leader.close --param player=0 --param turn=107 --param 'title=Leader - Civilization' --param 'message=Observed root message'
python3 "$LIVE" wait-turn 107 --timeout 60
```

“Fantastic.” was the historical **acceptance** acknowledgement, not a predicted
decline reply. Always use actual returned text. Successful UI resolution does
not prove turn completion: independently wait for a turn greater than the original
acknowledged End Turn baseline. Never send that End Turn again because a dialog
appeared. If no supported context is visible, inspect the game's state normally.

## Limits and verification

All four helpers work in a predetermined batch. Each action has a `ui_verify` read that
uses the existing exact-postcondition mechanism shared with scenario operations.
Batch preflight also rejects unauthorized declines before any step runs. There
are [references to completed results](../README.md#running-a-predetermined-batch):
an explicitly planned Back can use the decline step's `observed` identity/message
fields. Keep `action` and `authorize_decline` literal. References do not select a
route or branch on `kind`; when the next UI stage is uncertain, inspect its result
and construct the next operation deliberately. No handler runs automatically
from End Turn or waits, and existing technology-popup handling is unchanged.

One postcondition read follows an acknowledged action; no write or observation
retry, inverse, forced Back or automatic follow-up occurs. An unchanged UI after
animation, lost reply, missing context or mismatched postcondition is a stop:
inspect current state before deciding further actions. Error details retain
acknowledgement/available observations. Other simultaneous popups are not an
atomic global UI snapshot; the helper only certifies its targeted context.

Exact guard strings must fit the existing 256-byte parameter and 1500-byte guarded
Lua source limits. Long/localized/escaped text may be refused before mutation;
never truncate it or relax guards. The complete English retained prompt fits
with the example title. Unsupported layouts/variants and modded callbacks require
research. Accepting friendship, forced-answer bypasses, trade, war, promises,
denouncements and arbitrary buttons are deliberately not exposed.

New recipes remain **NOT_TESTED** in Civ V. Unit tests run rendered templates on
standard Lua 5.1.4 with mocked UI objects and test relay/verification orchestration.
`validate.py` checks source anchors, UI pairing, source budgets and Lua syntax;
these checks do not establish installed override identity or real popup timing.
