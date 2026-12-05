# Task 3A — Hurry / purchase / investment interfaces (Audit I)

## Scope and evidence

- **VERIFIED_IN_SOURCE:** gameplay source is VP 5.4.8, HEAD `7307aefdf985a4f401a7996a896283557b896e2b` under `~/civ5/baseline/vox-populi/5.4.8`.
- **VERIFIED_IN_SOURCE (telemetry only):** current logging source is `~/civ5/scratch/task-2u-vp548`, HEAD `f816cee1961bc440d855ec188abad5650c183ba3`. It is not gameplay authority.
- This is a static source audit. No DLL build, database capture, or runtime test was performed.
- Reuse the maintained contract in `docs/audits/ai/hurry-purchase.md`; this note revalidates only the nonunit/building interfaces and their logging boundaries. It does not audit unit scoring, all religion policy, or all purchase side effects.

## Building nomination contract

`CvEconomicAI::DoHurry` calls `ChooseHurry()` with default arguments (`CvEconomicAI.cpp:3117`; declaration `CvCityStrategyAI.h:208`). Thus the building nominee path is `bUnitOnly=false`, `bFaithPurchase=false`, currency GOLD. The only other current caller is `CvReligionAI::DoFaithPurchasesInCities`, which calls `ChooseHurry(true,true)` (`CvReligionClasses.cpp:6967`); that path is unit-only and does not scan buildings. These are the only native `ChooseHurry` call sites in the selected source.

For GOLD, `ChooseHurry` injects operation/army units, then scans purchase-legal ordinary units and buildings; it does not nominate projects/processes. Building admission at `CvCityStrategyAI.cpp:1279-1304` requires a non-null building entry, `IsCanPurchase(..., YIELD_GOLD)`, and positive `GetWeight`. It captures native `getProductionTurnsLeft(building,0)` and the cache weight. It stable-sorts PRE candidates, then calls `ReweightByDuration` before sanity (`CvCityStrategyAI.cpp:1306-1313`).

The Hurry building call is `CheckBuildingBuildSanity(building, precheckWeight, plotStats, allExistingBuildings)` (`CvCityStrategyAI.cpp:1363-1367`). The overload defaults in `CvBuildingProductionAI.h:48-52` make all three flags false: `bNoBestWonderCityCheck=false`, `bFreeBuilding=false`, `bIgnoreSituational=false`. This is the ordinary, paid building-candidate context, with best-wonder-city and situational checks enabled. The helper returns an adjusted integer score; only a positive result is inserted into the final `m_Buildables` vector.

After sanity, Hurry applies an additional progress adjustment at `CvCityStrategyAI.cpp:1367-1377`:

```text
AmountComplete = stored building production in hundredths
if AmountComplete > 0:
    AmountNeeded = max(1, getProductionNeeded(building))
    AmountComplete = trunc_toward_zero(AmountComplete / AmountNeeded)
    if AmountComplete < 50:
        iNewWeight = trunc_toward_zero(iNewWeight * (100 + AmountComplete)
                                       / max(1, AmountComplete))
```

The `int` divisions truncate; this is not a normal “percent complete” multiplier. The adjustment is skipped for zero stored progress and for `AmountComplete >= 50`. It runs after sanity and before the positive-score admission into the final list.

`ReweightByDuration` uses `CityStrategyAIHelpers::ReweightByTurnsLeft` (`CvCityStrategyAI.cpp:1748-1758, 2260-2267`):

```text
factor = GD_FLOAT_GET(AI_PRODUCTION_WEIGHT_BASE_MOD)
       + turns * GD_FLOAT_GET(AI_PRODUCTION_WEIGHT_MOD_PER_TURN_LEFT)
newWeight = int(double(originalWeight) / pow(double(turns), factor))
```

The cast to `int` truncates toward zero. Hurry supplies native construction turns from `getProductionTurnsLeft`; the call is before building sanity, unlike normal production. The final selector runs only when final total weight is positive and uses `ChooseAbovePercentThreshold(getCityProductionChoiceCutoffThreshold(), CvSeeder::fromRaw(0xe362f42a).mix(cityID))` (`CvCityStrategyAI.cpp:1388-1399`).

