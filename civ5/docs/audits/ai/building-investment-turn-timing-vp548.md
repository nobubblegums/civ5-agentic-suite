# VP 5.4.8 building-investment turn timing

Canonical behavior owner: [Hurry / purchase / investment](hurry-purchase.md#10-ai-versus-human-turn-timing). This focused source-proof record retains its original Task 2U provenance and caveats; maintain the current subsystem model in that owner.

**CONFIRMED_TIMING_ASYMMETRY** for the normal AI application phase versus a new
manual investment during the human's ordinary input phase. VERIFIED_IN_SOURCE.
This is not proof of an unconditional economic advantage or an API prohibition
on an earlier human/script purchase. No gameplay correction was implemented.

Authority: VP base `7307aefdf985a4f401a7996a896283557b896e2b`, task-selected
`~/civ5/scratch/task-2u-vp548` post-D5 tree and D5.1 diagnostic-only reduction.
Paths below are relative to this repository. D5 runtime behavior was reported
by the user; this audit itself did not run a game or verify engine input scheduling.

## Actual player-turn order

`CvGame::doTurn` activates players according to sequential/simultaneous/team mode.
`CvPlayer::setTurnActive(true, bDoTurn=true)` sets the active flag and, in a
finalized live game, synchronously calls `CvPlayer::doTurn`. Its later
`PublishActivePlayerTurnStart` call is after `doTurn` returns. The earlier generic
`PublishPlayerTurnStatus(TURN_START)` notification is not proof that city
production has already happened or a separate input phase.

`CvPlayer::doTurn` performs pre-turn work and diplomacy. Normally it calls
`doTurnPostDiplomacy` directly. A non-human AI can instead wait for blocking human
diplomacy; `CvGame::update` resumes `doTurnPostDiplomacy` when that screen clears.
This wait changes when the phase executes, not the economic-before-city order.
The comment at the setTurnActive doTurn call saying actual processing happens in
updateMoves is insufficient by itself: the executable call still runs doTurn and
its post-diplomacy city work. `updateMoves` subsequently handles AI/unit actions
and activation scheduling; it does not move this city-production call after human
ordinary input.

Within `CvPlayer::doTurnPostDiplomacy`:

```
GetEconomicAI()->DoTurn()
GetMilitaryAI()->DoTurn()
GetReligionAI()->DoTurn()       [major civilizations]
GetTradeAI()->DoTurn()
GetCitySpecializationAI()->DoTurn()
...
AI_doSpaceshipAndUtopiaProduction()
for each still-existing city: city->doTurn()
GetTreasury()->DoGold()
...
research, automatic faith/religion work, events, PlayerDoTurn hook, units
```

`CvEconomicAI::DoTurn` calls `DoHurry` only when
`!isHuman(ISHUMAN_AI_CITY_PRODUCTION)`. This includes deliberate AI production
control of a human where configured; the ordinary manually controlled human is
excluded. The city nominations are gathered, player-wide sorted, and visited
subject to treasury and additional legality/budget/turn checks. The successful
building path deducts GOLD, then calls `SetBuildingInvestment` under
`MOD_BALANCE_BUILDING_INVESTMENTS`.

`CvCity::doTurn`, unless the city was razed away, performs resistance/yield/growth
work and calls `doProduction(!doCheckProduction())`. This call is not conditional
on being AI. `CvCity::doProduction` reconsiders AI production where appropriate,
then adds `getYieldRateTimes100(YIELD_PRODUCTION) +
getTotalOverflowProductionTimes100()` to current production. If the native
threshold is met it calls `popOrder(0, !isProductionProcess(), true)`; successful
`produce(BuildingTypes)` creates the building. No engine input opportunity is
introduced between these native calls by the investment implementation.

## Human investment path and control timing

The regular production popup's building PurchaseFunc calls
`Game.CityPurchaseBuilding`; EUI's `CityView.lua::SelectionPurchase` uses the same
entry point after ownership and purchase checks. The native path is:

```
CvLuaGame::lCityPurchaseBuilding
 -> CvGame::CityPurchase
 -> gDLL->sendPurchase
 -> CvDllNetMessageHandler::ResponseCityPurchase
 -> CvCity::PurchaseBuilding(..., YIELD_GOLD)
 -> SetBuildingInvestment(..., true)  [investment option]
 -> gold expenditure
```

`CvLuaCity::lPurchase` is another direct Lua entry to PurchaseUnit/Building/Project.
`PurchaseBuilding` can prepend an invested building if it is not already queued;
this differs from economic AI's direct SetBuildingInvestment, which does not
manage the queue.

For a normal new manual decision during the human's own turn, activation's
automatic city tick has already run before ordinary post-activation input.
A click then discounts the building for a future tick; the API does not replay
the city tick. In the corresponding AI activation, DoHurry has the earlier,
pre-city-tick opportunity. A fresh AI investment can therefore contribute to
completion in the same GameTurn; a fresh manual human purchase made after that
activation's automatic tick cannot consume that already-passed tick.

Limits to the word “only”: neither CvGame::CityPurchase nor ResponseCityPurchase
nor PurchaseBuilding imposes a general before/after-production phase check.
ResponseCityPurchase validates player range/final initialization, city and yield,
then native purchase legality; it does not require a logged Hurry nomination.
Lua can directly call the API, and engine/network request arrival and UI access
outside ordinary input are not fully specified by these source functions.
EUI purchase callbacks do not establish a universal out-of-turn prohibition.
Thus the source does NOT prove “no human-originated request could ever arrive
before a tick” in every multiplayer, scripted, modded or asynchronous scenario.
The confirmed result is the normal scheduled opportunity asymmetry.

A human can also invest in the preceding input phase to benefit from the next
tick. Both actors can invest between two production ticks. The distinction is
where a *new decision during the numbered activation* falls relative to that
activation's tick, not an extra production tick created for the AI. Treasury
income ordering also differs: DoHurry precedes that turn's DoGold, whereas normal
human input follows it. These facts prevent treating same-numbered-turn evidence
alone as proof of an unconditional one-turn balance advantage.

## Why investment plus completion in the same GameTurn is legal

`CvCity::SetBuildingInvestment` uses the native undiscounted requirement, applies
`BALANCE_BUILDING_INVESTMENT_BASELINE` plus trait/player adjustments (halved
percentage for world wonders), and clamps the new requirement to at least
`completedProduction + 1`. It stores the resulting nonnegative cost reduction.
It does not add production, create the building, or wait for a turn boundary.
`getProductionNeeded(BuildingTypes)` subsequently subtracts that reduction.

The arithmetic guarantees a remaining production point at setter time; it does
not reserve a subsequent numbered turn. With requirement 100, stored production
60 and rate 10, a baseline 50% investment clamps the requirement to 61. An AI
investment before the tick can then finish at stored production 70 during that
same GameTurn. This numerical example is illustrative, not runtime data.

The source comment says “Leave the building at least one turn (production) from
completion after investment,” but the implemented clamp is one production point.
`IsCanPurchase` also rejects investing when the pre-investment estimate is one
turn, with the explicit comment “for parity with AI” (Venice puppet exception).
These comments show a no-outright-construction/parity concern; they do not document
an intentional AI-only pre-tick discount advantage or a numbered-turn guarantee.
No human-specific waiting flag or investment turn timestamp exists on this path.

## Disposition and possible future fix boundary

The timing difference is confirmed. Whether it is an intended balance choice is
not established: the observed interaction follows general AI phase ordering and
the point-based investment clamp, rather than an explicitly documented exception
for AI investments. It is a plausible accidental interaction, not a confirmed
statement about author intent.

If equal post-tick opportunities are desired, the narrow likely boundary is the
AI GOLD *building-investment application phase*: arrange that application after
normal city production, while leaving unit purchases, cost rules, RNG and normal
production accumulation unchanged. A separate gameplay task must decide how
nomination freshness, budget competition, legality rechecks and AI-controlled
human cities should work at that boundary. Moving all of EconomicAI::DoTurn or
changing the generic investment clamp would affect more systems. D5.1 performs
neither change and adds no deferred-action/lifecycle mechanism.
