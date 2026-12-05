# Durable Civ V / Vox Populi knowledge index

Start here **before source archaeology**. Search the mechanic, aliases and source symbols, read its canonical owner, then verify only unresolved/version-sensitive parts against the task-selected source. A detailed nearby-version audit is a starting model; hotfix-scale 5.4.x changes normally need targeted delta verification, not subsystem rediscovery. Source still wins on conflict.

This is a routing layer, not a claim that every indexed audit targets the same release. Read each owner's status/provenance. The Production AI pilot targets **VP 5.4.8 / `7307aefdf985a4f401a7996a896283557b896e2b`**. Other recovered audits can retain VP 5.2.6 or narrower profiles. Handoffs are session history; `knowledge/discoveries/pending/` and `archive/` are non-authoritative staging, not routine audit/operator input.

## Canonical audit inventory

| Area | Canonical owner | Read for / ownership limit |
|---|---|---|
| AI: normal city production | [ai/city-production.md](ai/city-production.md) | End-to-end invocation, admission, scoring interfaces, competition, selection, queue/completion and shared final telemetry; section 18 owns the final Task 2U adversarial review and batching follow-up. |
| AI: Hurry / purchase / investment | [ai/hurry-purchase.md](ai/hurry-purchase.md) | City nomination → player spending; GOLD/FAITH/direct paths, investment and bounded AI/human timing. |
| Architecture: flavors | [architecture/flavors.md](architecture/flavors.md) | Personality/player/city signals, strategy routing, rebuild/consume generations, unit affinity and flavor-state telemetry. |
| AI: unit scoring and recommendation | [ai/units/production.md](ai/units/production.md) | Exact readable 5.4.8 algorithm: two flowcharts, ordered pseudocode, t001–t043 formula/config/input catalogs, duration/selection examples and current seven-table Task2U reconstruction limits. Inherited legality/provenance follows in the historical appendix; shared lifecycle routes to city-production. |
| AI: operation unit demand | [ai/units/operation-demand.md](ai/units/operation-demand.md) | Requests, commitments, slots, recruitment and assignment; selection is not fulfillment. |
| AI: role strategies / profiles | [ai/units/role-strategies.md](ai/units/role-strategies.md) | Unit role pressure and recovered UPAI package/profile limits. |
| AI: strategy managers | [ai/strategies/managers.md](ai/strategies/managers.md) | Economic/military/city managers and bounded producer outputs; reusable signal routing is in flavors. |
| AI: non-unit production Task3A | [ai/non-unit-production-specification.md](ai/non-unit-production-specification.md) | Current VP5.4.8 exhaustive non-unit direct/helper catalogs, wonder roots, caller/legality/bypass model, current seven-table gaps and Task3B hook contract. Annexes are canonical extensions of building/wonder/city owners; no source changes. |
| AI: building detail | [ai/buildings/valuation.md](ai/buildings/valuation.md) | Older specialist valuation detail; current 5.4.8 subsystem model/verified report findings are in city-production. |
| AI: wonder planning detail | [ai/wonders/selection.md](ai/wonders/selection.md) | Older desired-wonder detail; current controller boundaries/known NULL defect are in city-production. |
| AI: operation planning | [ai/operations/planning.md](ai/operations/planning.md) | Strategic operation planning beyond city candidate consumption. |
| AI: belief selection | [ai/beliefs/selection.md](ai/beliefs/selection.md) | Belief scoring; broader application is the religion mechanic owner. |
| AI: policy selection | [ai/policies/selection.md](ai/policies/selection.md) | Policies/branches/tenets/ideology scoring. |
| AI: shared infrastructure | [turn lifecycle](ai/infrastructure/turn-lifecycle.md), [weighted selection](ai/infrastructure/weighted-selection.md), [observability](ai/infrastructure/observability.md) | Cross-decision background; final Production AI telemetry semantics belong to the three pilot owners. |
| Architecture | [database loading](architecture/database-loading.md), [optional features](architecture/optional-features.md), [event dispatch](architecture/event-dispatch.md), [operations/armies](architecture/operations-armies.md), [military logging](architecture/military-log.md), [military log UI](architecture/military-log-ui.md) | Existing focused contracts; no new unrelated taxonomy in this pilot. |
| Mechanics: production | [queue and creation](mechanics/production/queue-and-creation.md), [puppet faith purchasing](mechanics/production/puppet-faith-purchasing.md) | Shared/manual/native mechanics and qualified modmod rules; normal AI lifecycle is city-production/Hurry. |
| Mechanics: religion | [founding and beliefs](mechanics/religion/founding-and-beliefs.md), [settler religion](mechanics/religion/settler-religion.md) | Existing application/state contracts. |
| Mechanics: policies | [adoption and ideology](mechanics/policies/adoption-and-ideology.md) | Existing application mechanics. |
| Mechanics: units | [attrition](mechanics/units/attrition.md), [commanders](mechanics/units/commanders.md), [movement groups](mechanics/units/movement-groups.md), [naval promotions](mechanics/units/naval-promotions.md) | Existing version-qualified focused mechanics. |

