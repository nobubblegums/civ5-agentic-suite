# Hurry, Purchase and Investment

## Status

- Target: Vox Populi **5.4.8**, commit `7307aefdf985a4f401a7996a896283557b896e2b`, `~/civ5/baseline/vox-populi/5.4.8/`.
- Prior-version evidence: VP 5.4.6 Production AI report (`../../reference/production-ai/VP_5.4.6_AI_City_Production_Guide.md`, external evidence) establishes separation from normal production and chop rush; detailed spending lifecycle comes mainly from Task 1U/2U and the existing investment-timing audit.
- **SOURCE_AUDITED: YES** for nomination → economic application, the named direct bypasses and bounded turn timing. Complete religion purchasing policy and every backend side effect remain outside this owner's scope.
- **RUNTIME_OBSERVED: PARTIAL** — user-supplied/accepted Task 2U histories; historical nomination rows do not establish missing purchases. No new game run here.
- **INSTRUMENTED: PARTIAL** — city nomination, economic consideration and immediate action results, not all budget-skip reasons or arbitrary scripts. Final semantics checked at Task 2U `0a7f474d09332596db2860091e16ce7a4c442f44` in `~/civ5/scratch/task-2u-vp548/`.
- Key symbols: `CvCityStrategyAI::ChooseHurry`, `CvEconomicAI::DoHurry`, `CanWithdrawMoneyForPurchase`, `CvCity::{IsCanPurchase,PurchaseUnit,PurchaseBuilding,SetBuildingInvestment}`, `CvReligionAI::DoFaithPurchasesInCities`, `CvMilitaryAI::BuyEmergencyUnit`.
- Related owners: [city production](city-production.md), [flavors](../architecture/flavors.md), [unit scoring](units/production.md), [shared queue mechanics](../mechanics/production/queue-and-creation.md), [puppet faith purchasing](../mechanics/production/puppet-faith-purchasing.md).
- **OPEN QUESTIONS:** fresh final-schema runtime acceptance, historical action attribution and engine/UI/network input timing outside ordinary human input. See section 13.

## 1. Scope and terminology

**`ChooseHurry()` evaluates and nominates; it does not purchase or invest.** The normal gold lifecycle has three owners:

```text
city ChooseHurry → one city nominee or none
  → player DoHurry collects/sorts nominees and extra candidates
  → current treasury/budget/legality checks → actual purchase or investment
```

“Selected” can mean the city winner, not the player-applied action. A building investment reduces required production; an immediate purchase creates an object; neither is normal production completion. Production order `bRush` is a builder-chop hint and does not invoke this lifecycle. This owner consolidates the former `production/purchasing.md` and `building-investment-turn-timing-vp548.md`; compatibility pages route here.

## 2. City-level `CvCityStrategyAI::ChooseHurry`

The two native caller sites are economic default GOLD and religion `ChooseHurry(true,true)` (unit-only FAITH). No projects/processes are nominated. Ordinary unit/building admission requires native `IsCanPurchase` for the requested currency, positive cache affinity and applicable supply/definition filters.

