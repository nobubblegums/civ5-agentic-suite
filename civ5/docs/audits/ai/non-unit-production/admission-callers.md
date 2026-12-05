# Audit B — building admission and sanity caller contexts

## Status and scope

- **VERIFIED_IN_SOURCE:** gameplay baseline `~/civ5/baseline/vox-populi/5.4.8`, clean HEAD `7307aefdf985a4f401a7996a896283557b896e2b`.
- **VERIFIED_IN_SOURCE (instrumentation only):** `~/civ5/scratch/task-2u-vp548`, HEAD `f816cee1961bc440d855ec188abad5650c183ba3`. This checkout does not establish gameplay behavior.
- **SOURCE_AUDITED:** ordinary building candidate admission in `CvCityStrategyAI::ChooseProduction`, the native `CvCity::canConstruct` → `CvPlayer::canConstruct` path, unique/class/max gates, and every direct 5.4.8 `CheckBuildingBuildSanity` caller found by source-wide search (15 caller sites). Scorer internals are out of scope.
- **RUNTIME_TESTED:** no. **VERIFIED_IN_DB:** no effective DB snapshot or loaded Lua listeners were inspected.
- Reused current owner: `docs/audits/ai/city-production.md` §§4, 5, 8–12, 14; native queue owner: `docs/audits/mechanics/production/queue-and-creation.md`; older `buildings/valuation.md` and `wonders/selection.md` claims are not elevated from their legacy 5.2.6 baseline except where the 5.4.8 sources below directly verify them.

## Normal building candidate lifecycle

### What the source enumerates

`CvCity::init` supplies `GC.GetGameBuildings()` to `CvCityBuildings::Init` (`CvCity.cpp:1719`; `CvBuildingClasses.cpp:5343-5353`). `CvCityBuildings::GetPossibleBuildings()` returns that stored XML-entry container (`CvBuildingClasses.cpp:5522-5525`); it is not a city-specific legal-candidate list and does not perform civilization substitution. Normal AI enumeration explicitly loops `iBldgLoop = 0 .. GC.GetGameBuildings()->GetNumBuildings()-1` and fetches the concrete entry with `GC.getBuildingInfo(eLoopBuilding)` (`CvCityStrategyAI.cpp:781-790). Thus the loop visits all loaded building definitions, including other-civilization alternatives, then filters them.

The exact normal path, in source order (`CvCityStrategyAI.cpp:781-839`), is:

1. Snapshot `vTotalBuildingCount = kPlayer.GetTotalBuildingCount()` once before the loop (line 781). The default is `bIncludePuppets=false`; `CvPlayer::GetTotalBuildingCount` counts each concrete building in each included city and omits cities for which `IsTestCityStrategy_IsPuppetAndAnnexable` is true (`CvPlayer.cpp:47914-47928`).
2. Skip null entries (`pkBuildingInfo == NULL`, lines 786-791).
3. Under `MOD_CORE_PUPPET_BUILDING_LIMITATIONS` and `IsTestCityStrategy_IsPuppetAndAnnexable(city)`, skip a building with `GetEra() > currentEra - 1`; also skip maintenance-positive, non-defense buildings while the player uses `ECONOMICAISTRATEGY_LOSING_MONEY` (lines 793-807). The exception is `GetDefenseModifier() > 0`.
4. For `isHumanAutomated()` cities, apply the same deficit/maintenance exception and skip classes satisfying `isWorldWonderClass || isTeamWonderClass || isNationalWonderClass || isLimitedWonderClass` (lines 809-823). This is automated-human admission, not manual-human production behavior.
5. Skip the exact `eIgnoreBldg` argument and require `m_pCity->canConstruct(eLoopBuilding, vTotalBuildingCount, (isProductionBuilding() && eLoopBuilding == getProductionBuilding()))` (lines 825-827). The third argument is native `bContinue`; no other `canConstruct` option is changed at this call.
6. Set `CITY_BUILDABLE_BUILDING`, concrete `BuildingTypes` index and native turns estimate, then call `GetWeight(eLoopBuilding)`. Only `iTempWeight > 0` is appended to `m_BuildablesPrecheck` (lines 828-838). The candidate's initial value is this cached weight; no scorer detail is claimed here.

After sorting PRE, the normal building arm calls `CheckBuildingBuildSanity(eBuildingType, m_BuildablesPrecheck.GetWeight(iI), plotStats, allExistingBuildings)` exactly once per admitted building. It pushes to `m_Buildables` only on `iNewWeight > 0`; otherwise it calls `LogInvalidItem` (`CvCityStrategyAI.cpp:924-953`). The survivor then receives shared duration reweighting, competes with all buildable types, can be continued by the current-production scan or selected by the chooser, and is submitted to `pushOrder` (`CvCityStrategyAI.cpp:1016-1140`).

The distinction is material: **enumerated definition → PRE admitted → sanity result → post-duration survivor/fallback member → selected → push accepted/rejected → later completion** are separate facts. The selector restores the entire sorted PRE vector if no sanity item survives (`CvCityStrategyAI.cpp:1022-1030), so a sanity-rejected building may still be selected through raw fallback. Existing `city-production.md` §8 owns this behavior and its final-pool semantics.