**Current telemetry:** the city root is `DecisionType=ChooseHurry`; `DecisionTrigger` is `ECONOMIC_GOLD_EVALUATION` or `RELIGION_FAITH_UNIT_EVALUATION` (`scratch/task-2u-vp548/CvCityStrategyAI.cpp:1198-1203`). For a retained building candidate, `BASE_WEIGHT`, PRE/DURATION, POST and the weighted-selector callback feed the existing candidate/term summary (`:1329-1369,1371-1379,1454-1467,1897-1903`; `AIUnitDecisionTrace.cpp:238-247,428-468`). A selected nominee is represented by `AIProductionCandidate.Selected=1` plus summary winner fields; `HURRY_SELECTED` is a domain event passed to `AIUnitDecisionTrace::Event`, not a separate `AIProductionEvent` row. `DecisionAction`/`ProposedAction` is only a proposed investment/purchase category.

**Coverage limit:** building admission and score rejection are not complete candidate enumeration. Zero/nonpositive raw weights are not inserted; a candidate that gets a PRE shell but no POST/pool/selection is pruned at root finalization. There is no building-sanity `Reject`/Filter hook or building arithmetic trace. The `HURRY_NO_CHOICE` notification is also discarded by `AIUnitDecisionTrace::Event` (`AIUnitDecisionTrace.cpp:428-435`); the root can still summarize a weighted attempt that returned no winner, but an empty/no-positive-candidate return at `CvCityStrategyAI.cpp:1471-1472` has no explicit no-nominee marker. A fully empty root can be suppressed by finalization (`AIUnitDecisionTrace.cpp:341-372`). Therefore a missing Hurry summary cannot establish “no nominee.”

## Player consideration, budget gates, and action application

`DoHurry` first computes a treasury buffer by integer operations: `AI_GOLD_TREASURY_BUFFER * GoldPercent / 100 * currentEra`; negative base GPT adds `10 * iGPT` (negative) and nonnegative GPT uses `max(0,buffer-iGPT)` (`CvEconomicAI.cpp:3055-3079`). It returns if gold is below that buffer. It separately doubles each active savings request except building/unit, sums into `iPurchaseBuffer`, and returns when entry gold is `<=` that total (`:3081-3098`). It omits annexable puppets and the most threatened noncapital from city nomination, obtains at most one nominee per remaining city, adds eligible diplomatic-unit candidates, and stable-sorts the combined candidates (`:3100-3123,3126-3196`). The economic list can apply multiple entries; one city nominee is not a one-player-action cap.

The list is walked while current gold is `> iTreasuryBuffer` (`:3199-3202`). The current telemetry emits `HURRY_PLAYER_CANDIDATE_CONSIDERED`, `Result=EVALUATED`, after city lookup and before candidate-specific checks (`scratch/task-2u-vp548/CvEconomicAI.cpp:3201-3210`). This means the loop reached a valid city for a sorted nominee. It is not a budget approval or action attempt. A candidate below the treasury loop condition has no such event.

For a building nominee, `DoHurry` rechecks `IsCanPurchase(...,YIELD_GOLD)` (`CvEconomicAI.cpp:3274-3286`), then reads the current cost and `getProductionTurnsLeft(building,0)` (`:3287-3292`). One turn remaining is skipped. The budget-only excess is exactly 0 by default, `int(cost*1.0)` at 2 turns, `int(cost*0.5)` at 3, and `int(cost*0.2)` at 4; other turns retain zero. A world wonder resets excess to zero (`:3295-3315`). `CanWithdrawMoneyForPurchase(PURCHASE_TYPE_BUILDING, cost+excess)` is the final saving-priority check (`:3317`). It stable-sorts purchase requests, subtracts higher-priority requests, and checks `remainingBalance >= requestedAmount`; it does not spend the excess (`CvEconomicAI.cpp:1186-1228`).

After the budget check passes, the actual charged amount is `cost`. With `MOD_BALANCE_BUILDING_INVESTMENTS`, DoHurry calls `SetBuildingInvestment(buildingClass,true)`; otherwise it calls `CreateBuilding`, sets cooldown, invokes `GAMEEVENT_CityConstructed` when enabled, and cleans the queue (`CvEconomicAI.cpp:3335-3353`). The current telemetry wraps this exact action block in `AIUnitDecisionTrace::Action`; it reports the linked nominee ID and uses investment state or `CreateBuilding`’s boolean result for success (`scratch/task-2u-vp548/CvEconomicAI.cpp:3341-3363`).

`SetBuildingInvestment` does not create the building or edit the queue. It resolves the civilization building; sets the class investment flag; fires `GAMEEVENT_CityInvestedBuilding`; computes discount from undiscounted `getProductionNeeded(building,true)` using `BALANCE_BUILDING_INVESTMENT_BASELINE + trait modifier + player modifier`; halves the percentage for world wonders with integer division; scales required production by `(100+discount)/100`; clamps to at least stored whole production plus one; and stores `max(0,needed-after)` (`CvCity.cpp:11661-11700`). The economic path’s direct setter therefore does not prepend a building order. The separate generic `PurchaseBuilding(GOLD)` investment path does prepend a missing `ORDER_CONSTRUCT` at queue head (`CvCity.cpp:31315-31346`).

