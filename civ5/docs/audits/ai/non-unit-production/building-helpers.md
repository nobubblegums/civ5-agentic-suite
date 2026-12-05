# Building helper operation catalog — VP 5.4.8

**VERIFIED_IN_SOURCE**, `CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`, baseline commit `7307aefdf985a4f401a7996a896283557b896e2b`. Building valuation's recovered details are historical; city-production's 5.4.8 model is broad and does not supply these operations. No effective DB or runtime/build validation is claimed.

This is an execution catalog for future observational instrumentation. Each **term row** groups adjacent native score/local arithmetic sharing the same condition; preserve their written order, including integer intermediate divisions. The **control ledger** defines condition and loop IDs. A term's gate is the innermost listed gate; its parent chain is inherited recursively. Gates marked `else after` are reached only when the preceding if/else-if chain has failed; their optional test is then evaluated. `continue` and early returns are listed as control outcomes. Index variables and enum casts in the loop headers refer to native IDs, including shadowed indices. Names in expressions are source names. For compactness `B` = `pkBuildingInfo`, `P` = `kPlayer`, `C` = `pCity`, `R` = `pReligion`, `T` = `pEntry`. Scalar locals in the terms retain native names; pointer aliases and enum cast declarations are not score terms.

Emit Before / Operand / After for each actual assignment/update, plus loop key, helper invocation identity and source site; a grouped row denotes several ordered operations, not one aggregate. Before is the target before the native statement; Operand is its evaluated RHS or compound factor/divisor, including constituent native getter results where necessary; After is the native result. Initialization has no Before. Returns record their actual returned expression. Gate ledger is documentation for control reconstruction: emit actual outcomes only where needed to distinguish a skipped branch or early exit, and never emit declarations/aliases as scoring terms. Capture actual outputs of already-executed calls, including both calls where a predicate and body call the same getter; no extra calls, legality checks, rescoring, RNG, or changed short-circuit/order. All arithmetic is native C++ `int`; divisions truncate toward zero at each written point, `max`/`abs` are literal, and overflow is not silently converted to wider or saturating arithmetic.

**Leaf provenance and output contracts.** `B` getters are static `CvBuildingEntry` cached definitions: for example `VotesPerGPT`, `ExtraSpies`, and `FreeBuildingThisCity` are loaded from same-named `Buildings` fields (`CvBuildingClasses.cpp:780,866,874`); indexed getter tables have distinct loading rules and must retain their ID keys, not be assumed scalar columns. `T` in Religion is the individual enabled `CvBeliefEntry`: `GetBuildingClassHappiness` loads `Belief_BuildingClassHappiness.Happiness`, `GetBuildingClassYieldChange` loads `Belief_BuildingClassYieldChanges.YieldChange` (including additional loading/aggregation at `CvBeliefClasses.cpp:1585–1622`), and `GetYieldChangeAnySpecialist` loads `Belief_YieldChangeAnySpecialist` (`:1459,1502`). Other belief and building getters remain explicitly named cached-entry leaves; no effective row values asserted. `P`, `C`, traits, policies, religion-belief aggregate and AI managers are live native outputs; retain called getter, parameters, IDs, and actual integer/boolean/enum output, rather than reconstructing producer histories. Grand-strategy priority is its actual per-strategy integer; victory-focus queries are actual booleans. `IsTestCityStrategy_IsPuppetAndAnnexable(C)` is `C && C->IsPuppet() && !GET_PLAYER(C->getOwner()).GetPlayerTraits()->IsNoAnnexing()` (`:2872`). State religion can be pantheon; missing religion/object prevents the enclosed operations. Null city is accepted only in Grand Strategy; Religion can dereference city in its specialist condition.

**Local identities needed by gates.** `eReligion` is `P.GetReligions()->GetStateReligion()` in Religion and Policy, but `GetOwnedReligion()` in the Basic reformation branch; Policy's `eOwnedReligion` is `GetOwnedReligion()`. `pReligion` is `GetReligion(eReligion, player ID)` after the non-null state test. Grand Strategy loop resolves each entry's `GetType()` into `strGrandStrategyName`; `eUnitCombat` is the static type lookup `UNITCOMBAT_DIPLOMACY` with `true`; `eFreePromotion` and `eFreeTrainedPromotion` are B's `GetFreePromotion()` and `GetTrainedFreePromotion()`. Basic's `eGPConstructionEra` is the second element of the `(GreatPersonTypes, EraTypes)` key in each entry of B's `GetGreatPersonPointFromConstruction()` map; the term uses the entry's value. The `eFreeBuildingThisCity` enum is the civilization mapping of B's free-building class. Trait slot IDs come respectively from `CvTypes::getGREAT_WORK_SLOT_ART_ARTIFACT()`, `getGREAT_WORK_SLOT_LITERATURE()`, and `getGREAT_WORK_SLOT_MUSIC()`. Iteration aliases `eYield`, `yield`, `eSpecialist`, `eGP`, `eUnit`, `eBuilding2` are casts of the indicated loop indices, with definitions/entry null checks as in the gate ledger. Resolve and observe the actual outputs, not extra queries.

**Semantic landmarks.** Religion builds a per-belief subtotal, applies the Faith multiplier to the subtotal accumulated so far, adds each subtotal, then scales the result by the era/founding modifier. Grand Strategy builds five weighted buckets, independently applies every matching trait multiplier to their priority interests, scales each bucket, applies victory-focus/era reductions and adds culture without that reduction. Policy combines worker/trade/specialist, golden-age, great-person and espionage synergies and scales its return by era+1. Basic scores local utilities and free assets including the nested sanity return. Trait scores per-yield trait affinity, with conditional +/-50 effects and optional JFD sign inversion. Detailed gate/term rows below retain exceptions and exact order.

**Recursive free building.** At Basic `:5354–5366`, resolve the native civilization mapping and observe the existing `CheckBuildingBuildSanity(free, 30, plotStats, allExistingBuildings, true, true)` call: `bNoBestWonderCityCheck=true`, `bFreeBuilding=true`, default `bIgnoreSituational=false`. Associate a nested sanity invocation with its actual parent invocation/site and mapped building, retaining recursive depth and root scope only if a root already exists; same building identity alone is insufficient. Capture its actual return and add only if positive. Do not call again. Caller arithmetic belongs to 01-building-sanity and the yield helper to the yield catalog.

Current seven-table production telemetry at `f816cee1961bc440d855ec188abad5650c183ba3` does not preserve this decomposition. These are proposed sparse root-scoped observations, not existing coverage. `BLOCKS_IMPLEMENTATION`: none identified for observation of native operations; safe nested association needs invocation-scoped correlation.

## Religion

**Ordered terms and exits.** Parent gate chains are listed below.

- **r001** L4397; gate `rg001`; exit/control: `return 0`.
- **r002** L4402,4404; gate `-`; score/local: `int iReligionBonus = 0; int iModifier = max(2, (15 - P.GetCurrentEra()))`.
- **r003** L4406; gate `rg002`; score/local: `iModifier *= 2`.
- **r004** L4409; gate `rg003`; score/local: `iModifier *= 2`.
- **r005** L4412; gate `rg004`; score/local: `iModifier *= 2`.
- **r006** L4421; gate `rg006`; score/local: `const int iNumBeliefs = pkBeliefs->GetNumBeliefs()`.
- **r007** L4428; gate `rg008`; score/local: `int iTempBonus = 0`.
- **r008** L4431; gate `rg009`; score/local: `iTempBonus += (T->GetBuildingClassHappiness((int)B->GetBuildingClassType()))`.
- **r009** L4437; gate `rg011`; score/local: `iTempBonus += (T->GetGreatWorkYieldChange(B->GetGreatWorkSlotType()))`.
- **r010** L4449; gate `rg015`; score/local: `iTempBonus += (T->GetSpecialistYieldChange(B->GetSpecialistType(), eYield))`.
- **r011** L4453; gate `rg016`; score/local: `iTempBonus += (T->GetYieldChangeAnySpecialist(eYield))`.
- **r012** L4458; gate `rg017`; score/local: `iTempBonus += (T->GetBuildingClassYieldChange((int)B->GetBuildingClassType(), eYield))`.
- **r013** L4462; gate `rg018`; score/local: `iTempBonus *= max(1, (iModifier/2))`.
- **r014** L4467; gate `rg019`; score/local: `iTempBonus += T->GetWonderProductionModifier()`.
- **r015** L4470; gate `rg008`; score/local: `iReligionBonus += iTempBonus`.
- **r016** L4476; gate `-`; score/local: `iReligionBonus *= iModifier`.
- **r017** L4478; gate `-`; exit/control: `return iReligionBonus`.