### Civilization, class and maximum-instance rules

The normal loop does not pre-filter by `defaultBuildingIndex` or manually replace building IDs. The decisive normal civilization mapping is `CvPlayer::canConstruct`:

- It derives `eBuildingClass = pkBuildingInfo->GetBuildingClassType()` and rejects unless `getCivilizationInfo().getCivilizationBuildings(eBuildingClass) == eBuilding` (`CvPlayer.cpp:14368-14375`). Only the concrete definition mapped to that class for this civilization can pass; a missing mapping (`NO_BUILDING`) admits none. City-level `GetCivType()` must also be `NO_CIVILIZATION` or equal the city's civilization (`CvCity.cpp:8877-8880`).
- A building with `GetReplacementBuildingClass() != NO_BUILDINGCLASS` maps that replacement class through the same civilization map. If `CvPlayer::canConstruct(eUpgradeBuilding)` succeeds, the older candidate is rejected (`CvPlayer.cpp:14419-14430`). This is a recursive player-level query using default flags and its own simple-overload count vector. It does not call the city wrapper; it can reach `PlayerCanConstruct` again. Separately, `CvCity::canConstruct` rejects when this city already contains any building with the candidate's class (`CvCity.cpp:9028-9037`), so class replacement alternatives are not duplicate city instances.
- `SetBestWonderCities` has an additional, separate unique-wonder prefilter: `bCivUnique = defaultBuildingIndex != eBuilding`, then skip if unique and `!isCivilizationBuildingOverridden(eClass)` (`CvPlayer.cpp:47946-47961`). This is not the normal enumeration rule.

The wonder predicates are literal max-field predicates in `CvInternalGameCoreUtils.cpp:13-30`: world iff `getMaxGlobalInstances() != -1`; team iff `getMaxTeamInstances() != -1`; national iff `getMaxPlayerInstances() != -1`; limited iff any of those predicates. A zero maximum still classifies as limited. `isNoLimit()` is a separate class flag used by the city-wide per-city cap selection (`CvCity.cpp:9054-9084`).

The native maximum checks have distinct scopes:

- **Global:** `CvGame::isBuildingClassMaxedOut` tests `getBuildingClassCreatedCount(class) + iExtra >= getMaxGlobalInstances()` only for a world-class predicate (`CvGame.cpp:8213-8232`).
- **Team:** `CvTeam::isBuildingClassMaxedOut` tests `getBuildingClassCount(class) + iExtra >= getMaxTeamInstances()` only for a team-class predicate (`CvTeam.cpp:5678-5698`).
- **Player/national:** `CvPlayer::isBuildingMaxedOut` compares the player's class count plus `iExtra` against `getMaxPlayerInstances(building)` (`CvPlayer.cpp:40362-40416`). That limit is the class max-player value plus `ExtraPlayerInstances` and any accomplishment-derived additions (`CvPlayer.cpp:40376-40390`).
- `CvPlayer::canConstruct` first checks all three maxed predicates with their default `iExtra=0` (`CvPlayer.cpp:14458-14465`). Its non-test-visible pass later rechecks with current class-making counts, subtracting one from `iExtra` only when `bContinue` (`CvPlayer.cpp:14551-14569`). These checks are not interchangeable with the per-city caps.
- For classes not marked `isNoLimit()`, `CvCity::canConstruct` chooses one city cap branch in order world/team/national/ordinary, using `MAX_WORLD_WONDERS_PER_CITY`, `MAX_TEAM_WONDERS_PER_CITY`, `MAX_NATIONAL_WONDERS_PER_CITY` (or the OCC-specific define), or `MAX_BUILDINGS_PER_CITY` (`CvCity.cpp:9043-9084`). World/team/ordinary city caps treat `GAMEOPTION_ONE_CITY_CHALLENGE && isHuman(ISHUMAN_MECHANICS)` as uncapped in the respective helper; national uses the separate `MAX_NATIONAL_WONDERS_PER_CITY_FOR_OCC` (`CvCity.cpp:8500-8584`). Independently, each concrete building is capped in this city by `GetNumBuilding(eBuilding) >= CITY_MAX_NUM_BUILDINGS` (`CvCity.cpp:8893-8896`). Effective define values were not checked.

