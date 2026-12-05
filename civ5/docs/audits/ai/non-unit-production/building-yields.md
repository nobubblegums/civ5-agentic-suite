# Task 3A — building yield score helper (yield subscore)

## Status and boundary

- **VERIFIED_IN_SOURCE:** selected gameplay authority is VP 5.4.8, clean HEAD `7307aefdf985a4f401a7996a896283557b896e2b` (snapshot `src-20261029-vp-548`; see [source-snapshots](../source-snapshots.md#task-1u-b-authoritative-vp-548-identity)). This pass inspected the complete `CityStrategyAIHelpers::GetBuildingYieldValue` body, `CvBuildingEntry` loaders/accessors, its one direct scorer caller, and the precomputed building-interaction contract. No 5.4.8 effective DB or runtime was examined.
- The older [building valuation owner](../buildings/valuation.md) is `legacy-vp526`, detailed but field-incomplete and not current proof. The current [city-production owner](../city-production.md#5-initial-scoring-and-category-value) has the correct 5.4.8 layered model and identifies quirks; it expressly leaves exhaustive non-unit provenance partial. The following is a targeted current-source expansion of that one helper, not promotion of the older audit.
- **Scope:** `CvCityStrategyAI.cpp:3407–4388`, exact function `CityStrategyAIHelpers::GetBuildingYieldValue(CvCity*, BuildingTypes, const SPlotStats&, const vector<int>&, YieldTypes, int&)`; direct scoring caller `CvBuildingProductionAI.cpp:1166` inside `CvBuildingProductionAI::CheckBuildingBuildSanity`. This does not audit the other building helpers, their output arithmetic, all policy/religion producer internals, or full selector roots.
- All numbers/conditions below are source expressions, not observed effective building rows or runtime inputs. `VERIFIED_IN_DB`: none. `RUNTIME_TESTED`: none. No implementation or tests were run.

## Return and consumer contract

At CvCityStrategyAI.cpp:3407–3428 (`~/civ5/baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp:3407`, external evidence), the helper resolves `GC.getBuildingInfo(eBuilding)` and starts a local int score at 0. If the entry is null it returns 0 **before assigning the `int& iFlatYield` output**. Otherwise it resolves owner/current era, computes `iYieldRate = max(1, pCity->getYieldRateTimes100(eYield) / 100)` with integer truncation, assigns `iFlatYield=0`, `iModifier=0`, and `iInstant=0`. There is no later clamp or output range check. All score buckets and temporaries are `int`; normal `/` truncates toward zero. C++ signed overflow behavior is not guarded or widened in this helper.

The only direct call is CvBuildingProductionAI.cpp:1158–1172 (`~/civ5/baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvBuildingProductionAI.cpp:1158`, external evidence). For each yield (unless `!MOD_BALANCE_CORE_JFD && eYield > YIELD_CULTURE_LOCAL`), caller initializes `iDummyFlatYield=0`, stores the returned score in `iYieldValue`, and passes that score to `GetBuildingTraitValue`. **The caller does not read `iDummyFlatYield` afterward**; it is not independently added to `iBonus`. The return enters the caller's yield/trait/happiness treatment and then the building's bonus accumulator. Thus hook the returned `iYieldValue` per `(building,eYield,invocation)`; a log of `iFlatYield` alone cannot represent this score.

## Ordered native mutation catalog

IDs `y001`–`y180` below are stable semantic site names proposed for `AIProductionTerm.Step`; `y029` is reserved documentation-only `NO_HOOK` for an expression inside a comment. The other 179 IDs identify every active compound write (`+=`, `*=`, `/=`) in exact source order. Every active row records the RHS that should be observed as the native operand, not recomputed by the logger. Conditions, ranges, loop domains and integer scales are included. Exact line anchors refer to the pinned file linked above. Repeated loop executions share a site ID and need a key in `Reason` (see telemetry proposal). Non-compound derivations and control gates have separate `yc001+` IDs below.

### Flat-yield bucket: y001–y067

| Site | Line | Native operation and gate / domain |
|---|---:|---|
| y001 | 3431–33 | `iFlatYield += GetYieldChange(eYield)` iff field `>0`. |
| y002 | 3435–37 | `+= field * max(1,iEra) / 100` iff era-scaled-times-100 field `>0`; int multiply then `/100`. |
| y003 | 3439–41 | `+= perLocalTheme(eYield) * totalThemedBuildings` iff field `>0`. |
| y004 | 3443–45 | `+= perCityStrengthTimes100(eYield) * getStrengthValue() / 10000` iff building field `>0`. |
| y005 | 3448–50 | `+= city.GetYieldChangesPerCityStrengthTimes100(eYield) * building.DefenseModifier / 10000` iff building `DefenseModifier` is truthy and city accumulator `>0`. |
| y006 | 3452–63 | Copy cached tech map; for each tech with `GET_TEAM(owner team).HasTech(tech)`, if inner map contains selected `eYield`, add its `Yield` value. No positivity gate on the mapped value. |
| y007 | 3468–79 | Copy accomplishment map; each accomplishment with completion count `>0`, if selected yield exists, add `mappedYield * completionCount`. |
| y008 | 3486–89 | `iValue = cityPopulation * YieldChangePerPop / 100`; add iff per-pop field `>0`. `/100` occurs before addition. |
| y009 | 3491–94 | `iValue = empireTotalPopulation * YieldChangePerPopInEmpire / 100`; add iff field `>0`; `/100` before addition. |
| y010 | 3497–99 | `+=(fraction per X building * GetNumBuildings()).Truncate()` iff fraction `>0`. Fraction stores numerator/`NumRequired`; `Truncate()` is integer numerator/denominator toward zero. |
| y011 | 3501–03 | Same fractional pattern for `GetPlotList().size()` (city tiles), iff field `>0`. |
| y012 | 3505–07 | Add `YieldChangeFromPassingTR(eYield)` iff field `>0` and the city's plot `IsTradeUnitRoute()`. |
| y013 | 3509–11 | `+=(fraction per CS strategic resource * GetNumStrategicResourcesFromMinors()).Truncate()` iff fraction `>0`. |
| y014 | 3513–17 | If per-religion field `>0`, `tempYield=field*numReligions/100`; add `tempYield/2` only when follower religions `==1`, else add `tempYield`. Both divisions truncate separately. |
| y015 | 3520–22 | `+= ThemingYieldBonus(eYield)*5` iff field `>0`. |
| y016 | 3525–27 | `+= YieldChangePerMonopoly(eYield)*GetNumGlobalMonopolies()` iff field `>0`. |
| y017 | 3530–32 | Add event building-class/city yield `*5` iff `GetEventBuildingClassCityYield(class,eYield)>0`. |
| y018 | 3535–37 | `+= RiverPlotYieldChange(eYield)*countNumRiverPlots()` iff city plot is river and field `>0`. |
| y019 | 3539–41 | `+= SeaPlotYieldChange(eYield)*countNumWaterPlots()` iff field `>0`. |
| y020 | 3543–45 | `+= LakePlotYieldChange(eYield)*countNumLakePlots()` iff field `>0`. |
| y021 | 3547–50 | `+= numCities*LakePlotYieldChangeGlobal(eYield)*cityLakePlotCount` iff global field `>0`; this estimates global value using this city's lake count. |
| y022 | 3552–55 | If GoldenAgeStart field `>0`, add `max(1, 3*field*(GetHappinessForGAP()+GetGoldenAgePointsFromEmpireTimes100()/100)/max(1,GetGoldenAgeProgressThreshold()))`. Inner empire-GAP `/100` precedes addition; threshold denominator is clamped to at least 1; final estimate maxes at 1. |
| y023 | 3557–61 | If per-GA field `>0`, `n=YieldChangePerGoldenAgeCap/field`; add `n*field/2/(iEra+1)` with left-to-right integer truncation. Positive field prevents the first zero divisor; `(era+1)` is not clamped. |
| y024 | 3563–67 | For each `j=0..NUM_YIELD_TYPES-1`, if `GetYieldFromYield(eYield,j)>0`, add `iYieldRate / thatField`. `iYieldRate` is the current *outer eYield* rate for every `j`; it is not multiplied by the mapped percentage. |
| y025 | 3570–72 | If global `GreatWorkYieldChange(eYield)>0`, add that field times `(player total GreatWorkSlots/2)`; division occurs before multiplication. |
| y026 | 3574–76 | Gate is `GreatWorkYieldChangeLocal(eYield)>0`, but operand mistakenly reads **global** `GetGreatWorkYieldChange(eYield) * city available GreatWorkSlots`; the local field is not the multiplied value. |
| y027 | 3579–85 | For cached `buildingInteractions` entries with a valid target entry, add `outer.GetBuildingClassYieldChange(targetClass,eYield)*numCities`; no selected-yield positivity test. |
| y028 | 3587–89 | If target building class count in this city `>0`, add outer local-class yield change `*5`. |
| y029 | 3590–96 | `NO_HOOK` — documentation-only reservation for the commented-out `else if (pCity->canConstruct(...))` and `iFlatYield += localYield*2`; it is not an active write, gate, or execution path. |
| y030 | 3597–3600 | `else` when local target building-class count is zero: add outer local-class yield change raw (no positivity check). |
| y031 | 3603 | In same valid-interaction loop add class yield modifier `*numCities*2` to `iModifier`, with no positivity check for this selected yield. |
| y032–033 | 3608–17 | For each terrain index, skip `NO_TERRAIN`; `iCount=plotStats.vTerrainCount[i]`. Add `iCount*TerrainYieldChange` to flat and `iCount*YieldPerXTerrain` to `iFlatYieldTimes100`; both are unconditional (negative rows/count products pass). |
| y034–035 | 3623–29 | For each feature, skip `NO_FEATURE`; use `plotStats.vFeatureCount`. Add count*FeatureYieldChange to flat and count*YieldPerXFeature to shared times100 accumulator, unconditional. |
| y036 | 3631 | After terrain **and** feature loops, add combined `iFlatYieldTimes100/100` once, integer truncate. |
| y037–041 | 3635–3682 | For each non-`NO_RESOURCE`: `bWater` iff resource allows coast/ocean and not any of terrain DESERT/GRASS/HILL/PLAINS/SNOW/TUNDRA; if `bWater && !city.isCoastal()` skip; require resource revealed and `vResourceCount>0`. Then (a) only outer `eYield==CULTURE` and resource culture field `>0`: count*CultureChange; else-if only `eYield==FAITH` and faith field `>0`: count*FaithChange; (b) any selected yield, ResourceYieldChange `>0`: count*field; (c) resource usage `LUXURY` and LuxuryYieldChanges(eYield)>0: count*field; (d) bWater and SeaResourceYieldChange(eYield)>0: count*field. Each passing add is distinct y037…y041. |
| y042–043 | 3686–96 | For every non-`NO_IMPROVEMENT`, use `plotStats.vImprovementCount`; add count*local ImprovementYieldChange and count*global ImprovementYieldChange*number of player cities. Both unconditional. |
| y044–045 | 3699–3700 | Add `plotStats.iCityConnectionCount * CityConnectionPlotYieldChange`; add player `GetNumCityConnectionPlot() * global field`; unconditional. |
| y046 | 3702–04 | For `eYield==GOLD` and either trade-route bonus field `>0`, add `(GetTradeValuesAtCityTimes100(city,GOLD)/100)*(recipientBonus+targetBonus)`. Trade value is truncated to whole Gold before multiplying by the summed bonus. |
| y047 | 3707–10 | Compute `iYieldPolicyBonus = player.GetBuildingClassYieldChange(class,eYield,allExistingBuildings) + playerPolicies.GetBuildingClassYieldChange(class,eYield)`; add only if this combined result `>0`. |
| y048–053 | 3713–3745 | Specialist branch: valid building SpecialistType and SpecialistCount>0; valid specialist entry. Start `iSpecialistYield` from specialist-info `getYieldChange(eYield)`. Add (y048) generic player extra yield only when specialist is not default laborer; then (y049) typed player extra, (y050) player trait specialist change, (y051) city event specialist yield, (y052) city specialist extra. If religious majority `>= RELIGION_PANTHEON` and religion object exists, add belief specialist yield (y053). |
| y054–062 | 3750–75 | If composed specialist yield `>0`, first multiply it by new specialist count (y054). If slots `==0`: multiply `*2` (y055), then flat add `iSpecialistYield * iNumNewSpecialists` again (y056), so new-slot count is squared. Else if `(slots-existingSpecialists)!=0` (not strictly positive): `*2`, `/3` as separate int steps (y057–058), add `*max(1,existing)` (y059). Else: `*3`, `/2` (y060–061), add `max(1,existing)*yield` (y062). These are mutually exclusive. |
| y063–064 | 3780–86 | If per-ally/per-friend times100 field `>0`, respectively add `field*max(numMinorAlive/4,CSAllies)/100` or `field*max(numMinorAlive/4,CSFriends)/100`; alive-minor `/4` and final `/100` are integer truncations. |
| y065 | 3788–90 | Add `YieldFromInternal(eYield)` iff positive. Loader names its table `Building_YieldFromInternalTR`. |
| y066–067 | 3794–3815 | Independent nested loop over all specialists with valid info and `GetSpecialistSlots(spec)>0`, then all yield enum values except `NO_YIELD`. y066 unconditionally adds `2*Building_SpecialistYieldChangesLocal(spec, innerYield)*numWorkers`; y067, iff `Building_SpecialistYieldChanges(spec,innerYield)>0`, adds `numWorkers*numCities*field*5`. The inner yield is not the outer scored `eYield`; this pair executes again for every outer-yield call. |

### Instant-yield bucket: y068–y132

All entries add to `iInstant`; unless noted each DB yield field is gated `>0`. A later single gate uses only the **net** `iInstant>0`, so negative components can cancel positive ones and nonpositive net instant value is ignored.

| Site | Line | Native operation and gate / domain |
|---|---:|---|
| y068–069 | 3826–32 | Add YieldFromInternalTREnd and YieldFromInternationalTREnd direct. |
| y070 | 3834–37 | If YieldFromLongCount>0 and Maya calendar active: `field*max(1,13-currentBaktun)`. |
| y071–072 | 3839–49 | If writer/artist bulb field>0, add city count of corresponding specialist times field. Types come from `getInfoTypeForString(...,true)`. |
| y073 | 3851–69 | If GP per-turn map nonempty, loop GP→specialist (skip `NO_SPECIALIST`)→yield pairs; only output pair `.second==eYield`; add `specialistCount * empireYieldRateTimes100(inputYield,true) * mapValue /10000`. No map-value positivity gate; integer division after the full product. |
| y074 | 3874–77 | **Second identical Long Count gate and expression** as y070; its value is counted twice when Maya/field conditions hold. |
| y075–076 | 3879–85 | Add YieldFromConstruction, then YieldFromDeath directly. |
| y077–078 | 3887–90 | If GPExpend field>0, add `field*max(10,(100+playerGPRateModifier+cityTotalGPRateModifier)/10)`; integer `/10`. Under this same gate also add `trait.WLTKDGPImprovementModifier*10` (not itself positivity-gated). |
| y079–086 | 3892–3922 | Direct YieldFromTech; YieldFromVictory `/5`; VictoryEraScaling direct; VictoryGlobal direct; VictoryGlobalEraScaling `*5`; VictoryGlobalInGoldenAge `/3`; its era-scaled form `*5/3` left-to-right; VictoryGlobalPlayer `*25`. Each uses its own field `>0` gate. |
| y087–090 | 3925–39 | YieldFromPillage direct; global pillage `*10`; global-player pillage `*25`; InstantYield direct, each field `>0`. |
| y091–092 | 3941–47 | If YieldFromBirthRetroactive>0 add `population*field`; if GrowthExtraYield>0 add direct. |
| y093 | 3949–51 | If YieldFromBorderGrowth>0 add `field - cityPlotCultureCostModifier - playerPlotCultureCostModifier + cityYieldRateModifier(CULTURE_LOCAL) + playerYieldRateModifier(CULTURE_LOCAL)`. Each negation is multiplication by `-1`. |
| y094 | 3953–55 | If YieldFromPolicyUnlock>0 add `(-player policyCostModifier)+field`. |
| y095–099 | 3957–75 | If each spy yield field >0, add `max(1,numSpies)*field/15` (attack), `/40` (defense), `/20` (identify), `/15` (defense-or-identify), `/15` (rig election). Each division truncates. |
| y100–102 | 3977–87 | If YieldFromPurchase>0, add it, then under same outer gate add `-player InvestmentModifier` iff that negated value>0, and `-trait InvestmentModifier` iff >0. |
| y103–105 | 3990–4002 | If YieldFromPurchaseGlobal>0, initialize `iTemp=field`; conditionally add each positive negated player/trait investment modifier to `iTemp`; then add `iTemp*numCities` to instant. City count applies to the base and investment terms. |
| y106–107 | 4004–09 | If YieldFromFaithPurchase>0 add it; additionally add it a second time iff trait `IsReligious()`. |
| y108–110 | 4011–23 | If YieldFromUnitLevelUp>0, independently compare this city to best military city for LAND, SEA, AIR; add field once for each equality (0–3 times). |
| y111 | 4026–28 | If YieldFromUnitLevelUpGlobal>0 add `field*iEra` (era is not maxed). |
| y112–114 | 4031–43 | If CombatExperienceTimes100>0, same three independent best-city domain comparisons; each match adds `field/100` (each domain separately truncates). |
| y115–117 | 4047–59 | If YieldFromUnitProduction>0, same independent LAND/SEA/AIR best-city comparisons; add direct field for each match. |
| y118–122 | 4063–74 | If YieldFromBirth>0: add urgency `max(1,50-population)`; add `field + current city Food times100/100 + city GrowthExtraYield(eYield)+player CityGrowthMod`; if capital add CapitalGrowthMod; then add trait WLTKD GP-improvement modifier and GrowthBoon. |
| y123–127 | 4076–87 | If YieldFromBirthEraScaling>0, same structure; main field term is `iEra*field`. |
| y128–132 | 4089–4100 | If Buildings.GPPOnCitizenBirth>0, same structure; main field term is `iEra*GPPOnCitizenBirth`. |

### Modifier bucket and final conversion: y133–y180

| Site | Line | Native operation and gate / domain |
|---|---:|---|
| y133 | 4107–09 | If GoldenAgeYieldMod>0 add it to current `iModifier` (which may already contain y031 class interactions). |
| y134–135 | 4110–13 | Under y133 block, if `getGoldenAgeModifier(false)!=0`, multiply * `(100+modifier)` then divide `/100` (separate int writes). |
| y136–137 | 4115–18 | Under y133 block, if GoldenAgeTourism>0, multiply *125 then `/100`. |
| y138–139 | 4120–23 | Under y133 block, if trait WonderProductionModGA>0, multiply by `(100+traitMod)` then `/100`. |
| y140 | 4126–34 | Under y133 block, if state religion exists, religion object exists and belief GoldenAge yield bonus `>0`, add `beliefBonus*2`. |
| y141 | 4140–42 | If event building-class city yield modifier>0, add it *2. |
| y142 | 4145–47 | If InstantYieldFromWLTKDStart>0, add field `/20`. |
| y143–144 | 4150–62 | If YieldFromWLTKD>0 add it; if state religion/religion exist and belief YieldFromWLTKD>0, add belief value *10. |
| y145–149 | 4168–89 | Independently, if positive: AreaYieldModifier*5; YieldFromProcessModifier*2; YieldModifierEraScaling*max(1,era); YieldModifier direct; GlobalYieldModifier*numCities. |
| y150–151 | 4193–4202 | If distance Base !=0 and capital exists: compute plot distance; if Falloff>0 add `min(Limit,Base+distance*Falloff)`, else add `max(Limit,Base+distance*Falloff)`. This can add negative values; neither branch requires positive result. |
| y152 | 4206–09 | If player policy BuildingClassYieldModifier>0, add. |
| y153 | 4211–16 | Only if city religious majority exactly equals player's state religion; compute city religion building yield-rate modifier and add iff >0. `NO_RELIGION==NO_RELIGION` can pass equality. |
| y154 | 4221–28 | `iDelta=0`; iff `iFlatYield>0`, set `iDelta=(iFlatYield*100)/iYieldRate`, then add. The multiplication precedes integer division. |
| y155–156 | 4231–42 | If net `iInstant>0`, first mutate it `*=max(1,iEra)`; set `iDelta=max(iInstant/2,iInstant/iYieldRate)` (both integer divisions), then add. |
| y157–159 | 4245–55 | If `iModifier>0`, mutate by `*=(100+iEra*iEra*iEra)` then `/=100`; set `iActualIncrease=(iModifier*iYieldRate)/100`; add it. Era-cubed factor and the final rate product are int arithmetic. |
| y160–161 | 4261–66 | Only if aggregate `iYieldValue>0`, multiply by city `getBaseYieldRateModifier(eYield)`, then divide `/100`; no clamp/recheck follows this base modifier before yield-specific adjustments. |
| y162 | 4273–75 | Culture only; if `FIRST_CULTURE_BUILDING` strategy exists and city uses it, `iYieldValue*=2`. |
| y163 | 4277–79 | Culture only; player's diplomacy says close to culture victory → `*2`. |
| y164–166 | 4281–97 | Culture only; loop all `MAX_MAJOR_CIVS`, skip NONE/self/invalid/minors. For each rival: close to culture victory → `*3`; else if influence trend toward us is RISING → `*2`; else if influence level >= FAMILIAR → `*2`. Else-if allows one multiplier per rival; multipliers accumulate across rivals. |
| y167 | 4303–05 | Science only; player close to spaceship victory → `*2`. |
| y168 | 4309–11 | Production only; close to world conquest → `*2`. |
| y169 | 4315–17 | Tourism only; close to culture victory → `*2`. |
| y170–175 | 4320–41 | Faith only: initialize individual personality FLAVOR_RELIGION. If Religious, multiply `*3`, then `/2`; else `*2`, then `/3`. If developing-religion economic strategy active, add `max(1,adjustedFlavor)` to score. If religions remain to found, score `*3`. The latter tests global number still to found. |
| y176–179 | 4363–77 | Independently apply current grand strategy: going Diplo and yield Gold/Faith => `*2`; World Conquest and Production/Gold => `*2`; Culture and Culture/Tourism => `*2`; Spaceship and Science/Food => `*2`. These can stack with prior close-victory/yield and Faith effects. |
| y180 | 4382–84 | Still inside the outer `iYieldValue>0` block, if `MOD_BALANCE_CORE_JFD` and yield Crime or Disease, multiply by `-1`. This is the only final negative override; there is no final lower/upper clamp. |

Non-compound derivations and control flow are indexed separately below as `yc001+`, retaining source order; the y rows retain the active accumulator mutations and their score gates. All loop order is native enumeration order (tech/accomplishment/maps, `GC` info IDs, then enum IDs); map iteration order is C++ ordered-key order.

The type-specific switch runs only when the aggregate score is positive. Beyond the individually gated Culture/Science/Production/Tourism/Faith cases above, `FOOD`, `GOLD`, `GOLDEN_AGE_POINTS`, `GREAT_GENERAL_POINTS`, `GREAT_ADMIRAL_POINTS`, `POPULATION`, `CULTURE_LOCAL`, and JFD `HEALTH`, `DISEASE`, `CRIME`, `LOYALTY`, `SOVEREIGNTY` have no case-specific adjustment. `NO_YIELD` reaches `UNREACHABLE()`; normal callers enumerate the yield domain. The second grand-strategy block then runs for all positive yield scores; the JFD Crime/Disease inversion is the final operation inside that positive-score gate.

### Ordered control and derived-value catalog: yc001–yc133

`yc` IDs are separate from the `y` accumulator sites. They give stable names and exact expressions for initialization, overwrite/derived intermediates, early returns, loop domains, and the main runtime branch gates. Simple field-`>0` gates that directly guard a `y` mutation are specified once in that y row; the entries below index the additional gate/derivation needed to know whether and how native scoring reaches those mutations. No source change or pointer declaration is implied.

| Site | Line | Kind | Exact derived expression / controlling condition |
|---|---:|---|---|
| yc001 | 3412 | SET | Initialize `iYieldValue = 0`. |
| yc002 | 3415–16 | RETURN/GATE | If `pkBuildingInfo == NULL`, return `0`; this precedes any write to output reference `iFlatYield`. |
| yc003 | 3420 | READ/SET | `iEra = kPlayer.GetCurrentEra()`. |
| yc004 | 3422 | SET | `iYieldRate = max(1, pCity->getYieldRateTimes100(eYield) / 100)`; integer division occurs before max. |
| yc005 | 3424 | SET/OUT | For non-null building, overwrite caller output `iFlatYield = 0`. |
| yc006 | 3425 | SET | Initialize `iModifier = 0`. |
| yc007 | 3426 | SET | Initialize `iInstant = 0`. |
| yc008 | 3452 | GATE | Tech branch only when `!GetTechEnhancedYields().empty()`. |
| yc009 | 3454 | DERIVE | Copy `mTechEnhancedYields = GetTechEnhancedYields()` before iterating. |
| yc010 | 3456 | LOOP | Ordered map range: begin to end; `it++`. |
| yc011 | 3458 | GATE | Tech contribution branch only when current player's team `HasTech((TechTypes)it->first)`. |
| yc012 | 3460 | DERIVE | `it2 = it->second.find(eYield)`. |
| yc013 | 3461 | GATE | Add only if `it2 != it->second.end()` (numeric mapped value may be any sign). |
| yc014 | 3468 | GATE | Accomplishment branch only when `!GetYieldChangesFromAccomplishments().empty()`. |
| yc015 | 3470 | DERIVE | Copy `mYieldsFromAccomplishments = GetYieldChangesFromAccomplishments()`. |
| yc016 | 3472 | LOOP | Ordered accomplishment-map range, begin to end; `it++`. |
| yc017 | 3474 | GATE | Require `GetNumTimesAccomplishmentCompleted((AccomplishmentTypes)it->first) > 0`. |
| yc018 | 3476 | DERIVE | `it2 = it->second.find(eYield)`. |
| yc019 | 3477 | GATE | Add only if `it2 != it->second.end()`. |
| yc020 | 3488 | SET | `iValue = pCity->getPopulation() * GetYieldChangePerPop(eYield) / 100`; division is part of the assigned int result. |
| yc021 | 3493 | SET | `iValue = GET_PLAYER(pCity->getOwner()).getTotalPopulation() * GetYieldChangePerPopInEmpire(eYield) / 100`; assigned int result. |
| yc022 | 3515 | SET | `numReligions = pCity->GetCityReligions()->GetNumReligionsWithFollowers()`. |
| yc023 | 3516 | SET | `tempYield = GetYieldChangePerReligion(eYield) * numReligions / 100`; truncates here before the one-religion adjustment. |
| yc024 | 3560 | SET | `iNumGoldenAgeBonuses = GetYieldChangePerGoldenAgeCap(eYield) / GetYieldChangePerGoldenAge(eYield)`; enclosing field `>0` gate is y023. |
| yc025 | 3563–67 | LOOP/GATE | `j` ranges `[0,NUM_YIELD_TYPES)`; for each, y024 getter is `GetYieldFromYield(eYield,(YieldTypes)j)>0`. |
| yc026 | 3579 | READ | `buildingInteractions = GC.getBuildingInteractions(eBuilding)`; use this cached vector as returned. |
| yc027 | 3580 | LOOP | `i` ranges `[0,buildingInteractions.size())` in cached vector order. |
| yc028 | 3582–83 | GATE | Process this vector entry only if `GC.getBuildingInfo(buildingInteractions[i])` is non-null. |
| yc029 | 3587–3600 | BRANCH | If this city has target class count `>0`, take local-yield `*5` site y028; otherwise take raw local-yield y030. The intervening `else if (pCity->canConstruct(...))` and `*2` line are commented out; y029 is `NO_HOOK`. |
| yc030 | 3607 | SET | `iNumTerrainInfos = GC.getNumTerrainInfos()`. |
| yc031 | 3608 | SET | Initialize shared hundredths accumulator `iFlatYieldTimes100 = 0`. |
| yc032 | 3609–17 | LOOP/DERIVE | Terrain loop `iI` in `[0,iNumTerrainInfos)`; `eTerrain=(TerrainTypes)iI`; skip `eTerrain==NO_TERRAIN`; then `iCount=plotStats.vTerrainCount[iI]`. |
| yc033 | 3620 | SET | `iNumFeatureInfos = GC.getNumFeatureInfos()`. |
| yc034 | 3621–29 | LOOP/DERIVE | Feature loop `iI` in `[0,iNumFeatureInfos)`; `eFeature=(FeatureTypes)iI`; skip `eFeature==NO_FEATURE`; then `iCount=plotStats.vFeatureCount[iI]`. |
| yc035 | 3633 | SET | `iNumResourceInfos = GC.getNumResourceInfos()`. |
| yc036 | 3634–41 | LOOP/DERIVE | Resource loop over `[0,iNumResourceInfos)`; `eResource=(ResourceTypes)iI`; skip `NO_RESOURCE`; read resource terrain metadata; initialize `bWater=false`. |
| yc037 | 3643–49 | GATE/SET | Set `bWater=true` iff `(isTerrain(COAST)||isTerrain(OCEAN)) && !(isTerrain(DESERT)||isTerrain(GRASS)||isTerrain(HILL)||isTerrain(PLAINS)||isTerrain(SNOW)||isTerrain(TUNDRA))`. |
| yc038 | 3650–51 | GATE/CONTINUE | If `bWater && !pCity->isCoastal()`, skip this resource. |
| yc039 | 3655–56 | GATE/CONTINUE | If `!kPlayer.IsResourceRevealed(eResource)`, skip this resource. |
| yc040 | 3658 | SET | `iNumResource = plotStats.vResourceCount[iI]`. |
| yc041 | 3661–82 | GATE | Resource yield sites y037–y041 require `iNumResource>0`; within it culture field (`eYield==CULTURE`) and faith field (`else if eYield==FAITH`) are mutually exclusive; other resource-yield, luxury, and water-yield checks are separate independent `if`s. |
| yc042 | 3687 | SET | `iNumImprovementInfos = GC.getNumImprovementInfos()`. |
| yc043 | 3688–96 | LOOP/DERIVE | Improvement loop `[0,iNumImprovementInfos)`; `eImprovement=(ImprovementTypes)iI`; skip `NO_IMPROVEMENT`; then `iCount=plotStats.vImprovementCount[iI]`. |
| yc044 | 3702–04 | GATE | Trade-route term y046 requires `(recipientBonus>0 || targetBonus>0) && eYield==YIELD_GOLD`. |
| yc045 | 3707 | SET | `iYieldPolicyBonus = kPlayer.GetBuildingClassYieldChange(class,eYield,allExistingBuildings) + kPlayer.GetPlayerPolicies()->GetBuildingClassYieldChange(class,eYield)`. |
| yc046 | 3708–10 | GATE | Add y047 only if combined `iYieldPolicyBonus>0`. |
| yc047 | 3713 | SET | `eSpecialist=(SpecialistTypes)pkBuildingInfo->GetSpecialistType()`. |
| yc048 | 3714 | GATE | Specialist block only if `eSpecialist != NO_SPECIALIST`. |
| yc049 | 3716 | SET | `iNumNewSpecialists=pkBuildingInfo->GetSpecialistCount()`. |
| yc050 | 3717 | GATE | Specialist slot scoring only if `iNumNewSpecialists>0`. |
| yc051 | 3719 | SET | `iExistingSpecialists=pCity->GetCityCitizens()->GetSpecialistCount(eSpecialist)`. |
| yc052 | 3721 | SET | `iSpecialistSlots=pCity->GetCityCitizens()->GetSpecialistSlots(eSpecialist)`. |
| yc053 | 3723 | SET | Initialize `iSpecialistYield=0` before specialist-info lookup. |
| yc054 | 3725–26 | GATE | Continue specialist-yield construction only when specialist info is non-null. |
| yc055 | 3728 | SET/OVERWRITE | `iSpecialistYield=pkSpecialistInfo->getYieldChange(eYield)` overwrites the initialized zero. |
| yc056 | 3731 | GATE | The generic `getSpecialistExtraYield(eYield)` is skipped when `eSpecialist==GD_INT_GET(DEFAULT_SPECIALIST)`; typed/player/trait/event/city additions remain separate y049–y052 operations. |
| yc057 | 3739 | SET | `eMajority=pCity->GetCityReligions()->GetReligiousMajority()`. |
| yc058 | 3740 | GATE | Belief specialist-yield addition requires `eMajority>=RELIGION_PANTHEON`. |
| yc059 | 3742–43 | GATE | It additionally requires the religion lookup for `(eMajority,pCity->getOwner())` to resolve. |
| yc060 | 3750 | GATE | Specialist additions y054–y062 run only when fully composed `iSpecialistYield>0`. |
| yc061 | 3756 | BRANCH | `iSpecialistSlots==0` selects first-slot branch y055–056. |
| yc062 | 3763 | BRANCH | Otherwise `(iSpecialistSlots-iExistingSpecialists)!=0` selects open/unequal-slot branch y057–059; predicate is not `>0`. |
| yc063 | 3763–75 | BRANCH | Remaining case (slots nonzero and slots-existing exactly zero) selects y060–062 branch. |
| yc064 | 3793 | SET | `iNumCities=kPlayer.getNumCities()` for the specialist synergy loop and later reuse. |
| yc065 | 3794–99 | LOOP/GATE | Specialist loop over `[0,GC.getNumSpecialistInfos())`; cast index to specialist; require specialist info non-null. |
| yc066 | 3800–02 | SET/GATE | `iNumWorkers=GetSpecialistSlots(eSpecialist)`; if `iNumWorkers<=0`, continue to next specialist. This is slot count, not a separate active-worker query. |
| yc067 | 3804–09 | LOOP/GATE | Inner yield loop `[0,NUM_YIELD_TYPES)`; set `yield=(YieldTypes)ui`; skip `yield==NO_YIELD`. |
| yc068 | 3813–15 | GATE | Global building specialist synergy y067 only if `GetSpecialistYieldChange(eSpecialist,yield)>0`; local y066 remains unconditional. |
| yc069 | 3834–37 | GATE | First Long Count site y070 requires field `>0` and `IsUsingMayaCalendar()`. |
| yc070 | 3839–43 | GATE/SET | Writer-bulb term requires field `>0`; then resolve `eWriter=GetInfoTypeForString("SPECIALIST_WRITER",true)`. |
| yc071 | 3845–49 | GATE/SET | Artist-bulb term requires field `>0`; then resolve `eArtist=GetInfoTypeForString("SPECIALIST_ARTIST",true)`. |
| yc072 | 3851 | GATE | GP-per-turn map branch only when map is nonempty. |
| yc073 | 3853 | DERIVE | Copy `mYieldFromGPBirthScaledWithPerTurnYield=GetYieldFromGPBirthScaledWithPerTurnYieldMap()`. |
| yc074 | 3855–57 | LOOP/DERIVE | Ordered outer GP-map loop; `eGreatPerson=it->first`. |
| yc075 | 3858–60 | DERIVE/GATE | `eSpecialist=(SpecialistTypes)GetGreatPersonInfo(eGreatPerson)->GetSpecialistType()`; if `NO_SPECIALIST`, continue. |
| yc076 | 3862 | DERIVE | Copy current GP's inner yield-pair map `mInnerYieldMap=it->second`. |
| yc077 | 3864–67 | LOOP/DERIVE/GATE | Ordered inner map loop; `eYieldPair=it2->first`; add y073 only when `eYieldPair.second==eYield`. |
| yc078 | 3874–77 | GATE | Second Long Count site y074 independently repeats field `>0 && IsUsingMayaCalendar()`. |
| yc079 | 3977–87 | GATE | If YieldFromPurchase>0, base purchase enters y100; player and trait investment modifiers are separately added only when their respective `modifier * -1 >0`. |
| yc080 | 3990 | GATE | Global-purchase branch only when `GetYieldFromPurchaseGlobal(eYield)>0`. |
| yc081 | 3992 | SET | Initialize `iTemp=GetYieldFromPurchaseGlobal(eYield)` before optional investment terms. |
| yc082 | 3994–96 | GATE/ADD | If `kPlayer.GetInvestmentModifier()*-1>0`, add the negated player modifier to `iTemp`. |
| yc083 | 3998–4000 | GATE/ADD | If `GetPlayerTraits()->GetInvestmentModifier()*-1>0`, add the negated trait modifier to `iTemp`. |
| yc084 | 4002 | ADD | Add `iTemp*iNumCities` to `iInstant`; city count applies to base field and qualifying investments. |
| yc085 | 4004–09 | GATE | Faith-purchase field `>0` adds base y106; trait `IsReligious()` separately enables y107. |
| yc086 | 4011–23 | GATE | If unit-level-up field `>0`, test `GetBestMilitaryCity(NO_UNITCOMBAT,DOMAIN_LAND)==pCity`, then SEA, then AIR independently; no `else`/early exit. |
| yc087 | 4026–28 | GATE | Global unit-level-up field `>0` gates y111. |
| yc088 | 4031–43 | GATE | If CombatExperienceTimes100 field `>0`, test the same independent LAND/SEA/AIR best-city equalities for y112–y114. |
| yc089 | 4047–59 | GATE | If UnitProduction field `>0`, test the same independent LAND/SEA/AIR best-city equalities for y115–y117. |
| yc090 | 4063–74 | GATE | Birth branch requires its field `>0`; CapitalGrowthMod is added only when `pCity->isCapital()`. |
| yc091 | 4076–87 | GATE | Era-scaled birth branch has its own field `>0` gate and same capital subgate. |
| yc092 | 4089–4100 | GATE | Citizen-birth GPP branch requires `GetGPPOnCitizenBirth()>0` and same capital subgate. |
| yc093 | 4107–23 | GATE | y133–y139 golden-age modifier block is outer-gated by `GoldenAgeYieldMod(eYield)>0`; nested modifier checks are exactly those in y134–y139. |
| yc094 | 4126 | SET | `eReligion=kPlayer.GetReligions()->GetStateReligion()` inside the y133 block. |
| yc095 | 4127–34 | GATE | Golden-age belief term requires `eReligion!=NO_RELIGION`, religion lookup resolves, and belief yield bonus `>0`. |
| yc096 | 4140–42 | GATE | Event city yield-modifier term y141 only if event result `>0`. |
| yc097 | 4145–47 | GATE | WLTKD-start modifier y142 only if its building field `>0`. |
| yc098 | 4150–62 | GATE/SET | WLTKD block y143 requires building field `>0`; at 4154 assign `eReligion=kPlayer.GetReligions()->GetStateReligion()`; belief term additionally requires `eReligion!=NO_RELIGION`, a resolved religion, and belief result `>0`. |
| yc099 | 4193–4202 | GATE/DERIVE | Distance branch requires `YieldModifierFromDistanceToCapitalBase(eYield)!=0`; then a capital must exist; `iDistanceToCapital=plotDistance(cityX,cityY,capitalX,capitalY)`; `Falloff>0` chooses `min`, else `max`. |
| yc100 | 4206 | SET | `iYieldPolicyModBonus=GetBuildingClassYieldModifier(class,eYield)`. |
| yc101 | 4207–09 | GATE | Add policy modifier y152 only if `iYieldPolicyModBonus>0`. |
| yc102 | 4211 | GATE | Religion-city branch iff `GetReligiousMajority()==GetStateReligion()`, including equality of NO sentinels. |
| yc103 | 4213–16 | SET/GATE | Under that equality, assign `iReligionPolicyBonus=pCity->getReligionBuildingYieldRateModifier(class,eYield)`; add y153 only if the assigned value `>0`. |
| yc104 | 4221 | SET | Initialize `iDelta=0` immediately before bucket conversion. |
| yc105 | 4222–28 | GATE/SET | If `iFlatYield>0`, overwrite `iDelta=(iFlatYield*100)/iYieldRate`, then y154 adds it. |
| yc106 | 4231–42 | GATE/SET | If net `iInstant>0`, y155 first scales it in place; then overwrite `iDelta=max(iInstant/2,iInstant/iYieldRate)` and y156 adds it. |
| yc107 | 4245–55 | GATE/SET | If net `iModifier>0`, y157–58 scale it; then `iActualIncrease=(iModifier*iYieldRate)/100`; y159 adds that value. |
| yc108 | 4258 | SET | Resolve static `eNeedCulture=(AICityStrategyTypes)GC.getInfoTypeForString("AICITYSTRATEGY_FIRST_CULTURE_BUILDING")`. |
| yc109 | 4259 | SET | Resolve static `eStrategyBuildingReligion=(EconomicAIStrategyTypes)GC.getInfoTypeForString("ECONOMICAISTRATEGY_DEVELOPING_RELIGION",true)`; `true` allows missing type. |
| yc110 | 4261–64 | GATE/SET | Only if the accumulated score `iYieldValue>0`, fetch `iBaseModifier=pCity->getBaseYieldRateModifier(eYield)`; y160–161 multiply then divide score by that value. |
| yc111 | 4268–4357 | SWITCH | `switch(eYield)`: special cases are Culture, Science, Production, Tourism, Faith; Food, Gold, Golden Age Points, Great General Points, Great Admiral Points, Population, Culture Local, and JFD Health/Disease/Crime/Loyalty/Sovereignty have no case-specific action; `NO_YIELD` calls `UNREACHABLE()`. Each case breaks; no fallthrough. |
| yc112 | 4273–75 | GATE | In Culture case, require `eNeedCulture!=NO_AICITYSTRATEGY` and city `IsUsingCityStrategy(eNeedCulture)` for y162. |
| yc113 | 4277–79 | GATE | In Culture case, player `IsCloseToCultureVictory()` enables y163. |
| yc114 | 4281 | LOOP | For Culture only, iterate player IDs `iPlayerLoop` in `[0,MAX_MAJOR_CIVS)`. |
| yc115 | 4283 | DERIVE | `eLoopPlayer=(PlayerTypes)iPlayerLoop`. |
| yc116 | 4285 | GATE | Rival loop body requires `eLoopPlayer!=NO_PLAYER`, not self, `IsPlayerValid(eLoopPlayer)`, and `!isMinorCiv()`. |
| yc117 | 4287–89 | BRANCH | First rival branch: if opponent `IsCloseToCultureVictory()`, y164 multiplies by 3. |
| yc118 | 4291–93 | ELSE-IF | Else if opponent `GetInfluenceTrend(kPlayer.GetID())==INFLUENCE_TREND_RISING`, y165 multiplies by 2. |
| yc119 | 4295–97 | ELSE-IF | Else if opponent influence level `>=INFLUENCE_LEVEL_FAMILIAR`, y166 multiplies by 2. These three opponent conditions are exclusive in this order per rival, but multiply cumulatively across rivals. |
| yc120 | 4303–05 | GATE | Science case and `IsCloseToSpaceshipVictory()` gate y167. |
| yc121 | 4309–11 | GATE | Production case and `IsCloseToWorldConquest()` gate y168. |
| yc122 | 4315–17 | GATE | Tourism case and `IsCloseToCultureVictory()` gate y169. |
| yc123 | 4322 | SET | In Faith case, `iFlavorReligion=kPlayer.GetFlavorManager()->GetPersonalityIndividualFlavor((FlavorTypes)GC.getInfoTypeForString("FLAVOR_RELIGION"))`. |
| yc124 | 4324–28 | BRANCH | Faith flavor uses Religious branch y170–171 if trait `IsReligious()`, otherwise y172–173; one branch executes. |
| yc125 | 4335–37 | GATE | If `IsUsingStrategy(eStrategyBuildingReligion)`, y174 adds `max(1,iFlavorReligion)`. |
| yc126 | 4340–41 | GATE | If `GetNumReligionsStillToFound()` is nonzero, Faith score y175 multiplies by 3. |
| yc127 | 4360 | READ | Read diplomacy state once to `pDiplo=kPlayer.GetDiplomacyAI()` before grand-strategy yield gates. |
| yc128 | 4363–65 | GATE | If `IsGoingForDiploVictory()` and yield is Gold or Faith, y176 multiplies by 2. |
| yc129 | 4367–69 | GATE | If `IsGoingForWorldConquest()` and yield is Production or Gold, y177 multiplies by 2. |
| yc130 | 4371–73 | GATE | If `IsGoingForCultureVictory()` and yield is Culture or Tourism, y178 multiplies by 2. |
| yc131 | 4375–77 | GATE | If `IsGoingForSpaceshipVictory()` and yield is Science or Food, y179 multiplies by 2. |
| yc132 | 4381–84 | GATE | Under outer `iYieldValue>0` gate, `MOD_BALANCE_CORE_JFD && (eYield==YIELD_JFD_CRIME || eYield==YIELD_JFD_DISEASE)` enables y180 negative inversion. |
| yc133 | 4388 | RETURN | Return final `iYieldValue` as-is; no max/min or range clamp follows. |

Every helper-local assignment that seeds or overwrites score/intermediate state and every nontrivial control gate needed to establish execution order is now indexed in this catalog or in the corresponding y mutation row. No other assignment or overwrite can change score state after the y180 condition.

## Leaf provenance: building-entry getter to effective-source field

`CvBuildingEntry::CacheResults` and its accessors establish data-row provenance; current source lookup is not proof that an effective DB contains a row/value. At CvBuildingClasses.cpp:967–1087 (`~/civ5/baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvBuildingClasses.cpp:967`, external evidence), `SetYields`, `SetFractionYields`, `PopulateArrayByValue`, and scalar `kResults.GetInt` map entry fields. Matrix loaders and fallback logic are at `CvBuildingClasses.cpp:1148–1335,1450–1475,1515–1580,1709–1784,1820–1880`.

| Getter/field leaf used here | Cached DB source (table / field keys) |
|---|---|
| `GetBuildingClassType`, `GetDefenseModifier`, `GetTradeRouteRecipientBonus`, `GetTradeRouteTargetBonus`, `GetSpecialistType`, `GetSpecialistCount`, `GetGPPOnCitizenBirth` | `Buildings.BuildingClass`, `Buildings.Defense`, `Buildings.TradeRouteRecipientBonus`, `Buildings.TradeRouteTargetBonus`, `Buildings.SpecialistType`, `Buildings.SpecialistCount`, `Buildings.GPPOnCitizenBirth` (`CvBuildingClasses.cpp:700,766,830,926–928`). |
| `GetYieldChange`, `GetYieldChangeEraScalingTimes100`, `GetYieldChangePerPop`, `GetYieldChangePerReligion`, `GetYieldModifierEraScaling`, `GetYieldModifier`, `GetAreaYieldModifier`, `GetGlobalYieldModifier`, `GetInstantYield` | `Building_YieldChanges`; `Building_YieldChangesEraScalingTimes100`; `Building_YieldChangesPerPop`; `Building_YieldChangesPerReligion`; `Building_YieldModifiersEraScaling`; `Building_YieldModifiers`; `Building_AreaYieldModifiers`; `Building_GlobalYieldModifiers`; `Building_InstantYield` (all keyed by BuildingType + YieldType). |
| `GetYieldChangesPerLocalTheme`, `GetYieldChangesPerCityStrengthTimes100`, `GetYieldChangePerBuilding`, `GetYieldChangePerTile`, `GetYieldChangePerCityStateStrategicResource`, `GetYieldChangePerPopInEmpire`, per-GA field/cap, per-monopoly, passing TR, per-ally/friend | `Building_YieldChangesPerLocalTheme`; `Building_YieldChangesPerCityStrengthTimes100`; `Building_YieldChangesPerXBuilding` and `Building_YieldChangesPerXTiles` (`NumRequired` denominator); `Building_YieldChangesFromXCityStateStrategicResource` (`NumRequired`); `Building_YieldChangesPerPopInEmpire`; `Building_YieldChangesPerGoldenAge` (`Yield`, plus `YieldCap`); `Building_YieldChangesPerMonopoly`; `Building_YieldChangesFromPassingTR`; `Building_YieldPerAllyTimes100`; `Building_YieldPerFriendTimes100`. |
| plot effects | `GetRiverPlotYieldChange` → `Building_RiverPlotYieldChanges`; Sea/Lake/Global lake → `Building_SeaPlotYieldChanges`, `Building_LakePlotYieldChanges`, `Building_LakePlotYieldChangesGlobal`; connection local/global → `Building_CityConnectionPlotYieldChanges`, `Building_CityConnectionPlotYieldChangesGlobal`; terrain → `Building_TerrainYieldChanges`; features → `Building_FeatureYieldChanges`; improvements local/global → `Building_ImprovementYieldChanges`, `Building_ImprovementYieldChangesGlobal`. Matrix rows use BuildingType plus Terrain/Feature/ImprovementType and YieldType. |
| resource effects | `GetResourceCultureChange` → `Building_ResourceCultureChanges.CultureChange`; `GetResourceFaithChange` → `Building_ResourceFaithChanges.FaithChange`; `GetResourceYieldChange` → `Building_ResourceYieldChanges.Yield`; `GetLuxuryYieldChanges` → `Building_LuxuryYieldChanges`; `GetSeaResourceYieldChange` → `Building_SeaResourceYieldChanges`. Keys include ResourceType; yield effects also YieldType. |
| class/specialist effects | `GetBuildingClassYieldChange` → `Building_BuildingClassYieldChanges.YieldChange`; local → `Building_BuildingClassLocalYieldChanges.YieldChange`; modifier → `Building_BuildingClassYieldModifiers.Modifier`; `GetSpecialistYieldChangeLocal` → `Building_SpecialistYieldChangesLocal.Yield`; `GetSpecialistYieldChange` → `Building_SpecialistYieldChanges.Yield`. |
| Great Work / theme / internal | `GetGreatWorkYieldChange`/Local → `Building_GreatWorkYieldChanges`/`Building_GreatWorkYieldChangesLocal`; `GetThemingYieldBonus` → `Building_ThemingYieldBonus`; `GetYieldFromInternal` → `Building_YieldFromInternalTR`; internal/international route end → `Building_YieldFromInternalTREnd`, `Building_YieldFromInternationalTREnd`. |
| instant/event families | Direct table names: `Building_YieldFromGoldenAgeStart`; `Building_YieldFromLongCount`; `Building_YieldFromGPBirthScaledWithWriterBulb`, `...ArtistBulb`, and `...PerTurnYield` (GP type, YieldIn, YieldOut, `Value`); `Building_YieldFromConstruction`, `Building_YieldFromDeath`, `Building_YieldFromGPExpend`, `Building_YieldFromTech`, `Building_YieldFromVictory`, `Building_YieldFromVictoryGlobal`, `Building_YieldFromVictoryGlobalPlayer`, `Building_YieldFromPillage`, `Building_YieldFromPillageGlobal`, `Building_YieldFromPillageGlobalPlayer`, `Building_YieldFromBirth`, `Building_YieldFromBirthRetroactive`, `Building_YieldFromUnitProduction`, `Building_YieldFromBorderGrowth`, `Building_YieldFromPolicyUnlock`, `Building_YieldFromUnitLevelUp`, `Building_YieldFromUnitLevelUpGlobal`, `Building_YieldFromCombatExperienceTimes100`, `Building_YieldFromPurchase`, `Building_YieldFromPurchaseGlobal`, `Building_YieldFromFaithPurchase`, `Building_GrowthExtraYield`, `Building_InstantYieldFromWLTKDStart`, `Building_WLTKDYieldMod`, `Building_YieldFromProcessModifier`, `Building_GoldenAgeYieldMod`. `Building_YieldFromBirth` and `Building_YieldFromVictory` families split through `IsEraScaling`; the global victory family additionally splits `GoldenAgeOnly`. |
| distance/tech/accomplishment | `GetYieldModifierFromDistanceToCapitalBase/Falloff/Limit` → `Building_YieldModifiersFromDistanceToCapital` fields `YieldBase/YieldFalloff/YieldLimit`; tech map → `Building_TechEnhancedYieldChanges(TechType,YieldType,Yield)` with legacy fallback `Buildings.EnhancedYieldTech` and `Buildings.TechEnhancedTourism`; accomplishment map → `Building_YieldChangesFromAccomplishments(AccomplishmentType,YieldType,Yield)`. |

`GetYieldFromYield` is loaded from `Building_YieldFromYieldPercent(YieldIn,YieldOut,Value)` (`CvBuildingClasses.cpp:1150–1185`); for this call `eYield` is the getter's first/YieldIn key and loop `j` the second/YieldOut key. `fraction::Truncate()` is exactly `num/den` (`CvGameCoreUtils.h:487–521`). Loader-based table mappings above are `VERIFIED_IN_SOURCE` only; row provenance, load-order final values and defaults remain unchecked.

## Non-building data and consumed helper-output contracts

These are immediate operands in the audited expressions, not a full producer-system audit. Capture the consumed output where used; do not call it again just to log. Runtime state and exact effective values are unknown without a matching recording.

- **City/player/game state:** current selected yield rate times100 (integer `/100`, then floor-at-1); city population, empire population, strength, themed buildings, building count, city plot-list size; city plot trade-route/river/coastal facts; current river/water/lake counts; per-terrain/feature/resource/improvement counts in passed `SPlotStats`; city-connection counts; player city count, minor-resource count, monopolies, allies/friends, number of alive minors, resource visibility, era, GA counters/threshold, Baktun, great-person modifiers, spies, investment modifiers, culture slots, religion followers/majority, specialist counts/slots, current food rate, yield-rate modifiers, population growth modifiers and capital identity/distance.
- **Caller-owned inputs:** `plotStats` arrays and `iCityConnectionCount`; `allExistingBuildings` is forwarded only to the player building-class yield helper. Log the supplied values or exact consumed result; do not rebuild them. `eBuilding`, `eYield`, and city/player are the helper's scope key.
- **Specialist component contract:** specialist base `getYieldChange(eYield)` plus the listed generic/typed player, trait, event, city, and optional majority-religion belief yields compose `iSpecialistYield` in that order. The religion call receives `(specialist,eYield,owner,pCity)` and returns an integer yield delta. It is admitted only for majority `>= RELIGION_PANTHEON` and a non-null religion object.
- **Trade contract:** `GetTradeValuesAtCityTimes100(pCity,GOLD)` is a city Gold route-value output in times100 units; the scorer truncates it to whole units before multiplying by the sum of recipient and target building bonuses. No route recomputation is needed for telemetry.
- **Event contract:** `GetEventBuildingClassCityYield(class,eYield)` and `...YieldModifier(class,eYield)` are event-produced class/yield deltas consumed as integer values, then scorer multiplies each by 5 and 2 respectively. Their event producer/history is outside this audit.
- **Religion contract:** `GetStateReligion()` is the queried player religion; when non-NO and the religion lookup resolves, this helper consumes the belief manager's `GetYieldBonusGoldenAge(eYield,player,pCity,true)`, `GetYieldFromWLTKD(eYield,player,pCity)`, or `GetSpecialistYieldChange(spec,eYield,owner,pCity)` result under the gates above. Do not infer effective beliefs from these accessor names. Source evidence and broader pantheon/state-religion limits remain in the existing religion/building owners.
- **Policy/player class contract:** player `GetBuildingClassYieldChange(class,eYield,allExistingBuildings)` plus `GetPlayerPolicies()->GetBuildingClassYieldChange(class,eYield)` form one summed flat input, admitted only if their sum is positive. Policy `GetBuildingClassYieldModifier(class,eYield)` is separately positive-gated. The class yield modifier for *building interactions* is a different building-entry row and is unconditionally added to `iModifier` inside the precomputed interaction loop.
- **Religion-building city modifier:** if city majority equals player's state religion, consume `pCity->getReligionBuildingYieldRateModifier(class,eYield)` and add only if positive.
- **Precomputed interaction set:** `GC.getBuildingInteractions(eBuilding)` returns a cached vector of target `BuildingTypes`. `CvGlobals::GameDataPostCache` creates it if any yield has positive outer `BuildingClassYieldChange`, local-class yield, or class modifier for that inner class (`CvGlobals.cpp:4445–4471`); scorer then evaluates **all** three fields for every returned target at its current `eYield`, without selected-yield positivity filters. Thus the interaction list is a data-derived eligibility cache and does not mean every scored contribution is positive. Preserve target class in the loop identity.
- **Victory/strategy signal outputs:** diplomacy `IsCloseTo*Victory`, `IsGoingFor*Victory`, economic developing-religion strategy, city culture-building strategy and opponent influence trend/level are consumed as booleans/enums. This report records their exact sites but does not expand their producer internals.

## Sparse root-scoped telemetry proposal

Current Task2U telemetry's generic `AIProductionTerm` stores `DecisionID,Sequence,Player,City,BuildableKindName,ObjectType,BeforeValue,Operand,AfterValue,Step,Target,VariableName,Operation,Reason,ParentObjectType`; current scope roots are `ChooseProduction`/`ChooseHurry`, terms are ordered and changed arithmetic is observable, but numeric `site` is discarded and no exhaustive non-unit formula trace exists ([current city-production owner §14](../city-production.md#14-instrumentation-semantics), [unit telemetry owner §13](../units/production.md#current-telemetry)). Use `Step="BY-y001"…"BY-y180"` (with y029 explicitly `NO_HOOK`) and stable `Step="BY-yc001"…` names for derived/control sites because `Step` is persisted; do not rely on the discarded numeric site parameter.

- Emit only when an already active root-scoped `AIProductionDecision` scope is active; no helper-created root and no rescoring/repeated getter, legality, RNG, cache, or selection calls. This naturally covers yield helper invocations nested under normal `ChooseProduction` and `ChooseHurry` if those current roots are enabled. A direct desired-wonder/best-wonder-city/policy/advisor path without an existing telemetry root remains uncorrelated; do not claim it is covered unless root instrumentation is separately assigned.
- Row identity inherits active `DecisionID`, turn, player, city, candidate kind=`BUILDING`, and building `ObjectType`; `eYield`, inner map key, terrain/feature/resource/improvement/specialist/loop key, and invocation depth/branch go in `Reason`/`Target` where a repeated site needs disambiguation. Use `ParentObjectType` for a nested/free-building target only if that caller already has an identified parent; never guess it from ambient candidate state.
- For each y site capture the exact native accumulator `BeforeValue`, the already evaluated RHS as `Operand`, and the actual native `AfterValue`, with `Target`/`VariableName` as `iFlatYield`, `iFlatYieldTimes100`, `iSpecialistYield`, `iInstant`, `iTemp`, `iModifier`, `iDelta`, `iYieldValue`, or `iActualIncrease`; `Operation` is ADD/MULTIPLY/DIVIDE/SET as applicable. For chained int calculations such as y057–061, y134–139, y157–158 and y170–173, emit the individual native multiply and divide mutations as cataloged. Do not derive `Operand=After-Before` after an overflowing or signed calculation; materialize/reuse the expression value once if the hook needs it, preserving the original single evaluation and operation order.
- Emit explicit sparse SET/branch records for derived sites and gates in the `yc` catalog, plus final helper RETURN (`iYieldValue`) and flat-ref output. Record only reached sites/true gates; where explaining a dropped candidate requires a false gate, use the existing generic `AIProductionFilter` only if that rule is genuinely an eligibility rejection. Do not create one row for every false yield/table condition. A term for a positive/net bucket gate should include the evaluated bucket value and exact branch reason, so a missing y mutation is distinguishable from an unevaluated branch.
- IDs and operation values are a proposal for the existing table, not source changes. This child did not inspect current emitted building rows or design a schema extension. Root must decide whether 179 active mutation sites plus selected derived intermediates fit sparse output limits; y029 is a reserved no-hook documentation ID.

## Formula-sensitive findings / remaining limits

- Current helper is much broader than “flat + instant + modifiers”: `iFlatYield` receives direct building rows, map/plot/resource/specialist/event/player/manager output; `iInstant` receives event-like one-offs and estimated recurring effects; `iModifier` receives building/policy/religion/event modifiers. Only positive final buckets are converted to score, but intra-bucket negative values can still alter/cancel a bucket.
- Rechecked 5.4.8 quirks that the city-production owner already flags: GreatWork local gate multiplies the global getter; existing-specialist synergy loops every yield inside each outer-eYield call; a new specialist's first-slot branch multiplies new count twice; YieldFromYield divides the current outer rate by the conversion field; Long Count is added twice. All are literal current source, not evidence of observed gameplay impact.
- No 5.4.8 effective DB rows/defaults, specific player/building values, helper execution traces, or score totals were available. A complete runtime reconstruction requires the root-scoped operands/results plus the current data/build profile; this report does not infer those values.