**Control ledger** (documentation-only predicates/loop domains; inherit parent):

- `rg001` L4396, parent `-`: `if (pkBuildingInfo == NULL)`.
- `rg002` L4405, parent `-`: `if (P.GetPlayerTraits()->IsReligious())`.
- `rg003` L4408, parent `-`: `if (!P.GetReligions()->HasCreatedPantheon())`.
- `rg004` L4411, parent `-`: `if (P.GetReligions()->HasCreatedPantheon() && !P.GetReligions()->OwnsReligion(true) && GC.getGame().GetGameReligions()->GetNumReligionsStillToFound(true) > 0)`.
- `rg005` L4415, parent `-`: `if (eReligion != NO_RELIGION)`.
- `rg006` L4418, parent `rg005`: `if (pReligion)`.
- `rg007` L4422, parent `rg006`: `for (int iI = 0; iI < iNumBeliefs; iI++)`.
- `rg008` L4426, parent `rg007`: `if (pEntry && R->m_Beliefs.HasBelief(eBelief))`.
- `rg009` L4429, parent `rg008`: `if (T->GetBuildingClassHappiness((int)B->GetBuildingClassType()) > 0)`.
- `rg010` L4433, parent `rg008`: `if (B->GetGreatWorkSlotType() != NO_GREAT_WORK_SLOT)`.
- `rg011` L4435, parent `rg010`: `if (T->GetGreatWorkYieldChange(B->GetGreatWorkSlotType()) > 0)`.
- `rg012` L4440, parent `rg008`: `for (int iI = 0; iI < NUM_YIELD_TYPES; iI++)`.
- `rg013` L4443, parent `rg012`: `if (eYield != NO_YIELD)`.
- `rg014` L4445, parent `rg013`: `if (B->GetSpecialistType() != NO_SPECIALIST)`.
- `rg015` L4447, parent `rg014`: `if (T->GetSpecialistYieldChange(B->GetSpecialistType(), eYield) > 0)`.
- `rg016` L4451, parent `rg014`: `if (C->GetCityCitizens()->GetTotalSpecialistCount() <= 0 && T->GetYieldChangeAnySpecialist(eYield) > 0)`.
- `rg017` L4456, parent `rg013`: `if (T->GetBuildingClassYieldChange((int)B->GetBuildingClassType(), eYield) > 0)`.
- `rg018` L4461, parent `rg013`: `if (eYield == YIELD_FAITH)`.
- `rg019` L4465, parent `rg008`: `if (T->GetWonderProductionModifier() && isWorldWonderClass(kBuildingClassInfo))`.

17 ordered operation groups; 19 control gates.

## Grand strategy

**Ordered terms and exits.** Parent gate chains are listed below.

- **gs001** L4486; gate `gsg001`; exit/control: `return 0`.
- **gs002** L4492; gate `gsg002`; exit/control: `return 0`.
- **gs003** L4495; gate `-`; score/local: `int iValue = 0`.
- **gs004** L4500,4501,4502,4503,4504,4506,4507,4508,4509,4510; gate `-`; score/local: `int iDiploInterest = 0; int iConquestInterest = 0; int iScienceInterest = 0; int iCultureInterest = 0; int iTourismInterest = 0; int iDiploValue = 0; int iScienceValue = 0; int iConquestValue = 0; int iCultureValue = 0; int iTourismValue = 0`.
- **gs005** L4526; gate `gsg004`; score/local: `iConquestInterest += P.GetGrandStrategyAI()->GetGrandStrategyPriority(eGrandStrategy)`.
- **gs006** L4530,4531; gate `gsg005`; score/local: `iCultureInterest += P.GetGrandStrategyAI()->GetGrandStrategyPriority(eGrandStrategy) / 2; iTourismInterest += P.GetGrandStrategyAI()->GetGrandStrategyPriority(eGrandStrategy)`.
- **gs007** L4535; gate `gsg006`; score/local: `iDiploInterest += P.GetGrandStrategyAI()->GetGrandStrategyPriority(eGrandStrategy)`.
- **gs008** L4539; gate `gsg007`; score/local: `iScienceInterest += P.GetGrandStrategyAI()->GetGrandStrategyPriority(eGrandStrategy)`.
- **gs009** L4545,4546,4547,4548,4549; gate `gsg008`; score/local: `iConquestInterest *= 6; iDiploInterest *= 5; iTourismInterest *= 3; iCultureInterest *= 2; iScienceInterest *= 4`.
- **gs010** L4553,4554,4555,4556,4557; gate `gsg009`; score/local: `iConquestInterest *= 2; iDiploInterest *= 4; iTourismInterest *= 3; iCultureInterest *= 5; iScienceInterest *= 6`.
- **gs011** L4561,4562,4563,4564,4565; gate `gsg010`; score/local: `iConquestInterest *= 2; iDiploInterest *= 6; iTourismInterest *= 5; iCultureInterest *= 4; iScienceInterest *= 3`.
- **gs012** L4569,4570,4571,4572,4573; gate `gsg011`; score/local: `iConquestInterest *= 2; iDiploInterest *= 4; iTourismInterest *= 6; iCultureInterest *= 5; iScienceInterest *= 3`.
- **gs013** L4580; gate `gsg012`; score/local: `iDiploValue += 100`.
- **gs014** L4584; gate `gsg013`; score/local: `iDiploValue += B->GetSingleLeagueVotes() * 25`.
- **gs015** L4588; gate `gsg014`; score/local: `iDiploValue += (200 / B->GetExtraLeagueVotes())`.
- **gs016** L4592; gate `gsg015`; score/local: `iDiploValue += (B->GetMinorFriendshipChange() / 2)`.
- **gs017** L4597; gate `gsg016`; score/local: `iDiploValue += 25`.
- **gs018** L4601; gate `gsg017`; score/local: `iDiploValue += 25`.
- **gs019** L4605; gate `gsg018`; score/local: `iDiploValue += 25`.
- **gs020** L4609; gate `gsg019`; score/local: `iDiploValue += 25`.
- **gs021** L4613; gate `gsg020`; score/local: `iDiploValue += 25`.
- **gs022** L4617; gate `gsg021`; score/local: `iDiploValue += 25`.
- **gs023** L4624; gate `gsg023`; score/local: `iDiploValue += B->GetUnitCombatProductionModifier((int)eUnitCombat)`.
- **gs024** L4627; gate `gsg024`; score/local: `iDiploValue += C->getUnitCombatProductionModifier(eUnitCombat)`.
- **gs025** L4634; gate `gsg025`; score/local: `iConquestValue += (B->GetAirModifier() / 2)`.
- **gs026** L4639; gate `gsg026`; score/local: `iConquestValue += B->GetAirModifierGlobal() * ((P.getNumCities()+1) * 10)`.
- **gs027** L4645; gate `gsg028`; score/local: `iConquestValue += (B->GetHurryModifier((HurryTypes)ik) * -100)`.
- **gs028** L4648; gate `gsg029`; score/local: `iConquestValue += (B->GetHurryModifierLocal((HurryTypes)ik) * -50)`.
- **gs029** L4657; gate `gsg032`; score/local: `iConquestValue += 200`.
- **gs030** L4661; gate `gsg033`; score/local: `iConquestValue += 100`.
- **gs031** L4666; gate `gsg034`; score/local: `iConquestValue += 50`.
- **gs032** L4671; gate `gsg035`; score/local: `iConquestValue += B->GetFreeExperience()`.
- **gs033** L4675; gate `gsg036`; score/local: `iConquestValue += B->GetExperiencePerGoldenAge()`.
- **gs034** L4680; gate `gsg037`; score/local: `iConquestValue += 50`.
- **gs035** L4685; gate `gsg038`; score/local: `iConquestValue += 50`.
- **gs036** L4689; gate `gsg039`; score/local: `iConquestValue += B->GetGlobalFreeExperience()`.
- **gs037** L4693; gate `gsg040`; score/local: `iConquestValue += B->GetGreatGeneralRateModifier()`.
- **gs038** L4697; gate `gsg041`; score/local: `iConquestValue += 500`.
- **gs039** L4701; gate `gsg042`; score/local: `iConquestValue += (B->GetUnitUpgradeCostMod() * -1)`.
- **gs040** L4705; gate `gsg043`; score/local: `iConquestValue += B->GetMilitaryProductionModifier()`.
- **gs041** L4709; gate `gsg044`; score/local: `iConquestValue += B->GetGlobalMilitaryProductionModPerMajorWar() * P.getNumCities() * max(1, P.GetMilitaryAI()->GetNumberCivsAtWarWith(false))`.
- **gs042** L4715; gate `gsg045`; score/local: `iScienceValue += B->GetGlobalSpaceProductionModifier()`.
- **gs043** L4719; gate `gsg046`; score/local: `iScienceValue += B->GetGreatScientistBeakerModifier()`.
- **gs044** L4723; gate `gsg047`; score/local: `iScienceValue += B->GetSpaceProductionModifier()`.
- **gs045** L4727; gate `gsg048`; score/local: `iScienceValue += B->GetMedianTechPercentChange()`.
- **gs046** L4732; gate `gsg049`; score/local: `iTourismValue += (B->GetEventTourism() * 10)`.
- **gs047** L4736; gate `gsg050`; score/local: `iTourismValue += 50`.
- **gs048** L4739; gate `gsg051`; score/local: `iCultureValue += 100`.
- **gs049** L4744; gate `gsg052`; score/local: `iCultureValue += P.GetNumPolicies() * P.getNumCities() * 5`.
- **gs050** L4748; gate `gsg053`; score/local: `iTourismValue += (B->GetGreatWorkCount() * 5)`.
- **gs051** L4750; gate `gsg054`; score/local: `iTourismValue += (B->GetGreatWorkCount() * 5)`.
- **gs052** L4755; gate `gsg055`; score/local: `iTourismValue += B->GetGreatWorksTourismModifier()`.
- **gs053** L4759; gate `gsg056`; score/local: `iTourismValue += B->GetLandmarksTourismPercent()`.
- **gs054** L4763; gate `gsg057`; score/local: `iTourismValue += B->GetGreatWorksTourismModifierGlobal() * P.getNumCities()`.
- **gs055** L4767; gate `gsg058`; score/local: `iTourismValue += (B->GetLandTourismEnd() * 10)`.
- **gs056** L4771; gate `gsg059`; score/local: `iTourismValue += (B->GetSeaTourismEnd() * 10)`.
- **gs057** L4775; gate `gsg060`; score/local: `iTourismValue += B->GetLandmarksTourismPercentGlobal() * P.getNumCities()`.
- **gs058** L4779,4781; gate `gsg061`; score/local: `int iTest = C->getYieldRateTimes100(YIELD_CULTURE) / 100; iTourismValue += (iTest / max(1, (B->GetLandmarksTourismPercent() + B->GetLandmarksTourismPercentGlobal())))`.
- **gs059** L4785,4788; gate `gsg062`; score/local: `int iWorks = max(3, C->GetCityCulture()->GetNumGreatWorkSlots()); iTourismValue += (iWorks * (B->GetGreatWorksTourismModifier() + B->GetGreatWorksTourismModifierGlobal()))`.
- **gs060** L4793,4794,4796,4797,4799,4800,4802,4803,4805,4806,4808; gate `-`; score/local: `iConquestValue *= (100 + (iConquestInterest / 10)); iConquestValue /= 100; iCultureValue *= (100 + (iCultureInterest / 10)); iCultureValue /= 100; iTourismValue *= (100 + (iTourismInterest / 10)); iTourismValue /= 100; iDiploValue *= (100 + (iDiploInterest / 10)); iDiploValue /= 100; iScienceValue *= (100 + (iScienceInterest / 10)); iScienceValue /= 100; int iEra = P.GetCurrentEra() + 1`.
- **gs061** L4812; gate `gsg063`; score/local: `iValue += iTourismValue`.
- **gs062** L4816; gate `gsg064`; score/local: `iValue += (iTourismValue / iEra)`.
- **gs063** L4820; gate `gsg065`; score/local: `iValue += iDiploValue`.
- **gs064** L4824; gate `gsg066`; score/local: `iValue += (iDiploValue / iEra)`.
- **gs065** L4828; gate `gsg067`; score/local: `iValue += iScienceValue`.
- **gs066** L4832; gate `gsg068`; score/local: `iValue += (iScienceValue / iEra)`.
- **gs067** L4837; gate `gsg069`; score/local: `iValue += iConquestValue`.
- **gs068** L4841; gate `gsg070`; score/local: `iValue += (iConquestValue / iEra)`.
- **gs069** L4844; gate `-`; score/local: `iValue += iCultureValue`.
- **gs070** L4846; gate `-`; exit/control: `return iValue`.