### Native `canConstruct` path and gates

The overload signatures/defaults in `CvCity.h:265` and `CvPlayer.h:376-377` are:

```cpp
CvCity::canConstruct(BuildingTypes eBuilding,
  const std::vector<int>& vPreExistingBuildings,
  bool bContinue=false, bool bTestVisible=false, bool bIgnoreCost=false,
  bool bWillPurchase=false, CvString* toolTipSink=NULL) const;
CvCity::canConstruct(BuildingTypes eBuilding,
  bool bContinue=false, bool bTestVisible=false, bool bIgnoreCost=false,
  bool bWillPurchase=false, CvString* toolTipSink=NULL) const;
CvPlayer::canConstruct(BuildingTypes eBuilding,
  const std::vector<int>& vPreExistingBuildings,
  bool bContinue=false, bool bTestVisible=false, bool bIgnoreCost=false,
  CvString* toolTipSink=NULL) const;
```

The city simple overload at `CvCity.cpp:8835-8837` supplies `GET_PLAYER(owner).GetTotalBuildingCount()` and forwards its flags. The normal loop uses the vector overload with `bContinue` as above and defaults for `bTestVisible`, `bIgnoreCost`, `bWillPurchase`, and tooltip; so it is a real, non-visible, production-cost-enforcing query with `bWillPurchase=false`.

**City wrapper, ordered around the player call** (`CvCity.cpp:8841-9200`): reject `NO_BUILDING` and barbarian cities; reject world/national wonders for minors, and for puppets unless the no-annexing continuation/purchase exception applies or `IsPuppetPurchaseOverride()` is set (`8843-8861`); call player `canConstruct` (`8863-8866`); then enforce purchase-only (`bWillPurchase`), industrial-route-to-capital, building civilization, active player/city event choice, per-concrete-building city count, and `isValidBuildingLocation` / `IsBuildingFeatureValid` (`8868-8905`). Religion-enabled reformation buildings require an owned religion whose belief enables that building class (`8907-8924`). It then tests local AND/OR resources, monopoly AND/OR and required percentage of global monopolies (`8926-8943`), corporation tech/founded-HQ/owned-corporation/franchise-count rules (`8945-9003`), holy-city requirement, occupied-city / puppet-only flags, building prerequisites and same-class absence (`9005-9037`). For non-test-visible queries it can reject already-queued construction when investments are disabled; applies class-specific city wonder/ordinary caps; checks locked and mutually-exclusive buildings; building-production spy block; competing HQ construction; and local population (`9043-9176`). `LuaSupport::CallTestAll(..., "CityCanConstruct", ...)` is the final city veto when listeners exist and return false (`9178-9199`).

**Player helper, ordered gates** (`CvPlayer.cpp:14334-14780`): null entry and `GAMEOPTION_NO_ESPIONAGE` (except buildings with one of four listed distress/needs effects); exact civilization class mapping; production cost `-1` unless `bIgnoreCost`; policy-branch unlock, exact required policy, global required resource (`getNumResourceTotal(resource,true)>0`), primary tech and all `NUM_BUILDING_AND_TECH_PREREQS` extra techs, team obsolescence; replacement-building recursion; valid victory / nonminor / victory-not-counting-down; maximum start era; global/team/player instance caps; and presence of an ideology tree when tier-3 tenets are required (`14353-14473`). When `!bTestVisible`, it additionally requires enough tier-3 tenets; enforces obsolete-building prerequisites, building resource quantities (continuation sets each quantity requirement to zero), global/team/player making-aware caps, minimum cities, highest-unit-level, policy-count requirements adjusted for city-state allies and owned-religion belief reductions, scaled national population, national/global follower population for the owned religion, and building-class prerequisite counts resolved through each class's civilization mapping (`14478-14758`). Finally `PlayerCanConstruct` is an event veto if registered listeners return false (`14760-14780`).