Gold can inject separate operation/army unit contexts using the same wrapper families as [normal production](city-production.md#13-special-unit-candidate-classes). Faith omits those injections; its ordinary scan excludes religious spread/heresy units, nonpositive FaithCost and special-unit classes. This does not mean all faith purchases use this scan.

The city chooser stable-sorts PRE, **duration-reweights before sanity**, evaluates unit/building sanity, sorts final candidates and threshold-weighted-selects if final total weight is positive. It returns `NOT_A_CITY_BUILDABLE` otherwise. It has no normal-production raw PRE fallback, top-half continuation or defense-process override. Hurry uses seed `0xe362f42a.mix(cityID)` and the same `CityProductionChoiceCutoffThreshold` helper.

Operation sanity requires a valid slot and same muster city with `bForOperation=true`; army and ordinary Hurry sanity use false and no common army muster gate. This differs from ordinary production's shared army/operation branch. `bForPurchase=true` is independently important: the shared unit sanity function itself tests **GOLD** legality unless free, even when the caller admitted a FAITH candidate. Preserve this currency/parameter mismatch when interpreting rejections.

Buildings receive an additional progress-based adjustment after sanity: native `AmountComplete` starts as stored production hundredths, divides by whole needed cost, then if below 50 multiplies weight by `(100+AmountComplete)/max(1,AmountComplete)`. This is literal heuristic arithmetic, not a uniform percent-completion preference or guaranteed investment decision.

The returned `CvCityBuildable` carries type/object, city-assigned value and estimate. In Task 2U it also carries a transient nomination DecisionID. There is no gold deduction, queue push, production-dirty call or creation in `ChooseHurry`.

## 3. Player-level `CvEconomicAI::DoHurry`

Economic AI constructs a treasury cushion from `AI_GOLD_TREASURY_BUFFER`, game-speed GoldPercent, era and net GPT, plus reserved savings checks. Respect executable arithmetic: the negative-GPT branch adds `10 × negative GPT` to the buffer despite its cautionary comment; do not silently reinterpret it as a positive debt penalty.

It skips annexable puppets and the most threatened non-capital city, collects one nominee from each remaining city, adds separately generated diplomatic-unit candidates where VP/diplomatic victory/met-minor/Paper conditions allow, then stable-sorts by value. It walks that list while current treasury is above its cushion. It may visit multiple candidates; there is no guaranteed one-purchase-per-player rule.

The ordered list is not another city selection and does not prove application. Candidate city lookup, requested savings, resource, sanity, purchase legality and near-completion checks can all stop spending after nomination. `CanWithdrawMoneyForPurchase` sorts purchase requests by priority and accounts for higher-priority reserved savings; current gold alone is insufficient.

For buildings, DoHurry rechecks purchase legality, cost and native turns. One-turn builds are skipped; two/three/four-turn builds add cost ×1.0/0.5/0.2 to the **budget test**, with world wonders exempt from that excess. Only actual cost is deducted. Under the investment option it calls `SetBuildingInvestment`; without it it creates the building and handles native cooldown/events/queue cleanup. Final instrumentation checks actual creation/outcome; an earlier log line saying “Considering” is not success.

For units, it checks withdrawal budget and resources. With unit investment enabled, or for a spaceship-project unit, it sets investment directly then deducts gold. Otherwise it reruns unit sanity with fixed input 100 and operation/purchase flags, calls `PurchaseUnit`, and only a returned unit supports success, skipped-counter reset and queue cleanup. A direct investment branch and the generic PurchaseUnit API do not have identical queue behavior.

## 4. Building investment

`SetBuildingInvestment(class,true)` resolves the civilization's building, sets investment state, fires the native hook, and computes reduction from **undiscounted** needed production. The source-default `BALANCE_BUILDING_INVESTMENT_BASELINE=-50` combines with trait/player adjustments; the percentage is halved for world wonders. It clamps discounted requirement to at least `stored whole production + 1`, stores a nonnegative reduction, and future `getProductionNeeded(building)` applies that reduction under the option.

It adds no production, creates no building and does not itself manage the queue. Economic AI's direct call therefore leaves current production current and does not insert a non-current building. The separate `PurchaseBuilding(GOLD)` investment API can prepend a missing building order; do not attribute that API behavior to economic DoHurry's direct setter.

The clamp leaves **one production point**, not a numbered-turn delay. A later normal production tick can complete the invested building in the same GameTurn. Example (illustrative): requirement 100, stored 60, rate 10, baseline discount gives clamped requirement 61; the later tick reaches 70 and completes. The setter alone did not complete it.

Native purchase eligibility rejects already-invested building classes and normally excludes one-turn investments (with the Venice puppet exception). The generic setter is not equivalent to the charged purchase eligibility contract. Do not infer universal setter idempotence or protection for arbitrary external callers.

## 5. Unit purchase and investment

`PurchaseUnit(unit,currency)` rechecks native legality and cost. Immediate GOLD/FAITH branches create the unit; failed creation does not establish a successful charged purchase. Successful branches perform their respective currency, cooldown, religion/purchase-yield/event handling. Faith creation is not gold investment.

Generic GOLD unit investment may clear a process/prepend a missing unit order. Economic AI's direct `SetUnitInvestment` branch does not route through that queue-management branch. Unit investment has its own cost/overflow rules, not the building one-point clamp copied blindly. Successful immediate purchase does not itself complete the currently queued production item; the caller may clean invalid queue entries afterward.

Operation-final acquisition can assign the new unit directly to an army slot, while other purchased units can enter reserves and be recruited later. A unit candidate class or purchase event alone does not prove slot assignment; [operation demand](units/operation-demand.md) owns that distinction.

## 6. GOLD and FAITH behavior

Currency admission is native `IsCanPurchase(...,yield)`, with balance, placement, training/building prerequisites, cooldown, investment and religion/faith-unlock branches as applicable. Static DB facts do not certify live legality. GOLD can mean investment or immediate purchase depending on options/type; FAITH paths create eligible objects using faith-specific rules.

`DoFaithPurchasesInCities` procedurally prioritizes faith buildings and other faith-cost buildings before its nonreligious-unit branch. That branch requires conversion/income/supply conditions, calls `ChooseHurry(true,true)`, reruns unit sanity, then favors an operation/army-needed type or applies role-count limits. Both native purchase calls retain the nomination ID in final Task 2U. Do not call this a player-wide gold-style nominee sort, and do not assume every nominee survives the later GOLD predicate inside shared sanity.

## 7. Direct paths bypassing `ChooseHurry`

Source-confirmed bypasses include:

- Religion's automatic `FAITH_PURCHASE_UNIT`, great-person, missionary, inquisitor and other direct religious purchases. Some automatically selected units can be military. These paths do not require a Hurry nomination.
- `CvMilitaryAI::BuyEmergencyUnit`: role `RecommendUnit`, sanity at fixed 100, gold withdrawal priority/attempt, then FAITH if no unit returned. Tactical city defense and operation-slot emergency acquisition call this path. A failed/unlinked FAITH military event is therefore possible without a lost ChooseHurry ID.
- `CvMilitaryAI::BuyEmergencyBuilding`: direct defensive-building purchase path, not the city weighted nomination. Its direct creation side effects should not be assumed identical to generic `PurchaseBuilding`; older purchasing detail remains version-qualified where not rechecked here.
- Native city operation/army purchase branches, free annexation courthouse investment, and Lua/network/manual purchase APIs. These can create immediate actions with no city selector root.

`BuyAnyAvailableNonFaithUnit` exists as a helper, but the inspected current tree has no native caller; its definition is not evidence of routine execution. Do not assign one unidentified historical unlinked row to a particular bypass without caller evidence.

## 8. Repeated nomination behavior

Historical user-supplied Walls nominations over turns 87–119 show repeated city preference, **not repeated investments**. Player budget/order/legality/near-completion checks can block each nomination; after successful investment native purchase eligibility normally prevents repeated charged investment. The particular old rows lack the application records needed to identify the actual blocking reason.

A selected Hurry row, a “considering” log, or repeated estimated turns cannot substitute for `BUILDING_INVESTMENT/APPLIED`. Conversely absence of an action in an older/incomplete recording does not prove no action happened.

## 9. Interaction with normal production

Player economic work precedes city turns. Thus one city can nominate/invest and later run `ChooseProduction` in the same GameTurn. Hurry itself neither calls normal production selection nor marks it dirty; empty/process/dirty/specialization/completion paths can invoke selection independently.

Investment changes required cost and adds building sanity value. A later normal candidate can consequently have a shorter estimate. Historical Walls 9→5 is source-consistent with discounting, but unrecorded rate/progress/overflow changes prevent unique attribution. The numerical examples in Task 2U validation are fixtures, not measurements of that historical city's inputs.

Historical Rome Monument Hurry followed by Shrine normal selection does not establish whether Monument completed or stayed queued. Strategy application uses `bPop=true,bAppend=false`: it attempts to clear and insert Shrine, not append it behind Monument. Acceptance still depends on native recheck. [City production](city-production.md#11-queue-application) owns those queue flags and semantic outcomes.

## 10. AI versus human turn timing

**CONFIRMED_TIMING_ASYMMETRY — VERIFIED_IN_SOURCE**, scoped to normal AI application versus a new manual investment in the human's ordinary input phase.

`CvPlayer::setTurnActive(true,bDoTurn=true)` synchronously calls `doTurn` in a live finalized game before later `PublishActivePlayerTurnStart`. `doTurn` normally enters `doTurnPostDiplomacy`; blocking human diplomacy can defer an AI's continuation through `CvGame::update`, without reversing economic-before-city order. The misleading nearby comment about `updateMoves` does not override the executable call.

Within post-diplomacy processing:

```text
EconomicAI (DoHurry) → MilitaryAI → ReligionAI/TradeAI/SpecializationAI
  → player spaceship/Protocol allocator → city doTurn / doProduction
  → Treasury DoGold → later ordinary player input
```

A fresh AI investment can precede that activation's production tick and contribute to same-GameTurn completion. A fresh manual human investment after that tick cannot consume the already-passed tick; the API does not replay production. Human popup/EUI purchase → `Game.CityPurchaseBuilding` → Lua Game binding → `CvGame::CityPurchase` / `sendPurchase` → `ResponseCityPurchase` → `PurchaseBuilding`. Direct city Lua Purchase is another entry.

**Limits:** those backend purchase functions do not impose a universal before/after-production phase lock. Scripted, asynchronous, modded, network or out-of-ordinary-input requests are not exhaustively scheduled by this source trace. It does not prove that every human-originated pre-tick purchase is impossible. A human can invest in the preceding input phase; both actors can invest between ticks. DoHurry also precedes DoGold while ordinary human input follows it. This is an opportunity-timing asymmetry, **not proof of an unconditional one-turn economic/balance advantage or author intent**.

The setter comment says “one turn” but implements one point; native one-turn purchase eligibility even comments “for parity with AI.” No human waiting timestamp/flag exists on this path. A future balance task would need to decide application timing, nomination freshness and budget/legality rechecks explicitly. This documentation task makes no gameplay/timing change.

## 11. Instrumentation semantics

See [shared six-table/ID contract](city-production.md#14-instrumentation-semantics). Hurry-specific interpretation:

| Evidence | Meaning |
|---|---|
| `DecisionType=ChooseHurry`, selected candidate, winner fields | City nominee, including FAITH unit nomination. Not an applied purchase. |
| `ProposedAction` | Scope's proposed action category; still evaluation intent rather than success. |
| `HURRY_PLAYER_CANDIDATE_CONSIDERED`, `Result=EVALUATED` | Economic treasury loop reached a valid candidate city after sorting; rechecks/budget branches can still stop action. No persisted player rank. |
| `BUILDING_INVESTMENT`, `UNIT_INVESTMENT`, `BUILDING_PURCHASE`, `UNIT_PURCHASE` | Immediate action observer's final **APPLIED/FAILED** result. Native outcome/creation/effective investment state determines success. |
| `Currency=GOLD/FAITH/NONE` | Actual purchase currency, or NONE for free courthouse/production events. UNKNOWN is an unsupported currency, not assumed gold. |
| Linked DecisionID | Nominee ID locally retained through economic sorting or the two religion Hurry purchase calls. It establishes synchronous origin, not all prior decision history. |
| `DecisionID=0` | Legitimate independent/direct action, free benefit or completion with no originating city root. Not automatically a correlation defect. |

Only final action outcomes persist: no ATTEMPTED row, generic investment-set history, before/after production costs or full budget-skip explanation. Immediate observers cover the seven native true-investment call sites in the audited Task 2U tree; generic setter calls do not automatically create future external-call history. Unreached action branches emit no result. Non-null nominee, returned pointer assumptions, or an earlier textual log cannot invent APPLIED.

ObservationID orders actual event emission and finalized summaries; an application event can appear after the nominee summary, and synchronous production pushes can precede their own summary. Completion remains unlinked across turns. Use GameId with DecisionID and the actual event type/currency/result, rather than treating two nearby IDs as causality.

## 12. Known quirks and interpretation hazards

- Gold nomination, player consideration and charged application are three distinct facts. Negative lesson: never infer investment from city nomination alone.
- Normal production does sanity → duration; Hurry does duration → sanity. [Class-specific summary capture](city-production.md#14-instrumentation-semantics) matters: Hurry building InitialWeight is preserved by BASE_WEIGHT **before duration** (the 2026-10-31 review corrected the earlier post-duration-PRE documentation claim); its SanityWeight can be the raw duration input, and rejected Hurry units can retain an earlier positive duration value in FinalWeight. These columns alone do not establish final-pool membership or erase the unit GOLD sanity check within FAITH paths.
- The direct economic setter does not prepend an order; generic purchase APIs can. Immediate creation, investment and eventual production completion have different side effects.
- Old D5 fields/events and D5.1/pruning winner/pool descriptions were superseded by schema correction. Final tables retain both winner names, use `PoolIndex=-1` for excluded/not-run draws, and call the component table `AICityFlavorComponent`.
- No current-schema runtime behavior is newly certified by this source/document consolidation. Prior accepted observations do not prove final schema correctness in a newly built DLL.

## 13. Open questions

1. Fresh matching final-schema runtime should verify nomination without application, one actual investment, independent direct FAITH action, and final APPLIED/FAILED outcomes against independent state.
2. Exact historical reasons for repeated Walls nomination and the unlinked FAITH row remain unknown; do not infer missing callers or treasury values.
3. Engine request arrival/UI availability in all simultaneous/network/scripted cases is not established. The normal timing conclusion is narrower and source-backed.
4. Complete effective options/discounts/cooldowns/faith unlocks and every direct backend event side effect require the task-selected loaded profile and targeted checks. This is not a new full religion/tactical audit.

## 14. Source anchors and evidence provenance

All baseline anchors refer to `CvGameCoreDLL_Expansion2/` at target commit `7307aef…`:

| Source | Contract |
|---|---|
| CvCityStrategyAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`, external evidence), `ChooseHurry` (1150–1401) | Full nominee generation, duration/sanity order, currency/context branches, return-only behavior. |
| CvEconomicAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvEconomicAI.cpp`, external evidence), `DoHurry` (3051 onward), `CanWithdrawMoneyForPurchase` | City collection/diplomats, sorting, buffers, exact application boundary and rechecks. |
| CvCity.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvCity.cpp`, external evidence), `SetBuildingInvestment` (11661), `SetUnitInvestment`, `IsCanPurchase`, `PurchaseUnit`, `PurchaseBuilding`, `doProduction` | Discount clamp, native application/eligibility, queue differences and production consequences. |
| CvPlayer.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvPlayer.cpp`, external evidence), `setTurnActive`, `doTurn`, `doTurnPostDiplomacy` (10326); `CvGame::update` | Activation/post-diplomacy timing and blocking-diplomacy continuation. |
| `CvLuaGame::lCityPurchaseBuilding`, `CvGame::CityPurchase`, `CvDllNetMessageHandler::ResponseCityPurchase`, `CvLuaCity::lPurchase`; popup/EUI purchase callbacks | Human application chain and limits of backend phase constraints; no universal engine-input proof. |
| CvReligionClasses.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvReligionClasses.cpp`, external evidence), `DoFaithPurchases`, `DoFaithPurchasesInCities` (Hurry call 6967); CvMilitaryAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvMilitaryAI.cpp`, external evidence), `BuyEmergencyUnit` (567 onward), `BuyEmergencyBuilding` | Linked Hurry faith calls versus independent direct paths, emergency GOLD→FAITH fallback. |

The nearby 5.4.6 report contributed the separation of production/chop rush from currency selection; current 5.4.8 `ChooseHurry`, `DoHurry` and native setters/application were checked directly. No material release delta is established here; shared conceptual behavior is supported by current source, not assumed from version proximity.

Task 1U/1U-B source contracts in [unit production](units/production.md) and old purchasing material were distilled, not promoted wholesale from older versions. D5 (`../../handoffs/task-2u-d5.md`, external evidence) supplies nomination/application, historical Ballista/Walls/Rome evidence and estimate findings; D5.1 (`../../handoffs/task-2u-d5.1.md`, external evidence) supplies direct-path correlation and timing closure. Pruning (`../../handoffs/task-2u-final-pruning.md`, external evidence), schema correction (`../../handoffs/task-2u-schema-correction.md`, external evidence) and source cleanup (`../../handoffs/task-2u-source-shape-cleanup.md`, external evidence) delimit final instrumentation. The existing detailed timing audit was merged into section 10; its former path now routes here.

Current telemetry was independently read in Task 2U `SqliteLogger.cpp`, `CvEconomicAI.cpp`, `CvCity.cpp` and `CvReligionClasses.cpp`; the tree's current commit is `0a7f474…`, rather than the older uncommitted state described by handoffs. Runtime anecdotes remain **reported observations**, numerical reconstructions remain illustrations, and source-permitted explanations do not become historical attribution without action/input evidence.