**Control ledger** (documentation-only predicates/loop domains; inherit parent):

- `gsg001` L4485, parent `-`: `if (pkBuildingInfo == NULL)`.
- `gsg002` L4491, parent `-`: `if (CityStrategyAIHelpers::IsTestCityStrategy_IsPuppetAndAnnexable(pCity))`.
- `gsg003` L4518, parent `-`: `for (iGrandStrategiesLoop = 0; iGrandStrategiesLoop < GC.GetGameAIGrandStrategies()->GetNumAIGrandStrategies(); iGrandStrategiesLoop++)`.
- `gsg004` L4524, parent `gsg003`: `if (strGrandStrategyName == "AIGRANDSTRATEGY_CONQUEST")`.
- `gsg005` L4528, parent `gsg003`: `else after gsg004; test if (strGrandStrategyName == "AIGRANDSTRATEGY_CULTURE")`.
- `gsg006` L4533, parent `gsg003`: `else after gsg005; test if (strGrandStrategyName == "AIGRANDSTRATEGY_UNITED_NATIONS")`.
- `gsg007` L4537, parent `gsg003`: `else after gsg006; test if (strGrandStrategyName == "AIGRANDSTRATEGY_SPACESHIP")`.
- `gsg008` L4543, parent `-`: `if (P.GetPlayerTraits()->IsExpansionist() || P.GetPlayerTraits()->IsWarmonger())`.
- `gsg009` L4551, parent `-`: `if (P.GetPlayerTraits()->IsNerd())`.
- `gsg010` L4559, parent `-`: `if (P.GetPlayerTraits()->IsDiplomat() || P.GetPlayerTraits()->IsSmaller())`.
- `gsg011` L4567, parent `-`: `if (P.GetPlayerTraits()->IsTourism() || P.GetPlayerTraits()->IsReligious())`.
- `gsg012` L4578, parent `-`: `if(B->GetVotesPerGPT() > 0)`.
- `gsg013` L4582, parent `-`: `if (B->GetSingleLeagueVotes() > 0)`.
- `gsg014` L4586, parent `-`: `if (B->GetExtraLeagueVotes() > 0)`.
- `gsg015` L4590, parent `-`: `if(B->GetMinorFriendshipChange() > 0)`.
- `gsg016` L4595, parent `-`: `if(B->GetCapitalsToVotes() > 0)`.
- `gsg017` L4599, parent `-`: `if(B->GetRAToVotes() > 0)`.
- `gsg018` L4603, parent `-`: `if(B->GetDoFToVotes() > 0)`.
- `gsg019` L4607, parent `-`: `if(B->GetFaithToVotes() > 0)`.
- `gsg020` L4611, parent `-`: `if(B->GetDPToVotes() > 0)`.
- `gsg021` L4615, parent `-`: `if(B->GetGPExpendInfluence() > 0)`.
- `gsg022` L4620, parent `-`: `if(eUnitCombat != NO_UNITCOMBAT)`.
- `gsg023` L4622, parent `gsg022`: `if(B->GetUnitCombatProductionModifier((int)eUnitCombat) > 0)`.
- `gsg024` L4625, parent `gsg023`: `if (pCity != NULL)`.
- `gsg025` L4632, parent `-`: `if(B->GetAirModifier() > 0)`.
- `gsg026` L4637, parent `-`: `if (B->GetAirModifierGlobal() > 0)`.
- `gsg027` L4642, parent `-`: `for (int ik = 0; ik < GC.getNumHurryInfos(); ik++)`.
- `gsg028` L4644, parent `gsg027`: `if (B->GetHurryModifier((HurryTypes)ik) <= 0)`.
- `gsg029` L4647, parent `gsg027`: `if (B->GetHurryModifierLocal((HurryTypes)ik) <= 0)`.
- `gsg030` L4651, parent `-`: `if(B->GetAlwaysHeal() > 0)`.
- `gsg031` L4653, parent `gsg030`: `if (pCity != NULL)`.
- `gsg032` L4655, parent `gsg031`: `if (C->isBorderCity())`.
- `gsg033` L4659, parent `gsg031`: `else after gsg032`.
- `gsg034` L4664, parent `gsg030`: `else after gsg031`.
- `gsg035` L4669, parent `-`: `if(B->GetFreeExperience() > 0)`.
- `gsg036` L4673, parent `-`: `if(B->GetExperiencePerGoldenAge() > 0)`.
- `gsg037` L4678, parent `-`: `if(eFreePromotion != NO_PROMOTION)`.
- `gsg038` L4683, parent `-`: `if(eFreeTrainedPromotion != NO_PROMOTION)`.
- `gsg039` L4687, parent `-`: `if(B->GetGlobalFreeExperience() > 0)`.
- `gsg040` L4691, parent `-`: `if(B->GetGreatGeneralRateModifier() > 0)`.
- `gsg041` L4695, parent `-`: `if(B->GetInstantMilitaryIncrease() > 0)`.
- `gsg042` L4699, parent `-`: `if(B->GetUnitUpgradeCostMod() != 0)`.
- `gsg043` L4703, parent `-`: `if (B->GetMilitaryProductionModifier() > 0)`.
- `gsg044` L4707, parent `-`: `if (B->GetGlobalMilitaryProductionModPerMajorWar() > 0)`.
- `gsg045` L4713, parent `-`: `if(B->GetGlobalSpaceProductionModifier() > 0)`.
- `gsg046` L4717, parent `-`: `if(B->GetGreatScientistBeakerModifier() > 0)`.
- `gsg047` L4721, parent `-`: `if(B->GetSpaceProductionModifier() > 0)`.
- `gsg048` L4725, parent `-`: `if(B->GetMedianTechPercentChange() > 0)`.
- `gsg049` L4730, parent `-`: `if(B->GetEventTourism() > 0)`.
- `gsg050` L4734, parent `-`: `if(B->GetFreeGreatWork() > 0)`.
- `gsg051` L4737, parent `gsg050`: `if (P.GetPlayerTraits()->IsGreatWorkWLTKD())`.
- `gsg052` L4742, parent `-`: `if(B->GetFreePolicies() > 0)`.
- `gsg053` L4746, parent `-`: `if(B->GetGreatWorkCount() > 0)`.
- `gsg054` L4749, parent `gsg053`: `if (pCity != NULL && C->GetCityCulture()->GetNumGreatWorkSlots() <= B->GetGreatWorkCount())`.
- `gsg055` L4753, parent `-`: `if (B->GetGreatWorksTourismModifier() > 0)`.
- `gsg056` L4757, parent `-`: `if (B->GetLandmarksTourismPercent() > 0)`.
- `gsg057` L4761, parent `-`: `if (B->GetGreatWorksTourismModifierGlobal() > 0)`.
- `gsg058` L4765, parent `-`: `if (B->GetLandTourismEnd() > 0)`.
- `gsg059` L4769, parent `-`: `if (B->GetSeaTourismEnd() > 0)`.
- `gsg060` L4773, parent `-`: `if (B->GetLandmarksTourismPercentGlobal() > 0)`.
- `gsg061` L4777, parent `-`: `if (pCity != NULL && (B->GetLandmarksTourismPercent() > 0 || B->GetLandmarksTourismPercentGlobal() > 0))`.
- `gsg062` L4783, parent `-`: `if (pCity != NULL && (B->GetGreatWorksTourismModifier() > 0 || B->GetGreatWorksTourismModifierGlobal() > 0))`.
- `gsg063` L4810, parent `-`: `if (P.GetDiplomacyAI()->IsGoingForCultureVictory() || P.GetDiplomacyAI()->IsCloseToCultureVictory())`.
- `gsg064` L4814, parent `-`: `else after gsg063`.
- `gsg065` L4818, parent `-`: `if (P.GetDiplomacyAI()->IsGoingForDiploVictory() || P.GetDiplomacyAI()->IsCloseToDiploVictory())`.
- `gsg066` L4822, parent `-`: `else after gsg065`.
- `gsg067` L4826, parent `-`: `if (P.GetDiplomacyAI()->IsGoingForSpaceshipVictory() || P.GetDiplomacyAI()->IsCloseToSpaceshipVictory())`.
- `gsg068` L4830, parent `-`: `else after gsg067`.
- `gsg069` L4835, parent `-`: `if (P.GetDiplomacyAI()->IsGoingForWorldConquest() || P.GetDiplomacyAI()->IsCloseToWorldConquest())`.
- `gsg070` L4839, parent `-`: `else after gsg069`.