The city prerequisite helper `hasBuildingPrerequisites` checks all `BuildingClassNeededInCity`, `NeededAnywhere`, and `NeededNowhere` flags across class entries, then `NeedBuildingThisCity` (`CvCity.cpp:8589-8639`). The other admission helpers are material native gates: `isValidBuildingLocation` handles coast/area, river/fresh/no-water/no-river/no-coast, capital, mountain/hills/flat, prohibited/nearby terrain and additional location fields (`CvCity.cpp:32684-32865`); `IsBuildingLocalResourceValid` applies all local ANDs and at least one local OR when OR rows exist (`CvCity.cpp:9860-9909`); `IsBuildingResourceMonopolyValid` applies monopoly AND/OR conditions and luxury-ban behavior, using corporation resource rows for HQs (`CvCity.cpp:9914-9985`); `IsBuildingFeatureValid` applies local feature AND/OR conditions (`CvCity.cpp:10193-10249`). Their effective row inputs and Lua listener implementations are outside this source-only pass.

### Candidate status and changing state

A PRE building means it passed the normal caller's *single evaluated* `canConstruct` result and had `GetWeight()>0`; it does not mean sanity survived or a queue order was accepted. A sanity rejection is the actual nonpositive return from the one normal sanity call. A survivor is added to `m_Buildables`; it then may be duration-adjusted, displaced by fallback/selection mechanics, or selected. `LogCityProduction` records selection before `pushOrder` (`CvCityStrategyAI.cpp:1092-1123`).

Normal application is `pushOrder(ORDER_CONSTRUCT, eBuildingType, -1, false, true, false, bRush)` (`CvCityStrategyAI.cpp:1119-1123`). Exact signature is `CvCity::pushOrder(OrderTypes,int,int,bool bSave,bool bPop,bool bAppend,bool bRush=false)` (`CvCity.h:1583`). Because `bPop=true`, `pushOrder` clears the current queue *before* revalidation. Its `ORDER_CONSTRUCT` branch calls the simple `canConstruct(eBuilding)` overload with defaults (`bContinue=false`, non-visible, cost enforced, `bWillPurchase=false`); it separately accepts a no-annexing puppet even when `canConstruct` is false (the source comment calls this a legal investment, but this branch only accepts/enqueues the order; it does not call SetBuildingInvestment) (`CvCity.cpp:29317-29359`). A legal enqueue increments player building-class-making, then order insertion/start proceeds. A failed validation returns from this `void` method after queue clearing, without accepting the new order. This is why selected ≠ accepted and why the recheck is materially different from PRE: it rebuilds the total-building vector after clearing, uses `bContinue=false`, and `PlayerCanConstruct`/`CityCanConstruct` can run again. Lua listener outputs, changed game state, and effective mod data were not observed; do not claim which changed in any runtime case.

Completion is later: `popOrder`/`produce(BuildingTypes,...)` and creation/effect paths are covered by the queue owner and city-production §12. Completion is not a direct continuation of the synchronous selector log and final Task 2U intentionally records it as an unlinked semantic event.

## Complete direct caller matrix: `CheckBuildingBuildSanity`

Header declarations/defaults (`CvBuildingProductionAI.h:48-52`):

```cpp
// Fast: caller supplies snapshots.
CheckBuildingBuildSanity(BuildingTypes eBuilding, int iValue,
  const SPlotStats& plotStats, const std::vector<int>& allExistingBuildings,
  bool bNoBestWonderCityCheck=false, bool bFreeBuilding=false,
  bool bIgnoreSituational=false);
// Slow: constructs plot stats and GetTotalBuildingCount(), then calls fast.
CheckBuildingBuildSanity(BuildingTypes eBuilding, int iValue,
  bool bNoBestWonderCityCheck=false, bool bFreeBuilding=false,
  bool bIgnoreSituational=false);
```

The slow overload at `CvBuildingProductionAI.cpp:145-150` creates `m_pCity->getPlotStats()` and `GET_PLAYER(owner).GetTotalBuildingCount()` then forwards all flags to the fast overload. All source-wide direct call sites in the selected baseline are below; flags are in declared order `(bNoBestWonderCityCheck, bFreeBuilding, bIgnoreSituational)`. “Normal production scope” means the mixed `ChooseProduction` root, not merely any helper that contributes to its score.