With the investment option off, DoHurry’s direct `CreateBuilding` path differs from generic `PurchaseBuilding(GOLD)`: both create and clean invalidated queue entries, but DoHurry explicitly sets purchase cooldown and calls the city constructed hook in its branch (`CvEconomicAI.cpp:3345-3353`; generic API `CvCity.cpp:31348-31383`). Generic purchase rechecks native purchase eligibility itself, and in investment mode inserts the order. Do not infer those generic API queue effects for DoHurry’s setter.

Native `IsCanPurchase` for GOLD buildings checks construction prerequisites, affordability, cooldown, and—when investment is enabled—already-invested status and one-turn completion (except the Venetian puppet case) (`CvCity.cpp:30745-30766,30780-30821`). The DoHurry recheck happens after nomination. `CanWithdrawMoneyForPurchase` is a distinct player savings gate after the city legality and one-turn checks.

## Purchase and bypass matrix

| Site / call context | Current result coverage | Minimal instrumentation contract / gap |
|---|---|---|
| Gold city building nominee | City root, retained candidate, winner and proposed action when evidence survives. Trigger `ECONOMIC_GOLD_EVALUATION`; candidate kind/object and city identify the building nominee. | Keep the city root and candidate schema. For any new building-sanity/progress terms, retain stable caller context `ctx=hurry.gold.building`, candidate BuildableKind/Object, city, stage, `bUnitOnly=0`, `bFaithPurchase=0`, and helper flags `no_best_wonder=0,free=0,ignore_situational=0`. Record native turns, duration result and progress input/output at their existing read/mutation boundaries. No separate score root. |
| No nominee / no positive final list | Not reliably explicit: empty/no-positive branch returns without `HURRY_NO_CHOICE`; empty roots may be suppressed. Weighted selection that returns no winner can leave a root/candidate evidence, but the no-choice event itself is discarded. | Emit an explicit empty `ChooseHurry` summary/marker while preserving the actual trigger (GOLD vs FAITH-unit); use a stable `NO_NOMINEE` result/mode with no invented object. Keep “no nominee” distinct from absent rows due to option/player suppression. If distinguishing no PRE candidate from all rejected/nonpositive candidates is required, add only explicit observed stage/outcome markers; do not reconstruct from candidate absence. |
| DoHurry reaches a sorted nominee | `AIProductionEvent(HURRY_PLAYER_CANDIDATE_CONSIDERED, GOLD, EVALUATED)` after city lookup, linked to city root. No durable player rank or nominee amount/cost. | Reuse this existing event. It means reached/considered, not approved. Add explicit skip outcomes only where branches stop, if the new consumer needs them. |
| Candidate fails recheck or budget | No event for building `IsCanPurchase=false`, 1-turn skip, `CanWithdraw=false`, initial treasury-buffer early stop, or candidates below the loop condition. `Considering` text log is not a database event. | One `AIProductionEvent` per considered nominee that is rejected can encode `EventType=HURRY_PLAYER_CANDIDATE_SKIPPED`, `Result=<stable reason>` (e.g. `PURCHASE_ILLEGAL`, `ONE_TURN`, `WITHDRAWAL_BUDGET`). To distinguish candidates never reached because the buffer ended the loop, also mark the stopping boundary/first unvisited nominee; do not label them considered. No repeated legality call. |
| DoHurry building investment or immediate purchase | Existing Action outcome event at the real mutation: `BUILDING_INVESTMENT/GOLD` or `BUILDING_PURCHASE/GOLD`, linked to the city nomination DecisionID; Result APPLIED/FAILED (`CvEconomicAI.cpp:3341-3363`; telemetry `AIUnitDecisionTrace.cpp:257-279`). | Reuse this Action event; do not add another outcome row. It currently omits cost, excess, turns and exact failed recheck. Add only needed pre-action terms/skip outcomes. Event outcome is not a gold-cost record; in DoHurry the cost debit precedes setter/create. |
| Generic `PurchaseBuilding` | The API’s Action wrapper starts before purchase legality and emits final outcome; GOLD investment is inferred from option, FAITH remains purchase (`scratch/task-2u-vp548/CvCity.cpp:31315-31321,31334-31347,31375-31479`; Action mapping `AIUnitDecisionTrace.cpp:264-280`). Default origin is 0. | Reuse the API’s Action event for religion, network/manual, or script paths. There is no central setter-level event; adding a second caller event would duplicate the outcome. `PurchaseBuilding` does not accept a linked DecisionID. |
| Automatic faith building | Religion paths call `PurchaseBuilding(...,YIELD_FAITH)` through `BuyFaithBuilding`, `BuyAnyAvailableNonFaithBuilding`, `BuyAnyAvailableFaithBuilding`, and automatic faith purchase handling (`CvReligionClasses.cpp:6874-6953,7467-7479,7517-7584; automatic path :815-859`). These bypass `ChooseHurry`; generic Action emits `BUILDING_PURCHASE/FAITH`, normally DecisionID 0. | Existing API event is sufficient for the application outcome; do not emit another purchase event. It does not record a failed pre-API faith amount/selection gate or caller policy. If caller attribution is required, extend the single Action event’s context at the callsite; do not create duplicate outcome events. |
| Faith units through Hurry | `ChooseHurry(true,true)` root is FAITH, unit-only; after additional sanity/role-count conditions two `PurchaseUnit` call sites pass the nominee diagnostic DecisionID (`CvReligionClasses.cpp:6967-7002`; telemetry :6982, :6994). PurchaseUnit Action emits one linked `UNIT_PURCHASE/FAITH` final result. | Keep the linked API Action event. The Hurry root proves nomination, not that the later sanity/role checks or purchase succeeded. Other religion unit purchases below are independent noDecision actions. |
| Other automatic faith unit purchases | Missionary/inquisitor/GP, emergency religion-defense, and other direct faith paths call `PurchaseUnit(FAITH)` without a Hurry ID (`CvReligionClasses.cpp:795-796,7028-7058,7391-7464`). | Existing generic API emits `UNIT_PURCHASE/FAITH`, DecisionID 0. This correctly denotes no ChooseHurry origin; it does not name the religion caller. Add caller context only if source-specific attribution is required. |
| Emergency defensive building | `CvMilitaryAI::BuyEmergencyBuilding` directly checks construction/purchase legality and savings, debits gold, then calls `CreateBuilding`; it does not call `PurchaseBuilding` and has no current Action/ProductionEvent (`CvMilitaryAI.cpp:622-657`; called by TacticalAI at `CvTacticalAI.cpp:1768`). Its function returns false even after a purchase, so its return is not a success signal. | Missing action coverage. At the actual create boundary, wrap exactly once with existing `Action::Begin(city,ORDER_CONSTRUCT,building,YIELD_GOLD,false,0)` and call `Success()` only when `CreateBuilding` returns true; destructor gives `BUILDING_PURCHASE/GOLD`, DecisionID 0. Do not also add `ProductionEvent`. The source deducts gold before CreateBuilding, so FAILED records failed creation, not proof that no charge happened. |
| Free annex courthouse investment | `CvCity::DoAnnex` directly sets investment for each resolved `IsNoOccupiedUnhappiness` building when investment option is on and annex conditions apply (`CvCity.cpp:19559-19613`). Telemetry already wraps setter in Action with `NO_YIELD`, `investment=true`, then checks `IsBuildingInvestment`; this emits `BUILDING_INVESTMENT/NONE`, DecisionID 0 (`scratch/task-2u-vp548/CvCity.cpp:19606-19610`). | Existing Action event covers outcome; do not add another. It has no source-reason field, but ObjectType identifies actual building. If distinguishing free annex courthouse from other independent setter causes matters, enrich this same event with an exact site context (e.g. `ANNEX_FREE_COURTHOUSE`), not a duplicate row or fabricated nominee/root. |
| Manual / Lua / network building purchase | `CvLuaCity::lPurchase` calls `PurchaseBuilding`; `CvLuaGame::lCityPurchaseBuilding` calls `CvGame::CityPurchase`, which sends a purchase request, and `CvDllNetMessageHandler::ResponseCityPurchase` calls the same API (`Lua/CvLuaCity.cpp:2250-2264`, `Lua/CvLuaGame.cpp:652-659`, `CvGame.cpp:2932-2949`, `CvDllNetMessageHandler.cpp:202-224`). | Central PurchaseBuilding Action catches the action once, DecisionID 0. It cannot distinguish UI/manual from script without caller context. Requests rejected before reaching the API (e.g. no city / unit placement precheck) produce no purchase Action event; they are not `FAILED` API actions. |