70 ordered operation groups; 70 control gates.

## Policy

**Ordered terms and exits.** Parent gate chains are listed below.

- **pol001** L4854; gate `polg001`; exit/control: `return 0`.
- **pol002** L4857; gate `polg002`; exit/control: `return 0`.
- **pol003** L4861; gate `-`; score/local: `int iValue = 0`.
- **pol004** L4866; gate `polg003`; score/local: `iValue += P.getWorkerSpeedModifier() + B->GetWorkerSpeedModifier()`.
- **pol005** L4871; gate `polg004`; score/local: `iValue += 2 * abs((P.GetPlotCultureCostModifier() + B->GetPlotCultureCostModifier()))`.
- **pol006** L4875; gate `polg005`; score/local: `iValue += 2 * abs((P.GetPlotGoldCostMod() + B->GetPlotBuyCostModifier()))`.
- **pol007** L4879; gate `polg006`; score/local: `iValue += ((B->GetNumTradeRouteBonus() + P.GetTrade()->GetNumTradeRoutesPossible()) * 5)`.
- **pol008** L4883; gate `polg007`; score/local: `iValue += ((B->GetResourceDiversityModifier() + P.GetTrade()->GetNumTradeRoutesPossible()) * 5)`.
- **pol009** L4887; gate `polg008`; score/local: `iValue += (B->GetNoUnhappfromXSpecialists() + C->GetCityCitizens()->GetSpecialistSlotsTotal())`.
- **pol010** L4891; gate `polg009`; score/local: `iValue += (B->GetNoUnhappfromXSpecialistsGlobal() + (C->GetCityCitizens()->GetSpecialistSlotsTotal()))`.
- **pol011** L4896; gate `polg010`; score/local: `iValue += (-10 * ((P.GetPolicyCostBuildingModifier() + B->GetPolicyCostModifier())))`.
- **pol012** L4900; gate `polg011`; score/local: `iValue += (P.getGoldenAgeModifier(false) + P.GetGoldenAgeTourism() + B->GetGoldenAgeModifier())`.
- **pol013** L4904; gate `polg012`; score/local: `iValue += 25`.
- **pol014** L4912; gate `polg014`; score/local: `iValue += P.GetPlayerTraits()->GetGoldenAgeGreatPersonRateModifier(eGP)`.
- **pol015** L4918; gate `polg015`; score/local: `iValue += 25`.
- **pol016** L4924; gate `polg016`; score/local: `iValue += P.GetPlayerTraits()->GetGoldenAgeCombatModifier()`.
- **pol017** L4928; gate `polg017`; score/local: `iValue += P.GetPlayerTraits()->GetGoldenAgeTourismModifier()`.
- **pol018** L4944; gate `polg022`; exit/control: `continue`.
- **pol019** L4948,4949; gate `polg023`; score/local: `iValue += R->m_Beliefs.GetGoldenAgeGreatPersonRateModifier(eGP, P.GetID(), pCity); iValue += P.GetPlayerTraits()->GetWLTKDGPImprovementModifier() * 10`.
- **pol020** L4958; gate `polg025`; exit/control: `continue`.
- **pol021** L4962; gate `polg026`; score/local: `iValue += R->m_Beliefs.GetYieldBonusGoldenAge(yield, P.GetID(), pCity, true)`.
- **pol022** L4970,4972; gate `polg027`; score/local: `iValue += C->getTotalGreatPeopleRateModifier() + P.getGreatPeopleRateModifier() + (P.GetGreatPersonExpendGold() / 10) + B->GetGlobalGreatPeopleRateModifier() + B->GetGreatPeopleRateModifier(); iValue += B->GetGreatPeopleRateChange() * 50`.
- **pol023** L4976,4977; gate `polg028`; score/local: `iValue += 100; iValue += P.GetPlayerTraits()->GetWLTKDGPImprovementModifier() * 10`.
- **pol024** L4984; gate `polg030`; exit/control: `continue`.
- **pol025** L4990; gate `polg032`; exit/control: `continue`.
- **pol026** L4994; gate `polg033`; score/local: `iValue += (P.getGreatPersonExpendedYield(eGP, yield) / 5)`.
- **pol027** L5007; gate `polg036`; score/local: `iValue += (R->m_Beliefs.GetGreatPersonExpendedFaith(P.GetID(), pCity) / 5)`.
- **pol028** L5013; gate `polg038`; exit/control: `continue`.
- **pol029** L5020; gate `polg040`; exit/control: `continue`.
- **pol030** L5024; gate `polg041`; score/local: `iValue += (R->m_Beliefs.GetGreatPersonExpendedYield(eGP, yield, P.GetID(), pCity, true) / 5)`.
- **pol031** L5036; gate `polg043`; exit/control: `continue`.
- **pol032** L5042; gate `polg045`; score/local: `iValue += 5 * B->GetYieldFromGoldenAgeStart(eYield)`.
- **pol033** L5050; gate `polg047`; score/local: `iValue += 10 * B->GetYieldChangePerGoldenAge(eYield)`.
- **pol034** L5054; gate `-`; score/local: `int iProductionBonus = P.GetPlayerPolicies()->GetBuildingClassProductionModifier(B->GetBuildingClassType())`.
- **pol035** L5057; gate `polg048`; score/local: `iValue += iProductionBonus`.
- **pol036** L5059; gate `-`; score/local: `int iHappinessBonus = P.GetPlayerPolicies()->GetBuildingClassHappinessModifier(B->GetBuildingClassType())`.
- **pol037** L5062; gate `polg049`; score/local: `iValue += 5 * P.getNumCities()`.
- **pol038** L5071,5074,5075,5077; gate `polg050`; score/local: `int iModifier = 100; iModifier += B->GetGlobalEspionageModifier() * -20; iModifier += B->GetGlobalSpySecurityModifier() * 30; iModifier += (B->GetSpyRankChange() + B->GetInstantSpyRankChange()) * 20`.
- **pol039** L5081; gate `polg051`; score/local: `iModifier += P.GetPlayerPolicies()->GetNumericModifier(POLICYMOD_STEAL_TECH_FASTER_MODIFIER)`.
- **pol040** L5088; gate `polg052`; score/local: `iModifier += P.GetPlayerPolicies()->GetNumericModifier(POLICYMOD_RIGGING_ELECTION_MODIFIER)`.
- **pol041** L5092; gate `polg053`; score/local: `iModifier += P.GetPlayerPolicies()->GetNumericModifier(POLICYMOD_RIG_ELECTION_INFLUENCE_MODIFIER)`.
- **pol042** L5097; gate `polg054`; score/local: `iModifier += P.GetPlayerPolicies()->GetNumericModifier(POLICYMOD_PASSIVE_ESPIONAGE_MODIFIER)`.
- **pol043** L5107; gate `polg057`; score/local: `iModifier += /*40*/ R->m_Beliefs.GetSpyPressure(P.GetID(), pCity) * 5`.
- **pol044** L5111; gate `polg058`; score/local: `iModifier += /*40*/ R->m_Beliefs.GetSpyPressureErosion(P.GetID(), pCity) * 10`.
- **pol045** L5115; gate `polg059`; score/local: `iModifier += /*80*/ R->m_Beliefs.GetEspionageNetworkPoints(P.GetID(), pCity) * 10`.
- **pol046** L5124; gate `polg061`; exit/control: `continue`.
- **pol047** L5128; gate `polg062`; score/local: `iModifier += P.getYieldModifierFromActiveSpies(yield) * 10`.
- **pol048** L5132; gate `polg050`; score/local: `int iSpiesBaseTimes100 = 0`.
- **pol049** L5137; gate `polg063`; score/local: `iSpiesBaseTimes100 += (P.GetEspionage()->GetNumSpies() * GC.getGame().GetSpyThreshold()) + (B->GetExtraSpies() * GD_INT_GET(ESPIONAGE_SPY_POINT_UNIT))`.
- **pol050** L5142; gate `polg064`; score/local: `iSpiesBaseTimes100 += (B->GetExtraSpies() * GD_INT_GET(ESPIONAGE_SPY_POINT_UNIT))`.
- **pol051** L5145; gate `polg050`; score/local: `iValue += (100 * iSpiesBaseTimes100 / GC.getGame().GetSpyThreshold()) * iModifier / 100`.
- **pol052** L5148; gate `-`; exit/control: `return iValue * (P.GetCurrentEra()+1)`.

