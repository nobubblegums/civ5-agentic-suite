# Retained technology-popup runtime evidence

Reconciled during knowledge review on 2026-11-16. Evidence kind: **retained runtime report**, not a new game run or validation of the new catalog helpers. The original one-off operation is reported RUNTIME_TESTED; both new helper recipes retain NOT_TESTED status.

Runtime identity reported for the 2026-11-15 EnvoyRework run: Civilization V `1.0.3.279 (403694)`; CP/VP release teasers **5.4.8**; EUI compatibility and Envoy Rework active; DLL GUID `BF9BF7F0-E078-4D4E-8A3E-84712F85AA2B`. Exact installed Lua bytes, DLL hash and source-to-installed correspondence were not established. No other UI variant is certified. State 162 below is historical evidence only; operators must discover current IDs.

The popup handler's processed-event and timer-semaphore effects are SOURCE_VERIFIED in the pinned VP override, rather than separately instrumented runtime assertions. The retained observations establish visibility and unchanged turn, within the report's scope. Raw relay transcripts were not supplied with this report.

Provenance at reconciliation:

- Popup report: `~/civ5/docs/handoffs/2026-11-15-envoy-rework-evidence/popup-resolution.md`, SHA-256 `6ae141fdee75ddaa9d2b57ddd47d2cb7de7462e4b655639af3556fe8a08117ff`.
- Runtime-identity report: `~/civ5/docs/handoffs/2026-11-15-envoy-rework-live-testing.md`, SHA-256 `026ca98b434315df9332179fcf308ab0392f02aa63f1c3b56afc2bdc0bc0265d`.

The popup report is preserved below so the contract does not depend on temporary handoffs remaining present.

---

# TechAwardPopup resolution

## Result

**RUNTIME_TESTED.** The current New Technology Unlocked popup queue was cleared through the authenticated FireTuner relay. State `162` was `TechAwardPopup` in the discovered live state list; the final independent query returned `hidden=true`. No turn advanced and no gameplay setup was changed.

## Source-backed operation

Selected VP source: `~/civ5/baseline/vox-populi/5.4.8/(1) Community Patch/Core Files/Overrides/TechAwardPopup.lua`.

`Controls.ContinueButton` registers the local `Close()` callback. That function's entire operation is `UIManager:DequeuePopup(ContextPtr)`. The local function is not globally exposed (`type(Close) == "nil"` in the live context), so the same source-defined semantic operation was dispatched directly in the exact active context, guarded by `not ContextPtr:IsHidden()`.

The same file's `ContextPtr:SetShowHideHandler` increments the turn-timer semaphore and emits `SerialEventGameMessagePopupShown(g_popupInfo)` on show; on hide it decrements the semaphore and immediately emits `SerialEventGameMessagePopupProcessed(ButtonPopupTypes.BUTTONPOPUP_TECH_AWARD, 0)`. The dequeue therefore uses the normal queue hide path, preserving those handler effects.

## Exact one-off invocation

Run only after `states` identifies the current `TechAwardPopup` ID and a read-only query confirms it is visible. IDs are session-specific; `162` was the live ID in this run.

```bash
~/civ5/projects/vp-test-relay/vp-live-test lua '{"state_id":162,"script":"assert(ContextPtr ~= nil and not ContextPtr:IsHidden(), \"TechAwardPopup not visible\"); UIManager:DequeuePopup(ContextPtr); return ContextPtr:IsHidden()"}'
```

This action can reveal another already queued technology notice. After each dequeue, query `ContextPtr:IsHidden()` and, if it is visible, `Controls.TechName:GetText()` before deciding whether to dequeue the next notice. In this run, the first dequeue exposed `Currency`; later notices exposed `Education`, `Theology`, and `Civil Service`. The title of the initially visible notice was not captured. Each subsequent dequeue returned `hidden_after=true`; after the final dequeue the independent query also returned `hidden=true`.

## Independent state checks

- Before dismissal: player 0, turn 115, active turn; `ENDTURN_BLOCKING_PRODUCTION`, `can_end=false`, `ui_can_end=false`.
- After dismissal: player 0, turn 115, active turn; same production blocker and readiness values.
- Final popup query in state 162: `{hidden=true, name="Civil Service"}`.
- Relay: authenticated existing helper, backend `firetuner`, connected and session-ready. No direct FireTuner socket, keyboard/mouse injection, turn advancement, or gameplay mutation was used.