## Action API semantics and status interpretation

`AIUnitDecisionTrace::Action` is the existing single application observer. `Begin` chooses event type from order/investment and currency; `Success` marks the native postcondition; destructor emits one `AIProductionEvent` with APPLIED or FAILED (`AIUnitDecisionTrace.cpp:257-279`). It requires a valid city/object, enabled player and open logger. Event rows contain ObservationID, DecisionID, player/city display names, EventType, kind/object, currency and result. DecisionID 0 is a valid independent/no-root action. The action event does not carry a persisted caller/reason, cost or pre-action snapshot. Generic `SetBuildingInvestment` itself is not instrumented; the three current building-setter call paths are economic DoHurry, free annex benefit, and generic PurchaseBuilding, with wrappers at their callers. An arbitrary future direct setter caller would be invisible unless it adds an Action wrapper.

For this interface, the durable states mean:

1. **No nominee:** needs an explicit empty Hurry summary/marker; current absence of rows is ambiguous.
2. **Nominee:** `AIProductionCandidate.Selected` and `AIProductionDecision` winner identify the city-level winner; still not a purchase.
3. **Considered:** `HURRY_PLAYER_CANDIDATE_CONSIDERED/EVALUATED` means DoHurry reached that valid city after sorting.
4. **Budget/legality skipped:** currently no persisted event/reason. Add one skip result at the actual stopping gate if needed; don't infer from a missing Action event.
5. **Action failed/applied:** use the existing Action outcome only once. APPLIED means the instrumented native postcondition succeeded; FAILED means its success predicate was not met. It is not a record of spending/refund state.