**Control ledger** (documentation-only predicates/loop domains; inherit parent):

- `polg001` L4853, parent `-`: `if(pkBuildingInfo == NULL)`.
- `polg002` L4856, parent `-`: `if(pCity == NULL)`.
- `polg003` L4864, parent `-`: `if(B->GetWorkerSpeedModifier() > 0)`.
- `polg004` L4869, parent `-`: `if(B->GetPlotCultureCostModifier() < 0)`.
- `polg005` L4873, parent `-`: `if(B->GetPlotBuyCostModifier() < 0)`.
- `polg006` L4877, parent `-`: `if(B->GetNumTradeRouteBonus())`.
- `polg007` L4881, parent `-`: `if (B->GetResourceDiversityModifier())`.
- `polg008` L4885, parent `-`: `if (B->GetNoUnhappfromXSpecialists())`.
- `polg009` L4889, parent `-`: `if (B->GetNoUnhappfromXSpecialistsGlobal())`.
- `polg010` L4894, parent `-`: `if(B->GetPolicyCostModifier() <= 0)`.
- `polg011` L4898, parent `-`: `if(B->GetGoldenAgeModifier() > 0 || B->IsGoldenAge())`.
- `polg012` L4902, parent `polg011`: `if (P.GetPlayerTraits()->IsGreatWorkWLTKD())`.
- `polg013` L4907, parent `polg011`: `for (int iJ = 0; iJ < GC.getNumGreatPersonInfos(); iJ++)`.
- `polg014` L4910, parent `polg013`: `if (P.GetPlayerTraits()->GetGoldenAgeGreatPersonRateModifier(eGP) > 0)`.
- `polg015` L4913, parent `polg014`: `if ((iJ == GC.getInfoTypeForString("GREATPERSON_WRITER") || iJ == GC.getInfoTypeForString("GREATPERSON_ARTIST") || iJ == GC.getInfoTypeForString("GREATPERSON_MUSICIAN")) && P.GetPlayerTraits()->IsGreatWorkWLTKD())`.
- `polg016` L4922, parent `polg011`: `if(P.GetPlayerTraits()->GetGoldenAgeCombatModifier() > 0)`.
- `polg017` L4926, parent `polg011`: `if(P.GetPlayerTraits()->GetGoldenAgeTourismModifier() > 0)`.
- `polg018` L4932, parent `polg011`: `if (eReligion != NO_RELIGION)`.
- `polg019` L4935, parent `polg018`: `if (pReligion)`.
- `polg020` L4938, parent `polg019`: `if (eOwnedReligion != NO_RELIGION && C->GetCityReligions()->IsHolyCityForReligion(eOwnedReligion))`.
- `polg021` L4940, parent `polg020`: `for(int iJ = 0; iJ < GC.getNumGreatPersonInfos(); iJ++)`.
- `polg022` L4943, parent `polg021`: `if(eGP == NO_GREATPERSON)`.
- `polg023` L4946, parent `polg021`: `if (R->m_Beliefs.GetGoldenAgeGreatPersonRateModifier(eGP, P.GetID(), pCity) > 0)`.
- `polg024` L4953, parent `polg019`: `for(uint ui = 0; ui < NUM_YIELD_TYPES; ui++)`.
- `polg025` L4957, parent `polg024`: `if(yield == NO_YIELD)`.
- `polg026` L4960, parent `polg024`: `if (R->m_Beliefs.GetYieldBonusGoldenAge(yield, P.GetID(), pCity, true) > 0)`.
- `polg027` L4968, parent `-`: `if(B->GetFreeGreatPeople() > 0 || B->GetGreatPeopleRateChange() > 0 || B->GetGlobalGreatPeopleRateModifier() > 0 || B->GetGreatPeopleRateModifier() > 0)`.
- `polg028` L4974, parent `polg027`: `if (P.GetPlayerTraits()->IsGPWLTKD() || P.GetPlayerTraits()->IsGreatWorkWLTKD())`.
- `polg029` L4979, parent `polg027`: `for(uint ui = 0; ui < NUM_YIELD_TYPES; ui++)`.
- `polg030` L4983, parent `polg029`: `if(yield == NO_YIELD)`.
- `polg031` L4986, parent `polg029`: `for(int iJ = 0; iJ < GC.getNumGreatPersonInfos(); iJ++)`.
- `polg032` L4989, parent `polg031`: `if(eGP == NO_GREATPERSON)`.
- `polg033` L4992, parent `polg031`: `if(P.getGreatPersonExpendedYield(eGP, yield) > 0)`.
- `polg034` L5000, parent `polg027`: `if (eReligion != NO_RELIGION)`.
- `polg035` L5003, parent `polg034`: `if (pReligion)`.
- `polg036` L5005, parent `polg035`: `if (R->m_Beliefs.GetGreatPersonExpendedFaith(P.GetID(), pCity) > 0)`.
- `polg037` L5009, parent `polg035`: `for(int iJ = 0; iJ < GC.getNumGreatPersonInfos(); iJ++)`.
- `polg038` L5012, parent `polg037`: `if(eGP == NO_GREATPERSON)`.
- `polg039` L5015, parent `polg037`: `for(uint ui = 0; ui < NUM_YIELD_TYPES; ui++)`.
- `polg040` L5019, parent `polg039`: `if(yield == NO_YIELD)`.
- `polg041` L5022, parent `polg039`: `if (R->m_Beliefs.GetGreatPersonExpendedYield(eGP, yield, P.GetID(), pCity, true) > 0)`.
- `polg042` L5031, parent `-`: `for (uint uiYield = 0; uiYield < NUM_YIELD_TYPES; uiYield++)`.
- `polg043` L5035, parent `polg042`: `if (eYield == NO_YIELD)`.
- `polg044` L5038, parent `polg042`: `if (B->GetYieldFromGoldenAgeStart(eYield) > 0)`.
- `polg045` L5040, parent `polg044`: `if (C->GetPlayer()->GetPlayerTraits()->GetGoldenAgeFromVictory())`.
- `polg046` L5046, parent `polg042`: `if (B->GetYieldChangePerGoldenAge(eYield) > 0)`.
- `polg047` L5048, parent `polg046`: `if (C->GetPlayer()->GetPlayerTraits()->GetGoldenAgeFromVictory())`.
- `polg048` L5055, parent `-`: `if(iProductionBonus > 0)`.
- `polg049` L5060, parent `-`: `if(iHappinessBonus > 0)`.
- `polg050` L5066, parent `-`: `if (B->GetExtraSpies() > 0 || B->GetGlobalEspionageModifier() != 0 || B->GetGlobalSpySecurityModifier() != 0  || B->GetSpyRankChange() > 0 || B->GetInstantSpyRankChange() > 0)`.
- `polg051` L5079, parent `polg050`: `if (P.GetPlayerPolicies()->GetNumericModifier(POLICYMOD_STEAL_TECH_FASTER_MODIFIER) != 0)`.
- `polg052` L5086, parent `polg050`: `if (P.GetPlayerPolicies()->GetNumericModifier(POLICYMOD_RIGGING_ELECTION_MODIFIER) != 0)`.
- `polg053` L5090, parent `polg050`: `if (P.GetPlayerPolicies()->GetNumericModifier(POLICYMOD_RIG_ELECTION_INFLUENCE_MODIFIER) != 0)`.
- `polg054` L5095, parent `polg050`: `if (P.GetPlayerPolicies()->GetNumericModifier(POLICYMOD_PASSIVE_ESPIONAGE_MODIFIER) != 0)`.
- `polg055` L5100, parent `polg050`: `if (eReligion != NO_RELIGION)`.
- `polg056` L5103, parent `polg055`: `if (pReligion)`.
- `polg057` L5105, parent `polg056`: `if (R->m_Beliefs.GetSpyPressure(P.GetID(), pCity) != 0)`.
- `polg058` L5109, parent `polg056`: `if (R->m_Beliefs.GetSpyPressureErosion(P.GetID(), pCity) != 0)`.
- `polg059` L5113, parent `polg056`: `if (R->m_Beliefs.GetEspionageNetworkPoints(P.GetID(), pCity) != 0)`.
- `polg060` L5119, parent `polg050`: `for (uint ui = 0; ui < NUM_YIELD_TYPES; ui++)`.
- `polg061` L5123, parent `polg060`: `if (yield == NO_YIELD)`.
- `polg062` L5126, parent `polg060`: `if (P.getYieldModifierFromActiveSpies(yield) > 0)`.
- `polg063` L5134, parent `polg050`: `if (B->GetGlobalEspionageModifier() != 0 || B->GetGlobalSpySecurityModifier() != 0  || B->GetSpyRankChange() > 0 || B->GetInstantSpyRankChange() > 0)`.
- `polg064` L5140, parent `polg050`: `else after polg063; test if (B->GetExtraSpies() > 0)`.