| Direct caller (5.4.8 source anchor) | Exact call shape / resolved flags | Context and production-scope membership |
|---|---|---|
| `CvCityStrategyAI::ChooseProduction` (`CvCityStrategyAI.cpp:945`) | `(eBuildingType, PRE weight, plotStats, allExistingBuildings)` → fast; `(false,false,false)` | Normal mixed candidate sanity; **YES**, ordinary building/wonder candidate. |
| `CvCityStrategyAI::ChooseHurry` (`CvCityStrategyAI.cpp:1366`) | Same fast call/defaults; `(false,false,false)` | Building purchase/investment nomination; its separate building enumeration is under `!bUnitOnly`, uses `IsCanPurchase(vTotalBuildingCount, true, true, NO_UNIT, eLoopBuilding, NO_PROJECT, ePurchaseYield)` (`CvCityStrategyAI.cpp:1267-1304`), then duration-reweights PRE before sanity and may progress-adjust afterward. **NO** normal queue production; separate Hurry root. |
| `CvWonderProductionAI::ChooseWonder` (`CvWonderProductionAI.cpp:172`) | `(eBuilding, iWeight, plotStats, allExistingBuildings, false, false, true)` | Desired-wonder scoring after best-city filter, started-building multiplier and its own duration transform. **NO**; outputs player specialization signal, not queue item. |
| `CvPlayer::SetBestWonderCities` (`CvPlayer.cpp:47973`) | Slow `(eBuilding, 1000, true, false, true)` | City/wonder assignment estimate after separate `canConstruct`; **NO**; writes best-city flags. |
| `CityStrategyAIHelpers::GetBuildingBasicValue` (`CvCityStrategyAI.cpp:5150,5361`) | `(eFreeBuildingThisCity, 30, plotStats, allExistingBuildings, true, true)` → fast; `bIgnoreSituational` defaults false | Recursive free-building contribution inside the building Basic helper; **nested in** a normal candidate's scorer when reached, never a separate candidate/queue item. |
| `CvProcessProductionAI` reward path (`CvProcessProductionAI.cpp:361`) | `(reward building, iValue, plotStats, allExistingBuildings)` → fast; `(false,false,false)` | Free-building proxy for a League-project reward in process scoring; **YES, nested only** when the normal chooser sanity-scores a process. It is not a building candidate. |
| `CvAdvisorRecommender::UpdateCityRecommendations` (`CvAdvisorRecommender.cpp:76`) | `(eBuilding, iFlavorWeight, plotStats, allExistingBuildings)` → fast; `(false,false,false)` | Advisor's independently assembled building recommendation list; **NO** normal queue choice. Its prior `canConstruct(eBuilding)` is separately at line 66. |
| `CvPolicyAI` new-city free building (`CvPolicyAI.cpp:2426`) | Slow `(eBuilding, 10, true, true, true)` | Policy valuation helper; **NO**. |
| `CvPolicyAI` free building on conquest (`CvPolicyAI.cpp:2923`) | Slow `(PolicyInfo->GetFreeBuildingOnConquest(), 10, true, true, true)` | Policy valuation helper; **NO**. |
| `CvPolicyAI` policy-specific building (`CvPolicyAI.cpp:3585`) | Slow `(eBuilding, 10, true, true, true)` | Policy valuation helper for mapped civ building whose `PolicyType` matches; **NO**. |
| `CvPolicyAI` free chosen building (`CvPolicyAI.cpp:3656`) | Slow `(eBuilding, 10 * GetFreeChosenBuilding(eBuildingClass), true, true, true)` | Policy valuation helper; **NO**. |
| `CvPolicyAI` all-city free building (`CvPolicyAI.cpp:3686`) | Slow `(eBuilding, 15, true, true, true)` | Policy valuation helper; **NO**. |
| `CvPolicyAI::WeighBranch` (`CvPolicyAI.cpp:5051`) | `(eBuilding, 50, plotStats, allExistingBuildings, true, true)` → fast; `bIgnoreSituational` defaults false | Policy-branch valuation; **NO**. |
| `CvReligionAI::ScoreBeliefForPlayer` building value (`CvReligionClasses.cpp:10241`) | `(eBuilding, iSanity, plotStats, allExistingBuildings, pHolyCity == NULL, true, true)` → fast. `iSanity` is `6` follower / `1` otherwise, changed to `25` / `2` when no faith-building class is available. | Belief valuation over civ-mapped buildings in holy city or capital; **NO**. `bNoBestWonderCityCheck` depends on missing holy city. |
| `CvReligionAI::FaithBuildingAvailable(..., bEvaluateBestPurchase=true)` (`CvReligionClasses.cpp:11427`) | Slow `(eBuilding, 10, false, true, true)` | Evaluates faith-building classes for a purchase choice; **NO** normal production. |