The smallest useful context for nonunit Hurry terms is root trigger (GOLD vs FAITH-unit), city, BUILDING plus actual `ObjectType`, stable site/stage, and the exact `CheckBuildingBuildSanity` flags. Shared helper terms must keep this caller context on each retained observation (or inherit it explicitly from an enclosing candidate frame); numeric source lines are documentation anchors, not persisted site identity. Player-side events need city/object and linked nominee DecisionID. Rootless direct paths remain DecisionID 0 with their actual currency and item; use the existing Action event, and only extend its source context when the consumer must distinguish callers.

## Static acceptance points

- Preserve one `ChooseHurry` root per city call; do not turn religion building purchase policy into a new Hurry chooser.
- Confirm empty/no-nominee roots persist as explicit NO_NOMINEE without inventing a candidate object; retain GOLD/FAITH context.
- Validate candidate versus player-consideration versus action rows as distinct evidence; Considered must not imply approved, and absent action must not imply failure.
- Preserve exact native integer arithmetic/order for duration, progress, savings, excess-cost, and cost debit; no extra RNG, legality checks or helper calls to obtain telemetry.
- One native action gets one outcome event: keep existing `Action` observers for DoHurry, PurchaseBuilding/PurchaseUnit, and annex courthouse; add one wrapper only for the uncovered direct emergency building create path.
- Exercise direct Action coverage with GOLD investment, GOLD immediate building creation, FAITH building purchase, free NONE courthouse investment, and direct emergency building creation. Separately test no nominee, reached consideration with withdrawal denial, one-turn skip, action failure, and APPLIED outcomes. This is a proposed validation matrix; no such build/runtime validation is claimed here.

## Primary source anchors

- Gameplay nominations and progress: `CvCityStrategyAI.cpp:1150-1400`; duration `CvCityStrategyAI.cpp:1748-1758,2260-2267`; building sanity overload/defaults `CvBuildingProductionAI.h:48-52`.
- Player spending/rechecks: `CvEconomicAI.cpp:3051-3361`; savings reservation `CvEconomicAI.cpp:1186-1228`.
- Native legality and application: `CvCity.cpp:30654-31015,11661-11700,31291-31479`.
- Faith roots and bypasses: `CvReligionClasses.cpp:6121-6157,6865-7012,7134-7584`.
- Direct emergency path and caller: `CvMilitaryAI.cpp:622-657`; `CvTacticalAI.cpp:1768`.
- Free courthouse: `CvCity.cpp:19559-19613`.
- Script/manual/network paths: `Lua/CvLuaCity.cpp:2250-2264`; `Lua/CvLuaGame.cpp:652-659`; `CvGame.cpp:2932-2949`; `CvDllNetMessageHandler.cpp:202-224`.
- Existing telemetry API and current gaps: `AIUnitDecisionTrace.cpp:257-280,297-372,428-468`; `CvCityStrategyAI.cpp:1198-1203,1454-1472`; `CvEconomicAI.cpp:3201-3210,3341-3363`; `CvCity.cpp:19606-19610,31040-31045,31278-31280,31315-31321,31475-31479` in the telemetry checkout.