52 ordered operation groups; 64 control gates.

## Basic

**Ordered terms and exits.** Parent gate chains are listed below.

- **bs001** L5156; gate `bsg001`; exit/control: `return 0`.
- **bs002** L5159; gate `bsg002`; exit/control: `return 0`.
- **bs003** L5163; gate `-`; score/local: `int iValue = 0`.
- **bs004** L5168,5169,5170; gate `bsg003`; score/local: `int iNumWorks = max(1, C->GetCityBuildings()->GetNumGreatWorks()); iValue += (B->GetNumThemingBonuses()); iValue += (B->GetGreatWorkCount() * iNumWorks * 2)`.
- **bs005** L5175; gate `bsg005`; score/local: `iValue += P.GetPlayerTraits()->GetCapitalThemingBonusModifier()`.
- **bs006** L5179; gate `bsg006`; score/local: `iValue -= P.GetPlayerTraits()->GetCapitalThemingBonusModifier()`.
- **bs007** L5187; gate `bsg008`; exit/control: `continue`.
- **bs008** L5191; gate `bsg009`; score/local: `iValue += P.getYieldModifierFromGreatWorks(yield)`.
- **bs009** L5197; gate `bsg010`; score/local: `iValue += (B->GetBuildingProductionModifier() + C->getPopulation()) * 5`.
- **bs010** L5206; gate `bsg012`; score/local: `int iNumWorkers = C->GetCityCitizens()->GetSpecialistSlots(eSpecialist)`.
- **bs011** L5208; gate `bsg013`; exit/control: `continue`.
- **bs012** L5210,5212; gate `bsg012`; score/local: `iValue += (B->GetSpecificGreatPersonRateModifier(iSpecialistLoop) * iNumWorkers); iValue += C->GetPlayer()->GetPlayerTraits()->GetWLTKDGPImprovementModifier() * 5`.
- **bs013** L5225; gate `bsg016`; score/local: `iValue += (it->second) * (GC.getNumEraInfos() - eGPConstructionEra)`.
- **bs014** L5231; gate `bsg017`; score/local: `iValue += (B->GetPopulationChange() + C->getPopulation()) * 10`.
- **bs015** L5236; gate `bsg018`; score/local: `iValue += (B->GetPopulationChange() + P.getTotalPopulation()) * 5`.
- **bs016** L5247; gate `bsg021`; score/local: `iValue += 100`.
- **bs017** L5253; gate `bsg022`; score/local: `iValue += (25 + C->getPopulation()) * 5`.
- **bs018** L5258; gate `bsg023`; score/local: `iValue += B->GetFoodKept() * C->getPopulation()`.
- **bs019** L5263; gate `bsg024`; score/local: `iValue += 10 * C->getPopulation()`.
- **bs020** L5267; gate `bsg025`; score/local: `iValue += (-2) * C->getYieldRateTimes100(YIELD_FOOD)`.
- **bs021** L5272,5273; gate `bsg026`; score/local: `iValue += 10 * C->getPopulation(); int iNewTotalMinimum = C->GetMinimumFood() + B->GetMinimumFood()`.
- **bs022** L5276; gate `bsg027`; score/local: `int iAlreadyCannotStarve = C->IsNoStarvationNonSpecialist(); // heuristic: halve the value if already non-specialists dont count iValue += (-2 + iAlreadyCannotStarve) * (C->getYieldRateTimes100(YIELD_FOOD) - iNewTotalMinimum)`.
- **bs023** L5283; gate `bsg028`; score/local: `iValue += 10 * C->getPopulation()`.
- **bs024** L5287; gate `bsg029`; score/local: `iValue += 25 * C->getPopulation()`.
- **bs025** L5291; gate `bsg030`; score/local: `iValue += 10 * C->getPopulation()`.
- **bs026** L5295; gate `bsg031`; score/local: `iValue += 25 * C->getPopulation()`.
- **bs027** L5301; gate `bsg032`; score/local: `iValue += (100 + (GC.getNumTechInfos() - GET_TEAM(P.getTeam()).GetTeamTechs()->GetNumTechsKnown()))`.
- **bs028** L5309; gate `bsg034`; score/local: `int iNumUnits = B->GetNumFreeUnits(iUnitLoop)`.
- **bs029** L5314; gate `bsg036`; score/local: `iValue += (100 * iNumUnits)`.
- **bs030** L5318; gate `bsg037`; score/local: `iValue += (50 * iNumUnits)`.
- **bs031** L5322; gate `bsg038`; score/local: `iValue += (10 * iNumUnits)`.
- **bs032** L5331; gate `bsg040`; score/local: `iValue += P.GetPlayerTraits()->GetCapitalBuildingDiscount(eBuilding)`.
- **bs033** L5336; gate `bsg041`; score/local: `iValue += P.GetPlayerTraits()->GetCapitalBuildingModifier()`.
- **bs034** L5342; gate `bsg043`; score/local: `iValue += 250 * B->GetXBuiltTriggersIdeologyChoice()`.
- **bs035** L5347; gate `bsg044`; score/local: `iValue += B->GetCityConnectionTradeRouteModifier() * P.getNumCities()`.
- **bs036** L5351; gate `bsg045`; score/local: `iValue += (P.getNumCities() * 5)`.
- **bs037** L5361; gate `bsg047`; score/local: `int iFreeValue = C->GetCityStrategyAI()->GetBuildingProductionAI()->CheckBuildingBuildSanity(eFreeBuildingThisCity, 30, plotStats, allExistingBuildings, true, true)`.
- **bs038** L5364; gate `bsg048`; score/local: `iValue += iFreeValue`.
- **bs039** L5371; gate `bsg049`; score/local: `iValue += P.GetPlayerTraits()->GetWonderProductionToBuildingDiscount(eBuilding)`.
- **bs040** L5375,5377; gate `bsg050`; score/local: `int iNumNearbyCities = P.GetReligionAI()->GetNumCitiesWithReligionCalculator(P.GetReligions()->GetStateReligion()); iValue += (iNumNearbyCities / 25)`.
- **bs041** L5382,5384; gate `bsg051`; score/local: `int iNumNearbyCities = P.GetReligionAI()->GetNumCitiesWithReligionCalculator(P.GetReligions()->GetStateReligion()); iValue += (iNumNearbyCities / 10)`.
- **bs042** L5389,5391; gate `bsg052`; score/local: `int iNumNearbyCities = P.GetReligionAI()->GetNumCitiesWithReligionCalculator(P.GetReligions()->GetStateReligion()); iValue += (iNumNearbyCities / 25)`.
- **bs043** L5404; gate `bsg055`; score/local: `iValue += 100`.
- **bs044** L5409; gate `-`; exit/control: `return iValue`.