Supporting catalogs remain [decision registry](ai/decision-registry.md), [flavor signal registry](ai/flavor-signal-registry.md), [score schema](ai/score-provenance-schema.md), [logging coverage](ai/logging-coverage.md), [source identities](ai/source-snapshots.md) and [Task 1U closure/scope](ai/units/task-1u-scope.md). They preserve stable IDs and evidence boundaries; they do not replace the narrative owner. [Investment timing detail](ai/building-investment-turn-timing-vp548.md) remains focused source-proof provenance for the Hurry owner's timing conclusion. Historical migration record (`recovered-corpus-migration.md`, external evidence) describes the old paths, not current routing authority.

## Concept and symbol routing

Aliases in the same row have the same owner. For example, `rg -n 'ChooseHurry' ~/civ5/docs/audits/INDEX.md` leads directly to Hurry; read its nomination/application boundary before chasing callers.

| Search concepts / exact source symbols | Canonical owner | What to establish there |
|---|---|---|
| `AI_chooseProduction`, `ChooseProduction`, `CvCityAI::AI_chooseProduction`, `CvCityStrategyAI::ChooseProduction` | [city-production](ai/city-production.md) | Wrapper vs strategy; triggers, protected production, actual selection and application. |
| `ChooseHurry`, `CvCityStrategyAI::ChooseHurry`, city Hurry nomination | [hurry-purchase](ai/hurry-purchase.md) | Nominee only; evaluation order and later checks. |
| `DoHurry`, `CvEconomicAI::DoHurry`, player Hurry ordering, treasury buffer, `CanWithdrawMoneyForPurchase` | [hurry-purchase](ai/hurry-purchase.md) | Cross-city sorting and actual spending boundary. |
| `CvUnitProductionAI`, `CheckUnitBuildSanity`, `CvUnitProductionAI::CheckUnitBuildSanity`, `RecommendUnit` | [city-production](ai/city-production.md#6-unit-sanity-scoring) | Shared stage/context first; detailed terms in [unit production](ai/units/production.md). |
| `AddFlavorWeights`, `CvUnitProductionAI::AddFlavorWeights`, `GetWeight`, `CvUnitProductionAI::GetWeight`, unit production affinity | [flavors](architecture/flavors.md) | Coefficient products, cache seed and bypasses. |
| `FlavorUpdate`, `CvCityStrategyAI::FlavorUpdate`, `CvFlavorManager`, `CvFlavorRecipient` | [flavors](architecture/flavors.md) | Actual rebuild, vector layers and routing filters. |
| `Unit_Flavors`, `UnitFlavorWeight`, `EffectiveCityFlavor`, `InitialWeight`, production cache, city flavors | [flavors](architecture/flavors.md) | Origin vs consumption; cached generation versus current latest. |
| economic strategies, military strategies, city strategies, `ChangeCityFlavors`, `ChangeActivePersonalityFlavors` | [flavors](architecture/flavors.md#4-strategy-driven-changes-and-specialization) | Player/city/local delta routes; activation internals in [strategy managers](ai/strategies/managers.md). |
| city specialization, `SetSpecialization`, `SpecializationFlavorChange` | [flavors](architecture/flavors.md#4-strategy-driven-changes-and-specialization) | Overlay and delayed cache rebuild; interruption in [city-production](ai/city-production.md#3-existing-production-protection-and-interruption). |
| `UNIT_FOR_OPERATION`, `CITY_BUILDABLE_UNIT_FOR_OPERATION`, `UNIT_FOR_ARMY`, `CITY_BUILDABLE_UNIT_FOR_ARMY`, operation/army candidates | [city-production](ai/city-production.md#13-special-unit-candidate-classes) | Composite seed/provenance and shared muster gate; [operation demand](ai/units/operation-demand.md) owns requests/commitment/assignment. |
| duration reweighting, `ReweightByDuration`, `ReweightByTurnsLeft`, `EstimatedTurnsLeft`, native production turns | [city-production](ai/city-production.md#7-duration-reweighting) | Native estimate vs scoring convention, normal/Hurry ordering and raw fallback. |
| weighted production selection, weighted cutoff, `ChooseAbovePercentThreshold`, `CityProductionChoiceCutoffThreshold`, `PoolIndex` | [city-production](ai/city-production.md#9-cutoff-and-weighted-selection) | Native cutoff/draw and final telemetry admitted-list index semantics. |
| continuation, `CURRENT_PRODUCTION_CONTINUED`, reselection, `pushOrder`, queue flags | [city-production](ai/city-production.md#10-continuation-and-overrides) | Inertia vs replacement; clear/reinsert/recheck, not append. |
| building investment, `SetBuildingInvestment`, `BUILDING_INVESTMENT`, AI vs human turn timing | [hurry-purchase](ai/hurry-purchase.md) | Cost reduction, charged application, one-point clamp and bounded timing asymmetry. |
| unit purchase, `PurchaseUnit`, unit investment, `UNIT_PURCHASE`, `PurchaseBuilding` | [hurry-purchase](ai/hurry-purchase.md) | Creation/investment/currency/result and direct paths. |
| faith purchase, `DoFaithPurchasesInCities`, `DoFaithPurchases`, `BuyEmergencyUnit`, GOLD, FAITH | [hurry-purchase](ai/hurry-purchase.md#7-direct-paths-bypassing-choosehurry) | Linked nominations versus independent direct actions. |
| production completion, queue finished, `PRODUCTION_COMPLETED`, `QUEUE_FINISHED`, `produce`, `popOrder` | [city-production](ai/city-production.md#12-completion-and-queue-lifecycle) | Successful completion and same-turn reconsideration; no cross-turn decision lineage. |
| `AIProductionDecision`, `AIProductionCandidate`, `AIProductionTerm`, `AIProductionFilter`, `AIPlayerFlavorState`, `AICityFlavorState`, `AIProductionEvent`, `DecisionID`, `ObservationID` | [unit production current telemetry](ai/units/production.md#current-telemetry) | Current Task2U `f816cee…` seven-table schema, retained arithmetic/filter evidence, sparse state replay and chronology limits. City-production retains earlier implementation/review provenance. |
| `FlavorStateID`, sparse flavor replay, restored cache | [unit production current telemetry](ai/units/production.md#current-telemetry) | Current frozen event cutoff and conditional reconstruction. The [flavor owner's earlier component model](architecture/flavors.md#10-instrumentation-model) preserves historical `AICityFlavorComponent` / `AIUnitFlavorContribution` / COMPLETE semantics for older Task2U snapshots. |
| `ProposedAction`, `HURRY_PLAYER_CANDIDATE_CONSIDERED`, APPLIED, FAILED, repeated Walls nominations | [hurry-purchase](ai/hurry-purchase.md#11-instrumentation-semantics) | Proposal, player consideration and observed application are different facts. |
| `CustomModOptions`, `MOD_OPT_DECL`, `MOD_OPT_CACHE`, cached option bit, CustomMod cache log, `CustomMods::getOption`, `CustomMods::preloadCache` | [database loading](architecture/database-loading.md#vp-548-cached-custommod-option-contract) | Loaded map value versus explicitly assigned cached accessor; declaration and log alone do not enable a cached switch. |
| `bRush`, chop rush, `DoesBuildHelpRush`, `FindBestWonderCity`, wonder/space overrides | [city-production](ai/city-production.md) | Chop hint versus spending; outside controllers and checked report quirks. |

## Canonical audit maintenance

Use a compact Status block: **Target/version/commit**, prior-version evidence, **SOURCE_AUDITED**, **RUNTIME_OBSERVED**, **INSTRUMENTED** (`YES/PARTIAL/NO`), key symbols, related owners and **OPEN QUESTIONS**. Qualify substantially different subsection evidence locally. Source proof, reported/actual runtime evidence, static/synthetic validation and inference remain distinct; these status fields do not replace those distinctions.

Merge broad resolved subsystem findings into the existing owner; create a new owner only when none fits. Update routing when ownership changes. Atomic reusable cross-cutting discoveries can still use conservative capture/review; an entire subsystem should not be split into capped discovery JSON records. Keep handoffs as history without requiring future agents to read them to recover current contracts.

Production pilot consolidation: former `ai/production/city-selection.md`, `ai/production/purchasing.md` and `ai/infrastructure/flavors.md` now route to the owners above and retain old inbound anchors. Other audit scope/version claims were not globally upgraded by this reorganization.