**Completeness:** source-wide `rg -n 'CheckBuildingBuildSanity\s*\(' CvGameCoreDLL_Expansion2` found the 15 external caller sites above, the two overload definitions, and the slow-overload forwarding expression at `CvBuildingProductionAI.cpp:150`. That forwarding call is covered in the overload paragraph; it is dispatch between signatures, not a separate caller context. No other external C++ caller was found. A call nested inside a helper is a distinct valuation context even if its parent is normal building sanity.

## Minimal safe instrumentation boundaries

Current Task 2U has the generic seven tables (`AIProductionDecision`, `AIProductionCandidate`, `AIProductionTerm`, player/city flavor state, `AIProductionFilter`, `AIProductionEvent`). In this checkout, `ChooseProduction` begins a root scope, `LogPossibleBuilds(PRE/POST)` reports vector members, and `LogCityProduction` reports selection (`scratch/task-2u-vp548/CvCityStrategyAI.cpp:708-715,926,1020,2026-2032,2128-2132`). `AIProductionFilter` is optional and represents explicit rejection filters (`AIUnitDecisionTrace.cpp:410-420`). The accepted city-production owner says normal surviving non-unit candidates can inherit an actual pre-duration value through the duration observer, but rejected non-unit sanity results may leave `SanityWeight=0`; this zero is **not** a measured rejection result. Existing `LogInvalidItem` is source logging, not proof of an SQLite candidate row.

For the normal production root, the smallest observational boundaries are:

1. Preserve existing PRE membership and raw cached weight from the actual `m_BuildablesPrecheck` logging point. If specifically needed, count aggregate building-loop exits by broad stage (null/explicit filters/native canConstruct/positive weight); do not emit one row per failed `canConstruct` across every DB definition and do not call `canConstruct` a second time.
2. At `CvCityStrategyAI.cpp:945`, retain the already-computed `iNewWeight` once. `>0` is the exact survival test; `<=0` is the sanity rejection. Record it before the if/else so both branches have the actual return. Do not instrument every internal scorer term for this admission report. The same pattern at the Hurry call must carry a different root/context and its pre-duration seed semantics.
3. Reuse existing post-pool/fallback, selected-winner, queue semantic event and completion boundaries from city-production/queue owners. Do not infer “accepted” from `LogCityProduction`/Decision winner; observe the actual `pushOrder` `bValid` result. Normal `pushOrder` application is at `CvCity.cpp:29317-29359`; the strategy call is `CvCityStrategyAI.cpp:1122`.
4. Keep desired-wonder and best-city roots separate. A best-city flag or desired-wonder result is not a normal candidate or successful construction.

No per-object `never generated` fact can currently be recovered from a missing candidate row: normal PRE does not record each enumerated ID, the automated/puppet/ignore/canConstruct gates have no generic candidate event here, and logging may be disabled or sparse. With no schema addition, define PRE absence as “not observed as admitted,” not as proof that a specific native gate rejected it. Aggregate boundary counters can identify which stage removed counts if root-level accounting is separately supported; exact object-specific failed-gate reasons would require observing the actual gate outcomes inside the existing pass (especially the two Lua vetoes) and should remain optional/filter-scoped. This avoids extra legality calls, flavor reads, scoring, RNG, or changing iteration order.

### Open semantic limits / blocker status

`VERIFIED_IN_SOURCE`: the direct eligibility gates, native helper order, caller flags, replacement mapping, and queue recheck are mapped above. Effective database rows/Defines, current custom-mod and event-script listeners, and live Lua veto results remain unresolved external inputs. **BLOCKS_IMPLEMENTATION: NO for sparse observational status logging at the boundaries above.** **BLOCKS_IMPLEMENTATION: YES if the implementation requirement is an exact per-building reason for every failed native `canConstruct`**: current candidate records omit these pre-admission exits, and source alone cannot establish registered `PlayerCanConstruct`/`CityCanConstruct` listener behavior. Capturing the actual returned bool is safe; attributing a veto to a specific listener/gate requires additional script/runtime evidence or explicit in-helper instrumentation.