**Control ledger** (documentation-only predicates/loop domains; inherit parent):

- `bsg001` L5155, parent `-`: `if(pkBuildingInfo == NULL)`.
- `bsg002` L5158, parent `-`: `if(pCity == NULL)`.
- `bsg003` L5166, parent `-`: `if (B->GetNumThemingBonuses() > 0 || B->GetGreatWorkCount() > 0)`.
- `bsg004` L5171, parent `bsg003`: `if (P.GetPlayerTraits()->GetCapitalThemingBonusModifier() > 0)`.
- `bsg005` L5173, parent `bsg004`: `if (pCity != NULL && C->isCapital())`.
- `bsg006` L5177, parent `bsg004`: `else after bsg005`.
- `bsg007` L5182, parent `bsg003`: `for (uint ui = 0; ui < NUM_YIELD_TYPES; ui++)`.
- `bsg008` L5186, parent `bsg007`: `if (yield == NO_YIELD)`.
- `bsg009` L5189, parent `bsg007`: `if (P.getYieldModifierFromGreatWorks(yield) > 0)`.
- `bsg010` L5195, parent `-`: `if(B->GetBuildingProductionModifier() > 0)`.
- `bsg011` L5200, parent `-`: `for (int iSpecialistLoop = 0; iSpecialistLoop < GC.getNumSpecialistInfos(); iSpecialistLoop++)`.
- `bsg012` L5204, parent `bsg011`: `if (pkSpecialistInfo)`.
- `bsg013` L5207, parent `bsg012`: `if (iNumWorkers <= 0)`.
- `bsg014` L5216, parent `-`: `if (!B->GetGreatPersonPointFromConstruction().empty())`.
- `bsg015` L5220, parent `bsg014`: `for (it = mGreatPersonPointFromConstruction.begin(); it != mGreatPersonPointFromConstruction.end(); it++)`.
- `bsg016` L5223, parent `bsg015`: `if (P.GetCurrentEra() >= eGPConstructionEra)`.
- `bsg017` L5229, parent `-`: `if (B->GetPopulationChange() > 0)`.
- `bsg018` L5234, parent `-`: `if (B->GetGlobalPopulationChange() > 0)`.
- `bsg019` L5239, parent `-`: `if (B->IsReformation() || B->GetReformationFollowerReduction() != 0)`.
- `bsg020` L5242, parent `bsg019`: `if (eReligion != NO_RELIGION)`.
- `bsg021` L5245, parent `bsg020`: `if (pReligion && !R->m_bReformed)`.
- `bsg022` L5251, parent `-`: `if(B->IsAllowsPuppetPurchase() && C->IsPuppet())`.
- `bsg023` L5256, parent `-`: `if (B->GetFoodKept() > 0)`.
- `bsg024` L5261, parent `-`: `if (B->IsNoStarvationNonSpecialist() && !C->IsNoStarvationNonSpecialist() && C->GetMinimumFood() <= 0)`.
- `bsg025` L5264, parent `bsg024`: `if (C->getYieldRateTimes100(YIELD_FOOD) < 0)`.
- `bsg026` L5270, parent `-`: `if (B->GetMinimumFood() > 0)`.
- `bsg027` L5274, parent `bsg026`: `if (C->getYieldRateTimes100(YIELD_FOOD) < iNewTotalMinimum)`.
- `bsg028` L5281, parent `-`: `if (B->AllowsFoodTradeRoutes())`.
- `bsg029` L5285, parent `-`: `if (B->AllowsFoodTradeRoutesGlobal())`.
- `bsg030` L5289, parent `-`: `if (B->AllowsProductionTradeRoutes())`.
- `bsg031` L5293, parent `-`: `if (B->AllowsProductionTradeRoutesGlobal())`.
- `bsg032` L5298, parent `-`: `if (B->GetFreeTechs() > 0)`.
- `bsg033` L5303, parent `-`: `for (int iUnitLoop = 0; iUnitLoop < GC.getNumUnitInfos(); iUnitLoop++)`.
- `bsg034` L5307, parent `bsg033`: `if (pkUnitInfo)`.
- `bsg035` L5310, parent `bsg034`: `if (iNumUnits > 0)`.
- `bsg036` L5312, parent `bsg035`: `if (pkUnitInfo->GetSpecialUnitType() != NO_SPECIALUNIT)`.
- `bsg037` L5316, parent `bsg035`: `else after bsg036; test if (pkUnitInfo->IsFound())`.
- `bsg038` L5320, parent `bsg035`: `else after bsg037`.
- `bsg039` L5327, parent `-`: `if(P.GetPlayerTraits()->GetCapitalBuildingDiscount(eBuilding) > 0 && !C->isCapital() && P.getCapitalCity() != NULL)`.
- `bsg040` L5329, parent `bsg039`: `if (P.getCapitalCity()->GetCityBuildings()->GetNumBuilding(eBuilding) > 0)`.
- `bsg041` L5334, parent `-`: `if(C->isCapital() && P.GetPlayerTraits()->GetCapitalBuildingModifier() > 0)`.
- `bsg042` L5338, parent `-`: `if(B->GetXBuiltTriggersIdeologyChoice())`.
- `bsg043` L5340, parent `bsg042`: `if (P.getBuildingClassCount(B->GetBuildingClassType()) < B->GetXBuiltTriggersIdeologyChoice())`.
- `bsg044` L5345, parent `-`: `if(B->GetCityConnectionTradeRouteModifier() != 0 && C->IsRouteToCapitalConnected())`.
- `bsg045` L5349, parent `-`: `if(B->GetCityCountUnhappinessMod() != 0)`.
- `bsg046` L5354, parent `-`: `if(B->GetFreeBuildingThisCity() != NO_BUILDINGCLASS)`.
- `bsg047` L5359, parent `bsg046`: `if (eFreeBuildingThisCity != NO_BUILDING)`.
- `bsg048` L5362, parent `bsg047`: `if (iFreeValue > 0)`.
- `bsg049` L5369, parent `-`: `if(P.GetPlayerTraits()->GetWonderProductionToBuildingDiscount(eBuilding) > 0)`.
- `bsg050` L5373, parent `-`: `if (P.isMajorCiv() && B->GetExtraMissionarySpreads() > 0)`.
- `bsg051` L5380, parent `-`: `if (P.isMajorCiv() && B->GetExtraMissionarySpreadsGlobal() > 0)`.
- `bsg052` L5387, parent `-`: `if (P.isMajorCiv() && B->GetExtraMissionaryStrength() > 0)`.
- `bsg053` L5395, parent `-`: `for (int iBuildingLoop = 0; iBuildingLoop < GC.getNumBuildingInfos(); iBuildingLoop++)`.
- `bsg054` L5400, parent `bsg053`: `if (pkBuildingInfo2 && pkBuildingInfo2->GetPrereqAndTech() != NO_TECH && P.HasTech((TechTypes)pkBuildingInfo2->GetPrereqAndTech()))`.
- `bsg055` L5402, parent `bsg054`: `if (pkBuildingInfo2->GetNeedBuildingThisCity() == eBuilding)`.

