# Flavor Architecture

**Task3A non-unit source expansion:** [cache audit](../ai/non-unit-production/flavor-cache.md) verifies building/project/process cache generation and the player wonder cache’s cumulative full-vector updates with no reset outside Init. [Specification §10/13](../ai/non-unit-production-specification.md#10-flavor-and-static-data-reconstruction-model) defines sparse observational additions and unavailable post-load history; older component/product schema sections below remain historical.

**Current telemetry qualification:** the native flavor/cache model below is reused by [the exact unit-production specification](../ai/units/production.md#8-initial-flavor-weight-reconstruction). Task2U HEAD `f816cee1961bc440d855ec188abad5650c183ba3` now uses sparse `AIPlayerFlavorState` / `AICityFlavorState` events. The six-table component/product model in sections 9–12 describes the earlier recorded instrumentation, not current HEAD. Current state-cutoff semantics, conditional replay and missing-product limitations are documented in [unit production §13](../ai/units/production.md#current-telemetry); its source inspection does not certify a matching runtime recording.

## Status

- Target: Vox Populi **5.4.8**, commit `7307aefdf985a4f401a7996a896283557b896e2b`, `~/civ5/baseline/vox-populi/5.4.8/`.
- Prior-version evidence: VP 5.4.6 Production AI report (`../../reference/production-ai/VP_5.4.6_AI_City_Production_Guide.md`, external evidence), Task 1U/1U-B current-source lifecycle audit, and recovered flavor architecture (older consumer-specific claims retain their version limits).
- **SOURCE_AUDITED: YES** for the producer/recipient/cache/unit-consumption contracts below; all strategy predicates and all non-production consumers are not exhaustively audited.
- **RUNTIME_OBSERVED: PARTIAL** — preceding Task 2U runs were reported/accepted; detailed final-state reconstruction awaits a fresh final-schema recording. No new runtime or effective DB check here.
- **INSTRUMENTED: PARTIAL** — city aggregate/component shadow and unit cache products, not a full personality initialization or empire-strategy history. Final semantics read at Task 2U commit `0a7f474d09332596db2860091e16ce7a4c442f44` in `~/civ5/scratch/task-2u-vp548/`.
- Key symbols: `CvFlavorManager`, `CvFlavorRecipient`, `ChangeActivePersonalityFlavors`, `ChangeCityFlavors`, `CvCityStrategyAI::FlavorUpdate`, `SpecializationFlavorChange`, `CvUnitProductionAI::{AddFlavorWeights,GetWeight}`, `Unit_Flavors`, `FlavorStateID`.
- Related owners: [city production](../ai/city-production.md), [Hurry](../ai/hurry-purchase.md), [strategy managers](../ai/strategies/managers.md), [flavor signal registry](../ai/flavor-signal-registry.md), [database loading](database-loading.md).
- **OPEN QUESTIONS:** effective coefficient/mod identity, post-load provenance, final-runtime reconstruction and broader consumer/strategy internals. See section 14.

## 1. Concepts and terminology

“Flavor” is a family of signals, not one universal scalar. Always identify **which layer the consumer reads**, its getter/mode, and when the cache was built. This owner consolidates `ai/infrastructure/flavors.md`; [signal registry IDs](../ai/flavor-signal-registry.md) remain stable lookup keys rather than another competing narrative.

| Layer | Meaning |
|---|---|
| Personality | Runtime base from leader/minor/default data, randomized/adjusted where applicable. |
| Active player | Player vector after strategy deltas routed to non-city recipients. |
| City recipient latest | Signed city-local vector after base propagation and city-directed/local/specialization deltas. |
| Effective city flavor | Value returned to the production cache by `GetLatestFlavorValue(flavor,false)`, normally `max(0,stored latest)` at rebuild time. |
| Grand-strategy-derived | Separate personality + active grand-strategy transformation; not automatically broadcast into city latest. |
| Object coefficient | `Unit_Flavors.Flavor` or corresponding building/project/process row; multiplier, not a runtime preference vector. |
| Cached production affinity | Reduced object coefficient products from a particular flavor-update generation; consumed later by selection. |

“Where the city's flavor came from” and “how this production candidate consumed it” are two distinct provenance questions. Named city components answer the first; per-unit products and later score stages answer the second.

## 2. Base, player and city sources

<a id="f001"></a>
**f001 — data loading.** `CvUnitEntry::CacheResults` loads `Unit_Flavors(UnitType,FlavorType,Flavor)` via `CvDatabaseUtility::SetFlavors`, joining flavor Type to `Flavors.ID`; missing unit flavor arrays read as zero. `Unit_AITypes` is a separate role-membership table with native UnitAI enum bounds. Building, project and process entries similarly cache their own object flavor tables.

Personality uses `Leader_Flavors`, minor-civilization flavors or `DEFAULT_FLAVOR_VALUE`. Strategy sources are `AIEconomicStrategy_Player_Flavors`, `AIEconomicStrategy_City_Flavors`, `AIMilitaryStrategy_Player_Flavors`, `AIMilitaryStrategy_City_Flavors`, `AICityStrategy_Flavors`, `CitySpecialization_Flavors`, plus the separate `AIGrandStrategy_Flavors` / `AIGrandStrategy_FlavorMods` path. Each uses its owning type, FlavorType and Flavor coefficient. Source SQL establishes intended rows/load transformations; it does not establish a particular loaded game's values.

<a id="f002"></a>
**f002 — initialization.** For a live nonbarbarian taken/computer player, AI diplomacy personality uses major leader or minor rows. Human diplomacy initializes all flavors to the configured default. AI nonzero personality values are randomized over base ± nonnegative `FLAVOR_RANDOMIZATION_RANGE`, clamped by personality min/max Defines; zero stays zero. The report's ±2 is the default model, not a fixed invariant for all profiles. The initialization seed mixes player/flavor indices with native RNG context.

Map adjustment changes Expansion/Growth according to log10 land tiles per alive major relative to `FLAVOR_STANDARD_LOG10_TILES_PER_PLAYER`, scaled by `FLAVOR_EXPANDGROW_COEFFICIENT` and bounded by personality limits. Active personality is reset from base and base broadcasts reach recipients. Base/personality and active vectors serialize; those initialization draws are separate from final production draws.

## 3. `CvFlavorManager` and recipient routing

<a id="f003"></a>
**f003 — baseline and reversible deltas.** `AddFlavorRecipient` can initialize the recipient with personality; `BroadcastBaseFlavors` replaces registered recipients' latest values; `ResetToBasePersonality` copies base into active and broadcasts base. `CvFlavorRecipient::SetFlavors` replaces latest, logs changes and invokes virtual `FlavorUpdate`. `ChangeFlavors` adds signed deltas **without storage clamp**, then invokes the callback. This preserves exact reversal of temporary effects.

`ChangeActivePersonalityFlavors` updates active player state and broadcasts only to **non-city** recipients. `ChangeCityFlavors` broadcasts only to **city** recipients. Consequently player strategy deltas cannot universally be added to city production flavor. A callback can also recompute from a different layer than the delta that triggered it (policy is a known example).

`GetLatestFlavorValue` clamps negative reads to zero unless `bAllowNegative=true`; it does not rewrite signed storage. Do not clamp every component separately or erase negative state needed for reversal.

## 4. Strategy-driven changes and specialization

Economic/military strategy adoption applies each strategy's player and city rows through their separate manager routes; reversal subtracts those vectors. Adopted state and turn/check timing are persistent inputs, not inferred from a large flavor number. Prerequisites, obsolete techs, minimum duration/check intervals, minor eligibility and activation vetoes belong to [strategy managers](../ai/strategies/managers.md), rather than a universal flavor activation rule.

City strategies activate/deactivate through local predicates/timing and `CityStrategyCanActivate`, add/subtract local rows in signed latest state, and call `FlavorUpdate`. Many can stack (size, growth/workers, danger, role, trade, happiness). `UpdateFlavorsForNewCity` replays active economic/military **city** deltas so new cities inherit empire city-directed state.

<a id="f004"></a>
**f004 — specialization/cache timing.** `SetSpecialization` removes old specialization rows, adds new rows through `SpecializationFlavorChange`, and marks production dirty. **Neither this setter nor `SpecializationFlavorChange` itself calls `FlavorUpdate` in 5.4.8.** New-city replay also directly mutates latest without its own rebuild. Thus a newer city vector and an older valid production cache can coexist until the next actual flavor callback. Earlier recovered prose saying specialization immediately rebuilds all caches is superseded.

Specialization is generally an overlay and interruption controller, not a rigid build script. Its player AI has human/minor/early-turn gates and periodic/dirty reconsideration. War/capture/siege interruption and the still-present proactive wonder-city NULL-return defect are explained in [city production](../ai/city-production.md#3-existing-production-protection-and-interruption). Assignment and flavor update are distinct operations.

## 5. `FlavorUpdate` and effective city flavors

`CvCityStrategyAI::FlavorUpdate` resets building, unit, project and process production AIs, then loops every flavor, obtains the default nonnegative latest read, and calls each `AddFlavorWeights`. It rebuilds weights from scratch, not a running accumulation across rebuilds.

For each flavor `f`, effective input is `F[f]=max(0,storedLatest[f])` **at that callback**. Raw signed components can sum below zero while effective input is zero. Reconstruction must respect the final getter clamp; summing individually clamped components gives a different answer. Existing snapshots represent the consumed cache generation rather than retroactively recomputing from later latest state.

## 6. Production flavor and cache interaction

<a id="f005"></a>
**f005 — consuming cache.** For a unit `u`, the normal production seed is:

```text
coefficient[u,f] = UnitEntry.GetFlavorValue(f)
contribution[u,f] = F[f] × coefficient[u,f]
cache[u] = sum over flavors(contribution[u,f])
ChooseProduction/ChooseHurry generic unit InitialWeight = GetWeight(u)
```

`AddFlavorWeights` skips zero input, loops units and accumulates products. `GetWeight` reads the cached sum (barbarians use the explicit constant 1 workaround). Ordinary candidate admission requires positive affinity; a later large sanity bonus cannot help a unit never admitted. Compression, situational sanity, duration and weighted selection occur downstream and are owned by [city production](../ai/city-production.md#5-initial-scoring-and-category-value).

Building/project/process caches follow analogous coefficient products; defense processes can override their raw seed. Operation/army unit contexts use composite wrapper weights, so not every InitialWeight is a pure cache sum. Building valuation and other consumers may compress or reinterpret the seed; flavors are not universally a final linear score.

## 7. `Unit_Flavors` coefficients and effective data

The coefficient is an object row, independent of city latest. VP source uses flavor-sweep SQL and strategy/specialization rows; other mods may alter either side of the product. Establish loaded data and IDs before claiming actual values. A source-origin ledger can identify matching declarations but does not certify effective merged-DB last-writer provenance.

Task 1U recovered UPAI material adds role flavor IDs, city strategy magnitudes around ±150 and player magnitudes around ±15, leader rows, unit coefficients and separate role-ratio consumers. Those are artifact/source intentions with an unresolved package manifest/effective-profile limit, not proof of a valid running 5.4.8+UPAI combination. The architecture distinguishes city multiplier, direct ratio input and sanity's NEED/ENOUGH consequence; it does not add them into one flavor number or claim measured marginal UPAI impact.

## 8. Unit affinity and parallel bypass paths

<a id="f006"></a>
**f006 — bypasses.** Single-argument `GetPersonalityAndGrandStrategy` defaults `bBoostGSMainFlavor=false`: no active GS returns personality; active GS returns `max(0,personality + GS flavorMod)`. The optional true branch blends toward positive main-GS flavor and caps at 10; audited single-argument consumers do not request that branch.

Operation/army OFFENSE composites, settler EXPANSION sanity and several military composition/role-ratio reads use that GS-adjusted layer. Recommended-force NAVAL also has a direct personality read. These bypass city latest and do not inherit all city strategy stacks.

`RecommendUnit` normally uses cached affinity then role-duration weighting and deterministic best recommendation. When **cache==0**, it can fall back to summing unit object coefficients alone, with no runtime flavor multiplier. This is distinct from ordinary positive-cache enumeration and from cache<0. A recommendation's score/role context is not automatically the seed or selected winner of the later city contest.

## 9. Rebuild, consumption and persistence

City latest and native sub-AI caches serialize independently. Reading later latest, rerunning hypothetical arithmetic or logging active strategies now does not prove the generation consumed by an earlier decision. Capture actual rebuild inputs and actual cache reads. Save/load does not authorize inventing the lost historical producer chain.

Task 2U's diagnostic shadow snapshots actual native `SetFlavors` aggregate as `BASE_FLAVOR`, follows named economic/military city broadcasts, local strategy and specialization deltas, and copies that state at native unit cache rebuild. No SQL is written on every flavor change. A saved native cache can be consumed before a newly observed rebuild, so provenance legitimately remains unavailable.

## 10. Instrumentation model

The final six-table context and synchronous IDs are defined in [city production](../ai/city-production.md#14-instrumentation-semantics). Flavor has a separate state axis:

| Record/field | Meaning |
|---|---|
| `FlavorStateID` | Diagnostic identity of the consumed cache's flavor/component snapshot, deduplicated while observed state/content agree. Not a turn number, native save member or universal engine epoch. |
| `AICityFlavorComponent` | Named nonzero source components, keyed by GameId/state/flavor/player/city context; no DecisionID and no synthetic TOTAL/AGGREGATE/EFFECTIVE row. Explains origin. |
| `AIUnitFlavorContribution` | Candidate's consumed EffectiveCityFlavor, UnitFlavorWeight and product, with candidate kind/object and decision linkage. Explains consumption. |
| `InitialWeightBreakdownStatus=COMPLETE` | Observed cached unit products sum exactly to the consumed native weight. Does not certify later sanity/selection or every upstream strategy's internals. |
| `InitialWeightBreakdownStatus=UNAVAILABLE` | Native cache provenance cannot be reconstructed (for example restored cache before observed rebuild). It does not mean zero affinity. |
| `InitialWeightBreakdownStatus=NOT_APPLICABLE` | Constant/composite seed context rather than a pure unit flavor reduction, including operation/army replacement seeds and process reward proxy. |
| `EffectiveCityFlavorBreakdownStatus` | COMPLETE if available named component sum matches consumed effective flavor; INCOMPLETE if available but mismatched; UNAVAILABLE if no usable provenance or conflicting state. This is independent of cached-product completeness. |

There are **two reconstruction checks**: origin components → consumed effective city flavor; consumed flavor × unit coefficient products → cached unit InitialWeight. A complete cache sum can coexist with unavailable/incomplete component origins. Stored negative values/read clamps and generation mismatches must remain visible; do not silently normalize an origin mismatch. A diagnostic `BASE_FLAVOR` is the aggregate actual SetFlavors input, not a term-by-term reconstruction of leader RNG and map adjustments.

Persistence is lazy: consuming a state identifies it but writes no complete vector. At retained unit-contribution emission, component rows are written once per `(FlavorStateID,FlavorType)` pair, only for represented nonzero contributions. Reusing a pair adds no rows; consuming another flavor writes that flavor's parts. Same-turn different states remain distinct. A state used only by non-unit candidates can have no component rows. This is intentional sparse evidence, not missing mandatory full-state telemetry.

After load diagnostic cache/components are cleared rather than backfilled. An actually observed later rebuild can restore product reconstruction while original component baseline remains unavailable. `FlavorStateID=-1` means no identified usable consumed state or conflicting identities; meaningful decisions/rejections/actions can still persist. Conflicting state does not manufacture components or prove absence of evaluation.

2026-10-31 adversarial review: current/native cache ownership is respected by the city strategy component shadow and unit-production frozen snapshot; the previous snapshot is needed across native Reset/rebuild to recognize unchanged content. There is no producer-history SQL on mutations. However, lazy-persistence membership is a process-wide `persistedStateFlavors` set in the diagnostic namespace, and old `(state,flavor)` keys are never retired. Its memory grows with all represented states rather than just live city caches. This is an explicit retention/ownership limitation, not a measured memory bottleneck or a reason to remove deduplication. Candidate parts also copy component vectors; keep this bounded cost distinct from the much clearer per-row transaction issue. Do not add a lifecycle/retirement framework during review. See [final review](../ai/city-production.md#18-final-task-2u-adversarial-review--2026-10-31) for the required batching follow-up and validation limits.

No-op arithmetic or discarded candidate shells do not force a full state dump. Final Task 2U retains in-memory snapshots and emits only represented state/flavor pairs; there is no save-format change or producer-history database. Final runtime acceptance of the corrected schema is still open; static/synthetic reconstruction fixtures are not native execution.

## 11. Same-turn flavor-state changes

Economic/military city deltas can rebuild caches before city-local strategy updates rebuild again; specialization/new-city edits can change latest without immediate rebuild. Multiple states in one GameTurn are therefore expected. Join the state consumed by the decision, not simply `(turn,city)` or the latest component snapshot seen afterward. State deduplication can reuse identity when inputs/components agree; elapsed time alone does not imply a new state.

## 12. Interpretation hazards

Large raw flavor values can come from stacked strategy magnitudes, not an abnormal leader personality. They are neither normalized probabilities nor final production desirability. Coefficient multiplication can create a large cached base; square-root compression, situational bonuses/rejections, duration, fallback, cutoff and continuation then alter its impact. **A large base contribution does not prove it changed the eventual decision.** Counterfactual/marginal impact needs a supported comparison and the later competition.

Do not sum active-player deltas into city latest, equate direct GS/personality reads with city flavors, infer strategy adoption from the resulting scalar, or reconstruct an old cache from a later vector. Component tables explain observed origins, not every transition/predicate behind them. Missing lazy rows are not automatically a logging defect.

## 13. Other established consumers and retained design hypotheses

The former flavor owner also established recipients for desired-wonder, technology and policy caches, plus direct personality reads in belief scoring. Their detailed older-baseline semantics remain qualified in [wonders](../ai/wonders/selection.md), [policies](../ai/policies/selection.md) and [beliefs](../ai/beliefs/selection.md), rather than being newly certified in full for 5.4.8. The current desired-wonder boundary is rechecked in [city production](../ai/city-production.md#5-initial-scoring-and-category-value). Policy callback/recomputation is a useful known case where triggered recipient latest is not necessarily the actual recomputation input. Do not generalize production's city multiplier to every AI consumer.

Historical proposals in the old owner remain **DESIGN_HYPOTHESIS**, not implemented signals: `DYNAMIC_FLAVOR_RANGED_ROLE_DEFICIT` (risk of double-counting sanity NEED), `DYNAMIC_FLAVOR_COUNTER_INTELLIGENCE` (consumer routing must be established), `DYNAMIC_FLAVOR_NAVAL_COMPOSITION_DEFICIT` (city/water relevance), `DYNAMIC_FLAVOR_WONDER_RACE_PRESSURE` (object-specific pressure may be a score term rather than a flavor), `DYNAMIC_FLAVOR_HAPPINESS_CRISIS_SUPPRESSION` (growth/needs double-counting), and proposed escort/local-air-defense/city-connection flavors. These are retained as qualified design context, not added to the mechanic routing taxonomy or presented as current game behavior. [AI synergy proposal](proposals/ai-synergy.md) owns broader speculative design discussion.

## 14. Open questions

1. Effective loaded `Unit_Flavors`, strategy/specialization rows, options and mod origins, including a valid UPAI profile, remain external evidence requirements. No DB was transformed or certified by this consolidation.
2. Final-schema fresh runtime should check both reconstruction invariants, same-turn state changes, restored-cache UNAVAILABLE behavior and lazy consumed-pair persistence.
3. Initialization/randomization/map-adjustment internals are source-known, but diagnostic BASE_FLAVOR is aggregate; historical individual producer terms cannot be recovered from it.
4. Strategy activation predicates, all non-production consumers and causal/marginal flavor influence on outcomes are bounded future questions, not reasons to restart the whole flavor audit.

## 15. Source anchors and evidence provenance

Baseline paths under `CvGameCoreDLL_Expansion2/`, commit `7307aef…`:

| Source anchor | Contract |
|---|---|
| CvFlavorManager.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvFlavorManager.cpp`, external evidence), `CvFlavorRecipient::{SetFlavors,ChangeFlavors,GetLatestFlavorValue}` (29–100); manager `Init`, `AddFlavorRecipient`, `ChangeActivePersonalityFlavors`, `ChangeCityFlavors`, `AdjustWeightsForMap`, `RandomizeWeights` | Distinct vectors, registration, reversible deltas, read clamp, initialization and map adjustment. |
| CvCityStrategyAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`, external evidence), `FlavorUpdate` (349), `UpdateFlavorsForNewCity` (383), `SetSpecialization` / `SpecializationFlavorChange` (431–491), `DoTurn` strategy adoption/reversal | Actual rebuild versus direct latest mutations. |
| CvUnitProductionAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`, external evidence), `Reset`, `Serialize`, `AddFlavorWeights` (82), `GetWeight` (101), `RecommendUnit` (111), `CheckUnitBuildSanity` (172) | Unit product/reduction, persistence, constant and zero-cache bypass, later root. |
| `CvUnitClasses.cpp::CvUnitEntry::CacheResults` (Unit_Flavors at 438), `CvInfos.cpp` leader/project/process loaders, `CvBuildingClasses.cpp` building loader, `CvDatabaseUtility::SetFlavors` | Object data and flavor-ID mapping. |
| `CvEconomicAI::UpdateEconomicStrategies`, `CvMilitaryAI::UpdateMilitaryStrategies`; strategy loaders in their owners, CityStrategyAI and CitySpecializationAI | Player/city row separation, adoption/reversal; transitive predicate ownership stays with managers. |
| `CvGrandStrategyAI::{GetPersonalityAndGrandStrategy}` (1598 onward), header default argument | Parallel GS transformation and default boost=false. |

This source pass rechecked the report's city-vector/cache model against current flavor manager, actual cache rebuild and city mutation bodies. The model is supported unchanged in 5.4.8, with the **explicit delayed-rebuild caveat** from Task 1U-B. No complete old-version source diff or current effective-row certification is implied.

Task 1U/1U-B's f001–f006 contracts were merged here with stable anchors; [unit terms](../ai/units/production.md), [strategy producer contracts](../ai/strategies/managers.md) and [signal IDs fs001–fs007](../ai/flavor-signal-registry.md) remain supporting detail, not duplicate broad owners. Earlier claims of immediate specialization rebuild are superseded by the current body.

Final telemetry was read directly in Task 2U `CvCityStrategyAI.cpp` (component shadow/rebuild), `CvUnitProductionAI.cpp` (snapshot/read/reset/load), `CvFlavorManager.cpp` (base/delta hooks), and `SqliteLogger.cpp` (status, lazy emission, schemas). D5.1 (`../../handoffs/task-2u-d5.1.md`, external evidence), pruning (`../../handoffs/task-2u-final-pruning.md`, external evidence) and schema correction (`../../handoffs/task-2u-schema-correction.md`, external evidence) provide historical provenance only; durable semantics above use the final `AICityFlavorComponent` name, not abandoned table/field names. Accepted earlier runs remain reported runtime evidence with their own schema/build limits.