44 ordered operation groups; 55 control gates.

## Trait

**Ordered terms and exits.** Parent gate chains are listed below.

- **tr001** L5417; gate `trg001`; exit/control: `return 0`.
- **tr002** L5420; gate `trg002`; exit/control: `return 0`.
- **tr003** L5424; gate `-`; score/local: `int iBonus = 0`.
- **tr004** L5433,5434; gate `trg003`; score/local: `iBonus += (B->GetGreatWorkCount() * P.GetPlayerTraits()->GetArtifactYieldChanges(eYield) * 2); iBonus += (B->GetGreatWorkCount() * P.GetPlayerTraits()->GetArtYieldChanges(eYield) * 2)`.
- **tr005** L5438; gate `trg004`; score/local: `iBonus += (B->GetGreatWorkCount() * P.GetPlayerTraits()->GetLitYieldChanges(eYield) * 2)`.
- **tr006** L5442; gate `trg005`; score/local: `iBonus += (B->GetGreatWorkCount() * P.GetPlayerTraits()->GetMusicYieldChanges(eYield) * 2)`.
- **tr007** L5449; gate `trg006`; score/local: `iBonus += (P.GetPlayerTraits()->GetBuildingClassYieldChange(B->GetBuildingClassType(), eYield) * 5)`.
- **tr008** L5456; gate `trg008`; score/local: `iBonus += (P.GetPlayerTraits()->GetYieldChangeWorldWonder(eYield) * 5)`.
- **tr009** L5462; gate `trg009`; score/local: `iBonus += (P.GetPlayerTraits()->GetGreatWorkYieldChanges(eYield) * 5)`.
- **tr010** L5469; gate `trg011`; score/local: `iBonus += 50`.
- **tr011** L5476; gate `trg013`; score/local: `iBonus += 50`.
- **tr012** L5480; gate `trg014`; score/local: `iBonus += 50`.
- **tr013** L5484; gate `trg015`; score/local: `iBonus += 50`.
- **tr014** L5488; gate `trg016`; score/local: `iBonus += 50`.
- **tr015** L5492; gate `trg017`; score/local: `iBonus += 50`.
- **tr016** L5496; gate `trg018`; score/local: `iBonus -= 50`.
- **tr017** L5503; gate `trg020`; score/local: `iBonus += 50`.
- **tr018** L5507; gate `trg021`; score/local: `iBonus += 50`.
- **tr019** L5511; gate `trg022`; score/local: `iBonus += 50`.
- **tr020** L5515; gate `trg023`; score/local: `iBonus += 50`.
- **tr021** L5519; gate `trg024`; score/local: `iBonus += 50`.
- **tr022** L5523; gate `trg025`; score/local: `iBonus += 50`.
- **tr023** L5527; gate `trg026`; score/local: `iBonus += 50`.
- **tr024** L5534; gate `trg028`; score/local: `iBonus += 50`.
- **tr025** L5538; gate `trg029`; score/local: `iBonus += 50`.
- **tr026** L5542; gate `trg030`; score/local: `iBonus += 50`.
- **tr027** L5546; gate `trg031`; score/local: `iBonus += 50`.
- **tr028** L5552; gate `trg032`; exit/control: `return iBonus *= -1`.
- **tr029** L5556; gate `-`; exit/control: `return iBonus`.

**Control ledger** (documentation-only predicates/loop domains; inherit parent):

- `trg001` L5416, parent `-`: `if(pkBuildingInfo == NULL)`.
- `trg002` L5419, parent `-`: `if(pCity == NULL)`.
- `trg003` L5431, parent `-`: `if(B->GetGreatWorkSlotType() == eArtArtifactSlot)`.
- `trg004` L5436, parent `-`: `else after trg003; test if(B->GetGreatWorkSlotType() == eWritingSlot)`.
- `trg005` L5440, parent `-`: `else after trg004; test if(B->GetGreatWorkSlotType() == eMusicSlot)`.
- `trg006` L5447, parent `-`: `if(P.GetPlayerTraits()->GetBuildingClassYieldChange(B->GetBuildingClassType(), eYield) > 0)`.
- `trg007` L5452, parent `-`: `if (isWorldWonderClass(B->GetBuildingClassInfo()))`.
- `trg008` L5454, parent `trg007`: `if (P.GetPlayerTraits()->GetYieldChangeWorldWonder(eYield) > 0)`.
- `trg009` L5460, parent `-`: `if(P.GetPlayerTraits()->GetGreatWorkYieldChanges(eYield) > 0 && B->GetGreatWorkCount() > 0)`.
- `trg010` L5465, parent `-`: `if(iValue > 0)`.
- `trg011` L5467, parent `trg010`: `if (eYield == YIELD_GOLDEN_AGE_POINTS && P.GetPlayerTraits()->GetWLTKDGATimer() > 0)`.
- `trg012` L5472, parent `trg010`: `if(eYield == YIELD_SCIENCE)`.
- `trg013` L5474, parent `trg012`: `if(P.GetPlayerTraits()->IsMayaCalendarBonuses())`.
- `trg014` L5478, parent `trg012`: `if(P.GetPlayerTraits()->GetGreatScientistRateModifier() > 0)`.
- `trg015` L5482, parent `trg012`: `if(P.GetPlayerTraits()->IsTechBoostFromCapitalScienceBuildings())`.
- `trg016` L5486, parent `trg012`: `if(P.GetPlayerTraits()->IsArtistGoldenAgeTechBoost())`.
- `trg017` L5490, parent `trg012`: `if(P.GetPlayerTraits()->IsTechFromCityConquer())`.
- `trg018` L5494, parent `trg012`: `if(P.GetPlayerTraits()->GetCombatBonusVsHigherTech() != 0)`.
- `trg019` L5499, parent `trg010`: `else after trg012; test if(eYield == YIELD_FAITH)`.
- `trg020` L5501, parent `trg019`: `if(P.GetPlayerTraits()->IsUniqueBeliefsOnly())`.
- `trg021` L5505, parent `trg019`: `if(P.GetPlayerTraits()->IsBonusReligiousBelief())`.
- `trg022` L5509, parent `trg019`: `if(P.GetPlayerTraits()->IsNewCitiesStartWithCapitalReligion())`.
- `trg023` L5513, parent `trg019`: `if(P.GetPlayerTraits()->IsPopulationBoostReligion())`.
- `trg024` L5517, parent `trg019`: `if(P.GetPlayerTraits()->StartsWithPantheon() || P.GetPlayerTraits()->IsProphetFervor())`.
- `trg025` L5521, parent `trg019`: `if(P.GetPlayerTraits()->GetFaithFromKills() > 0)`.
- `trg026` L5525, parent `trg019`: `if(P.GetPlayerTraits()->IsFaithFromUnimprovedForest())`.
- `trg027` L5530, parent `trg010`: `else after trg019; test if(eYield == YIELD_GOLD)`.
- `trg028` L5532, parent `trg027`: `if(P.GetPlayerTraits()->IsAbleToAnnexCityStates())`.
- `trg029` L5536, parent `trg027`: `if(P.GetPlayerTraits()->IsDiplomaticMarriage())`.
- `trg030` L5540, parent `trg027`: `if(P.GetPlayerTraits()->IsNoAnnexing())`.
- `trg031` L5544, parent `trg027`: `if(P.GetPlayerTraits()->GetLuxuryHappinessRetention())`.
- `trg032` L5550, parent `trg010`: `if(MOD_BALANCE_CORE_JFD && (eYield == YIELD_JFD_CRIME || (eYield == YIELD_JFD_DISEASE)))`.

29 ordered operation groups; 32 control gates.

