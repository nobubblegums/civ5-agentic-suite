# Task 3A — non-unit production audit and logging specification

Status: maintained source audit and Task 3B implementation design, `audit-20261102-task3a`. Gameplay authority is **VP 5.4.8**, clean detached baseline `7307aefdf985a4f401a7996a896283557b896e2b`, `~/civ5/baseline/vox-populi/5.4.8/`. Telemetry authority is the separate clean `~/civ5/scratch/task-2u-vp548/`, branch **logging/ai-decision-logger**, HEAD **f816cee1961bc440d855ec188abad5650c183ba3**. Neither identity selects a running DLL or effective loaded database. No gameplay, telemetry or schema source was changed. Build/runtime validation: **NOT_TESTED**.

`VERIFIED_IN_SOURCE` below describes the selected baseline or, explicitly, the selected telemetry implementation. Proposed hooks are design, not existing instrumentation. Historical building/wonder owners were the investigation maps; their unknown exact recovered checkout prevented claiming equivalence by release-only diff. Their detailed assigned surfaces were checked in 5.4.8. Established Task 1U/2U selector, unit/proxy, flavor and application contracts were reused. Transitive strategic, religion and policy histories stop at explicitly identified consumed native outputs; the six building value helpers themselves are decomposed. Unknown effective row values and future runtime behavior are separately qualified.

The numbered sections form one contract. Linked catalogs are normative appendices, not optional background. If a specialist recommendation conflicts with a logging choice here, this coordinator contract governs the proposed implementation; its source formulas remain authoritative. Existing canonical owners retain their historical sections and route here for this bounded current expansion.

## 1. Current-source decision map

```mermaid
flowchart TD
 T[Player turn] --> BC[Best-wonder-city assignments]
 T --> H[ChooseHurry city nominations]
 H --> EH[DoHurry spending consideration]
 EH --> A[Investment or immediate purchase]
 T --> WS[Specialization dirty / choose-new-wonder]
 WS --> DW[Desired-wonder choice]
 T --> SP[Spaceship / Protocol allocator]
 SP --> Q[Native queue application]
 DW --> DS[Stored desired building and total weight]
 BC --> BF[Persistent per-city class flags]
 BF --> DW
 BF --> B[Building sanity]
 DS --> B
 DS --> W[AI_chooseProduction wrapper]
 W --> P[Protected current production: return]
 W --> D[Desired wonder / Engineer direct start]
 D --> Q
 W --> CP[ChooseProduction mixed contest]
 CP --> PRE[UNIT / OPERATION / ARMY / BUILDING / PROJECT / PROCESS PRE]
 PRE --> B
 PRE --> PP[Project / process sanity]
 B --> FINAL[Duration and sorted competition]
 PP --> FINAL
 FINAL --> FB[Empty survivor list: raw PRE fallback]
 FINAL --> S[Continuation / victory / defense / weighted choice]
 FB --> S
 S --> Q
 Q --> C[Later production / process effects / completion]
```

| Trigger → root | Candidate generation → scoring → selection | Application/state and authority |
|---|---|---|
| City initialization, automation/control change, empty/process/dirty production, queue finish/removal, specialization interruption → `ChooseProduction` only after wrapper permits it | Native class admission → sanity → duration → mixed final contest | `pushOrder` recheck, later production. [Shared integration](non-unit-production/shared-selector-bypasses.md), [admission](non-unit-production/admission-callers.md). |
| Economic city nomination → `ChooseHurry` | Purchase legality → raw affinity → duration → sanity → building progress heuristic → shared weighted nomination | Returns nominee; later player economic loop may spend. Investment changes cost/state; immediate purchase creates building. [Hurry interfaces](non-unit-production/hurry-interfaces.md). |
| Player specialization `m_bChooseNewWonder` → proposed `ChooseDesiredWonder` root | City × concrete building entries with best-class flag → accumulated player wonder seed × started multiplier → duration → building sanity → weighted choice | Writes desired building, clears choose flag; successful list sets total pre-cutoff wonder weight by reference. No order. [Wonder roots](non-unit-production/wonder-roots.md). |
| Player turn `SetBestWonderCities` → proposed `AssignBestWonderCity` per eligible concrete-building occurrence | World/national predicate + unique-override gate → owned cities → `canConstruct` → sanity(1000, no-best, ignore-situational) → started ×10 → turns subtraction → stable maximum | Writes class flags. Each eligible outer building occurrence is separate even when another concrete building shares its class. No order. [Wonder roots](non-unit-production/wonder-roots.md). |
| Player spaceship/Protocol controller, wrapper direct start, purchase/emergency/free/manual/script APIs | Procedural/native paths; some do no shared scoring | Separate bypass/state/action observations, section 11. Do not synthesize a city contest. |

## 2. Candidate-class taxonomy

`isWorldWonderClass`, `isTeamWonderClass`, `isNationalWonderClass` test the respective `BuildingClasses.MaxGlobalInstances`, `MaxTeamInstances`, `MaxPlayerInstances` **!= -1**. Zero also classifies. `isLimitedWonderClass` is their OR, so it is **not a fourth disjoint class**. Predicates can overlap. `NoLimit`, `ExtraPlayerInstances`, and per-city cap Defines are separate controls. [Native classification and caps](non-unit-production/admission-callers.md).

| Native class | Normal production | Desired-wonder path | Best-city assignment | Special scoring/application |
|---|---|---|---|---|
| Ordinary: all three max predicates false | `BUILDING`, if native legal and positive cached affinity | No normal wonder-cache coefficient; no explicit classification gate in chooser, so actual best flag/cache govern | Not enumerated by controller | Full building sanity; `ORDER_CONSTRUCT`. |
| Civilization replacement/unique | Concrete entry must equal civilization mapping in native player `canConstruct`; no separate buildable kind | Cache uses concrete building; chooser loops **all** definitions and tests class flag, without `canConstruct` | Nondefault entry checks class override, not equality to exact mapped entry; city legality then checks exact mapping | Final unique bonus checks class override status, not candidate equality. Same `ORDER_CONSTRUCT`. |
| World: global != -1 | Building candidate; automation/puppet/city-cap gates | Cache populated; chooser still depends on flags | Yes | Small noncapital gate; religion/free-unit gates, resource-on-wonder bonuses, best city/desired/race terms; `ORDER_CONSTRUCT`. |
| National: player != -1 | Building candidate with player/making/prerequisite caps | Cache populated | Yes | Small noncapital, best city, lower desired bonus; `ORDER_CONSTRUCT`. |
| Team-only: team != -1 and other two == -1 | Building candidate with team/making/city caps | Wonder cache includes it; current controller does not assign new best flags to it, so chooser ordinarily lacks flag admission | No for team-only predicate | Small noncapital gate; skips world/national-only best check and desired bonus block; `ORDER_CONSTRUCT`. Restored/nonstandard flags must be observed, not assumed false. |
| Limited/overlapping/custom cap cases | Predicate OR; human automation excludes it; branch precedence and native legality apply | No separate limited-only category outside OR; follows actual max predicates and flags | World/national membership only | Existing text logs using global/player caps do not establish native class identity; recover static predicates from GameDB. |
| Project | `PROJECT`, `canCreate`, positive seed; puppet limited-project exclusion | No | No | Project catalog, current/victory override; `ORDER_CREATE`. |
| Process | `PROCESS`, production-rate/empty-PRE boundary, `canMaintain`, positive seed or defense seed100 | No | No | Process catalog, turns literal1, top defense override; `ORDER_MAINTAIN`. |

Religion, defensive and courthouse-like buildings are fields/branches of concrete `BUILDING`, not additional candidate kinds. Do not add repeated classification columns recoverable from object Type and matching GameDB.

## 3. Exhaustive building-sanity catalog

Normative direct catalog: [b001–b035](non-unit-production/building-sanity.md). Required subordinate catalogs: [yield y/yc sites](non-unit-production/building-yields.md), [religion r, grand strategy gs, policy pol, basic bs, trait tr sites and control ledgers](non-unit-production/building-helpers.md). Together these specify direct and delegated arithmetic, early exits, branch order, initialization, overwrites, integer divisions, roots, clamps, runtime inputs and caller flags. Each grouped term's ordered suboperations get distinct stable suffixes in section 13; grouping never licenses replacing several native mutations with one opaque aggregate.

The direct pipeline is input/city/danger gates → `sqrti(10*V)` → small-city/class/religion wonder gates → wonder desire/best/race → quest/trade/geography/resource/happiness → defense and supply scaling → investment/courthouse/unlock/claim/corporation/training → Basic + era-scaled Grand Strategy + Policy → each yield helper + Trait with caller transformations → maintenance gate → Religion → wartime multiplier → era/chain and class-override bonus → bonus acceptance and return.

Crucial semantics: building acceptance requires **bonus >=1**, not merely positive compressed seed plus bonus. `SR_UNKNOWN=0`, `SR_IMPOSSIBLE=-1`, `SR_MAINTENANCE=-3`, `SR_STRATEGY=-4`, `SR_USELESS=-5`. `sqrti(i)` is `int(sqrt((float)abs(i)))`, not an arbitrary exact-integer square root; multiplication/abs overflow is not corrected by telemetry. Most scores are signed `int`, divisions truncate toward zero at each written step; fraction truncation is numerator/denominator integer division. Do not widen, reorder or rebalance native arithmetic in logging work.

The helper catalogs preserve source quirks including the duplicate Long Count term, local Great Work gate reading a global value, nested specialist-yield iteration, first specialist-slot count multiplication, and native policy/religion weighting. They are observations, not fixes. A manager's consumed output is logged at use; rebuilding the manager or all its history is outside this decision boundary.

## 4. Project catalog

Normative [project pr catalog](non-unit-production/projects-processes.md). It includes the flavor cache, admission, all project-sanity operations, victory/control dependencies, native duration and `ORDER_CREATE` lifecycle. Project entries are concrete project objects, not building-class proxies. Its native limited predicate is global OR team max != -1; player maximum alone is not the puppet limited-project test (classification clarification in appendix). Preserve both direct sanity result and later mixed competition value; current project continuation and victory override are selection controls, not scorer bonuses.

## 5. Process catalog

Normative [process pc catalog](non-unit-production/projects-processes.md). It includes ordinary conversion valuation, production inputs, defense branches, League reward tiers/capital evaluation, building/unit reward proxies, gates and every ordered score operation. Unit sanity internals reuse the established [unit catalog](units/production.md); the process proxy's fixed seed/context and parent association belong to the process catalog. A reward building is not an independent final building candidate. Literal duration1 is a chooser convention, not completion in one turn.

## 6. Desired-wonder catalog

Normative [w001–w006 and lifecycle](non-unit-production/wonder-roots.md). Required persisted operation suffixes: `w001.init`, `w001.city_production`, `w002.best_flag`, `w003.turns`, `w003.cache_seed`, `w003.started_multiplier`, `w004.duration`, `w005.sanity_return`, `w006.total`, `w006.cutoff`, `w006.draw`, `w006.return`, `w006.state_write`. Repeat per native city/building occurrence where applicable.

Place the desired root in the caller `CvCitySpecializationAI::DoTurn` choose-new-wonder block, immediately before its existing ChooseWonder call, and end it after the desired/reference-weight/choose-flag native writes. ChooseWonder and its scorers attach nested frames; they do not create a second root.

The chooser has **no direct canConstruct, civilization mapping or IsWonder gate**. It tests best-class flags while looping all definitions. Cache population is a separate IsWonder-filtered producer. Use the real stored seed; `FlavorUpdate` accumulates full current nonnegative recipient vectors without reset. Desired evaluation runs duration **before** sanity with `(noBest=false,free=false,ignoreSituational=true)`. Started stored production multiplies seed by25 even when not current queue. Native raw cost/raw production duration differs from final-city turns. Empty/nonpositive choice returns `NO_BUILDING` without replacing the reference weight, so the caller may retain a stale previous total. Observe actual stored writes; never report selected-candidate score as total.

## 7. Best-wonder-city catalog

Normative [wc001–wc006](non-unit-production/wonder-roots.md). Required operation suffixes: `wc001.class_gate`, `wc002.unique_gate`, `wc003.puppet_gate`, `wc003.can_construct`, `wc003.sanity_return`, `wc004.started_multiplier`, `wc004.turns_penalty`, `wc005.order`, `wc005.winner`, `wc005.flag_true`, `wc005.flag_false`, `wc006.spread`.

Coordinator spot-check of `CvPlayer.cpp:47931–48050` establishes a stronger invariant than the historical intended batching model: `allScores` begins empty; each outer concrete-building iteration adds **at most one class**; assignment erases every collected class before the next iteration. Therefore the subsequent spreading loop has **no remaining candidate entries on this native path**. Document `score -= score/4` and its signed truncation, but do not emit a fictional penalty or move assignment outside the building loop. The different class variables in true/false flag writes coincide under that invariant. Preserve actual writes and outer occurrence anyway. With no candidates the old flags are not cleared. Multiple concrete entries of one class can overwrite assignments sequentially.

Stable ascending city sort followed by `.back()` selects the **last inserted tied city**. Sanity rejects only `<0`; zero can survive assignment scoring. Started/current score is ×10, then subtract `50*nativeTurns`, retaining negative scores. Team-only classes do not participate. `FindBestWonderCity` returns its still-null local even when a best flag matches (`CvCitySpecializationAI.cpp:963–983`, coordinator spot-checked). Observe the returned NULL and downstream default; do not fix it.

## 8. Shared selector integration

Reuse [current city-production §§7–12](city-production.md#7-duration-reweighting) and [unit common-selector contract](units/production.md#10-final-pool-cutoff-and-selection). The bounded [non-unit integration appendix](non-unit-production/shared-selector-bypasses.md) owns exact sites and bypasses. No reimplementation of CvWeightedVector/CvSeeder is required.

Normal PRE insertion order is special operation, army, ordinary units, buildings, projects, processes; stable descending sorting preserves that insertion order on ties. Positive sanity survivors undergo native duration, then final stable sorting. A positive sanity result can duration-truncate to zero and still occupy the final vector. If survivor vector is empty, restore sorted **raw PRE**, without sanity or duration; native PRE admission failures cannot return. PRE, POST and actual FINAL list are distinct.

Rank scan stops below `bestWeight/2`. Current eligible unit/project, or enabled victory project, wins at its first qualifying encounter; process has no inertia. Ordinary building persistence usually occurs in the wrapper before this contest, not through this band. Without scan winner, top positive-DefenseValue process under VP wins deterministically; otherwise use existing cutoff chooser. Integer cutoff is highest×clampedPercent/100, inclusive. Native production seed `0x0e36d18b.mix(cityID)` and desired seed `0x97d85ba6.mix(playerID).mix(numWonders)` are separate contexts; observe actual draws, never call RNG for diagnosis.

Reuse existing SelectionMode, winner and OrderOutcome fields. `PoolIndex` is the final source-list index only for native cutoff-admitted entries, otherwise -1; it is not a universal final rank. Add one root-level final-list order term per member when needed for exact below-cutoff/tie reconstruction; do not change PoolIndex semantics. Keep threshold/draw/control at root scope, not duplicated into every candidate.

## 9. Building-sanity caller matrix

The normative [15-site exact caller matrix](non-unit-production/admission-callers.md#complete-direct-caller-matrix-checkbuildingbuildsanity) resolves both overloads and defaults. Flags are `(noBest,free,ignoreSituational)`:

| Semantic caller | Seed/context | Flags | Detailed production telemetry |
|---|---|---|---|
| Normal city | Positive cached PRE, before duration | F,F,F | Existing ChooseProduction root. |
| Hurry building | Duration-adjusted affinity | F,F,F | Existing ChooseHurry root; nomination only. |
| Desired wonder | Accumulated player seed, ×25 if stored, duration first | F,F,T | New independent player root. |
| Best city | Fixed1000; legality first | T,F,T | New assignment root, city candidate. |
| Recursive free building in Basic | Fixed30, mapped free building, inherited supplied snapshots | T,T,F | Nested evaluation only under admitted parent root. |
| League-process reward building | Actual process reward seed, capital city/snapshots | F,F,F | Nested under parent PROCESS, not a new Candidate. |
| Policy five free/building estimators | 10, 10, 10, 10×quantity, 15 | T,T,T | Excluded; no autonomous production root. |
| Policy branch | Fixed50 with supplied snapshots | T,T,F | Excluded. |
| Advisor | Advisor assembled flavor seed | F,F,F | Excluded. |
| Belief player valuation | Follower/nonfollower6/1, or25/2 in alternate condition | holyCityMissing,T,T | Excluded. |
| FaithBuildingAvailable evaluation | Fixed10 | F,T,T | No autonomous score root; direct applied faith purchase remains action observation. |

A shared function hook must require an admitted evaluation frame. Ambient root alone must not accidentally classify a policy/advisor call as normal building scoring. Record actual eval city, seed and flags at entry; convenient overload constructs fresh snapshots whereas fast overload uses caller-supplied snapshots.

## 10. Flavor and static-data reconstruction model

[Cache audit](non-unit-production/flavor-cache.md) and [static provenance](non-unit-production/static-data.md) are normative. Current sparse flavor tables are not complete signed-vector snapshots and are not the older component/product tables. A city cache rebuild resets all four production caches, then sums `coefficient(object,f) * max(0,signedLatestCity[f])` using each actual callback multiplier. Specialization can change latest without rebuilding; use the **consumed generation**.

| Candidate/context | Currently observed | Reconstructible only with prerequisites | Static only / runtime missing | Task3B addition |
|---|---|---|---|---|
| Building | Retained InitialWeight and one city FlavorStateID | Sparse transitions + observed valid baseline/rebuild + matching Building_Flavors | Coefficients/classification static; exact consumed multipliers can be missing after load/late recording | Frozen native callback inputs, emitted sparsely at active root consumption; actual scalar always retained. |
| Project | Retained seed, same city cache generation | Same conditions + Project_Flavors | Native current project/cost/progress/runtime modifiers are separate from DB base cost | Same sparse city cache snapshot mechanism. |
| Process | Retained seed, possibly overridden100 | Same conditions + Process_Flavors; defense override identified | Actual production/rates/reward state runtime | Same vector plus explicit defense seed override and direct score inputs. |
| Desired wonder | Currently no root/cache scalar | Current latest vector alone **cannot** reconstruct accumulated native cache | Building_Flavors/IsWonder static; callback history and restored recipient missing | Direct consumed cache scalar; optional complete cumulative multiplier shadow contract below. |
| Best city | No current root; fixed1000 known in source | Seed is literal, no flavor product | Runtime sanity, progress/turns and flags | Root and native score terms; mark flavor N/A for the fixed seed. |

Do not log repeated DB coefficients, every building field, or static classifications. Match recording to effective GameDB/build/mod/load identity externally. The reference DB is **not certified VP5.4.8 runtime data**. Source-defined defaults and observed reference DB values retain separate evidence labels. Native legal-query bool is runtime evidence; prerequisite rows alone cannot prove it.

## 11. Bypass and short-circuit map

[Shared bypass source map](non-unit-production/shared-selector-bypasses.md) and [acquisition map](non-unit-production/hurry-interfaces.md) provide exact sites, flags, selection and native side effects. These are exhaustive **native path families in the assigned production boundary**, not every arbitrary mod script's logic.

| Path | Avoided stages / actual effect | Task3B observation |
|---|---|---|
| Wrapper preserves current building/wonder, spaceship-part unit or enabled Protocol project | No city contest. Wonder preservation requires interruption permissions; space/Protocol controller owns those items | Sparse `ProductionBypass` Decision only when wrapper actually returns for one of these reasons; no alternative candidates/score. Term identifies protected object/flags, mode PROTECTED_CURRENT, outcome PRESERVED. |
| Strategy early combat-unit/world-wonder guard | Root can begin but no candidate contest | Keep existing root; explicit guard Filter/Term and NO_CONTEST mode, not a selected alternative. |
| Direct desired wonder/Engineer gate | No PRE/sanity/duration/draw; Engineer possession is a gate, not expenditure. Push CONSTRUCT with pop=false, append=false | Separate `DirectDesiredWonder` Decision only on this branch; native gate inputs and proposed winner, generic queue outcome. Do not wrap ordinary delegation in a second root. |
| Player spaceship/Protocol allocator | Player controller can clear/retain/resume/assign; Utopia uses CREATE; space parts use TRAIN. Existing part/Utopia queue is protected later | `VictoryProductionAllocation` player root on actual allocation entry; state/control Terms at existing helper outputs; sparse cancellation/proposal/result Events with target city. Observe project-city minimum-turn calculation at existing evaluations. Space-unit scheduler is a consumed producer boundary, not a new unit audit. |
| Current-production continuation | Rank scan can bypass weighted draw; still clears/reinserts through normal strategy push | Existing Decision mode/winner/queue outcome; control Term with actual compared score/band. No second Decision/Event. |
| Valid victory-prerequisite project | First qualifying in-band project overrides draw; source test is VictoryPrereq plus game victory validity | Existing VICTORY_PROJECT_OVERRIDE mode; one observed control site. No new scorer. |
| Top defense process under VP | Overrides draw only if top process has positive DefenseValue | Existing DEFENSE_PROCESS_OVERRIDE plus actual predicate; keep defense seed100 and scorer separate. |
| Empty POST → raw PRE | Bypasses sanity results and duration; admission remains | Existing RAW_FALLBACK summaries, measured rejection separately; no invented sanity pass. |
| ChooseHurry nominee | No queue/spending in city chooser | Existing root; add building terms/progress sites and explicit NO_NOMINEE summary on actual empty return. |
| DoHurry investment | Charged setter changes required cost, no creation/order insertion | Reuse existing linked BUILDING_INVESTMENT Action. Do not add setter event or construction order. |
| DoHurry immediate creation | Charged CreateBuilding, cooldown/hooks/cleanup | Reuse existing linked BUILDING_PURCHASE Action; failure does not imply no debit. |
| Generic PurchaseBuilding GOLD | Native recheck; investment can prepend missing construction; noninvestment creates | Existing Action exactly once; usually origin0. |
| Faith/direct/manual/network/Lua PurchaseBuilding | Independent procedure, no ChooseHurry building root | Existing BUILDING_PURCHASE/FAITH or GOLD Action origin0. No parallel root merely to name caller. |
| Emergency defensive building | Direct legality/budget/debit/CreateBuilding, bypasses PurchaseBuilding; function return false is not success | Add one existing-style Action around real create; Success only on CreateBuilding true. No duplicate ProductionEvent. |
| Free annex courthouse investment | Free setter; currency NONE, no selector | Existing BUILDING_INVESTMENT/NONE Action origin0; no new telemetry. |
| Free buildings / native effect setters / scripts creating buildings directly | Not AI production candidates; no construction scoring is implied | No new global setter instrumentation. Existing completion/action paths stay; arbitrary script-created building history outside this decision audit is explicitly unavailable. |
| Project completion / ordinary process maintenance / stockpile cap | Later lifecycle, no persisted decision lineage | Reuse existing successful project/building PRODUCTION_COMPLETED events origin0. No fake process completion; maintain activation is queue acceptance, later stockpile removal is a distinct native cap boundary. |
| Advisor, policy, belief estimator / unused RecommendProject helper | Shared scoring helpers without admitted production decision | No new production root/rows. A definition without callers is not active bypass evidence. |

Hurry has two native callers: economic GOLD with buildings allowed, and religion `ChooseHurry(true,true)` which is FAITH **unit-only**. Direct faith building choice therefore must not be labeled a building Hurry evaluation. Investment setter comment about “one turn” means an actual clamp to **stored whole production+1 point**; subsequent normal tick can complete in the same game turn. See maintained Hurry owner for timing, not a new timing redesign.

## 12. Current telemetry gap matrix

Assessment is source capability of **f816cee**, not an old stats.db or a certified runtime sample. D = DIRECTLY OBSERVED; R = RECONSTRUCTIBLE with identified matching static inputs; P = PARTIALLY RECONSTRUCTIBLE; N = NOT OBSERVED; — = NOT APPLICABLE. D assumes corresponding master/subordinate option enabled and retained evidence. A missing row never proves a false native condition. The matrix uses the requested twelve dimensions; BUILDING covers ordinary/unique/all wonder predicates inside final city production.

| Dimension | BUILDING | PROJECT | PROCESS | Hurry building | Desired wonder | Best city | Existing purchase/investment | Direct controller/bypass |
|---|---|---|---|---|---|---|---|---|
| candidate-set | P | P | P | P | N | N | — | N |
| eligibility | P | P | P | P | N | N | P | N |
| score-terms | N | N | P (unit proxy only) | P (changed duration only) | N | N | — | N |
| flavor-values | P | P | P | P | P (player signals, not cache history) | — | — | — |
| direct-inputs | P | P | P | P | N | N | P (object/currency/result) | N |
| intermediate-score | P | P | P | P | N | N | — | N |
| final-score | D | D | D | D | N | N | — | N |
| threshold-cutoff | R/P | R/P | R/P | R/P | N | — | — | — |
| selection-behavior | P | P | P | P | N | N | — | N |
| selected-candidate | D | D | D | D | N | N | — | N |
| rejection-reason | P | P | P | P | N | N | P | N |
| application-state | D (queue, completion unlinked) | D (same) | D (queue only) | P (nomination + later covered actions) | N | N | D for covered APIs; emergency gap | N |

Candidate-set is partial because PRE membership is observed but native admission exclusions are not exhaustively retained. Eligibility is partial because admission pass is implied by a retained candidate, not individual native clauses. Final score is D for retained final competition/fallback entries; non-unit sanity-rejected shells do not currently prove their exact sentinel. Threshold is reconstructible from effective handicap plus observed final list, with actual included source indices observed; exact below-cutoff stable order and threshold control are not fully recorded. A winner does not make all selection arithmetic observable. Purchase APPLIED means the native creation/investment postcondition, not a complete treasury/refund ledger.

| Family | Missing evidence | Minimal addition / reason |
|---|---|---|
| Final BUILDING | Ordered direct and six-helper arithmetic; exact sentinel/context; relevant runtime operands; cache-origin limits | b/y/yc/r/gs/pol/bs/tr Terms + exact return/filter; caller frame; sparse consumed cache inputs. A total cannot explain arithmetic. |
| PROJECT | Direct score operations, early-return control/victory city class, generic resource/happiness inputs | pr Terms plus actual returned sentinel; existing generic candidate and queue hooks reused. |
| PROCESS | Modifier/yield chain, percent vs additive League mode, reward tier/loop keys, building proxy, defense seed/cache distinction | pc Terms and parent aggregation; extend existing unit-proxy association without duplicating its t terms. |
| Hurry building | Same building internals plus duration-before-sanity and progress calculation; no-nominee ambiguity | Same b/helper terms under HURRY frame; named progress terms; explicit actual empty summary. No new Hurry tables. |
| Desired wonder | Entire independent root; city/building occurrence identity; accumulated seed, duration, sanity, total/cutoff/draw/state write | New player-root admission using seven tables, w Terms and generic weighted observer. City FlavorStateID is not player-wonder provenance. |
| Best city | Independent assignment, city candidates/ties/flags/turns; stale state and duplicate-class occurrences | Per concrete-building occurrence root and wc Terms; city object identity contract. No nonexistent spreading execution. |
| Purchase/direct | Emergency CreateBuilding observer; no-nominee distinction; existing events otherwise sufficient | One new Action wrapper for emergency. Preserve current nomination/consideration/applied separation. Full player spending skips are not necessary to reconstruct building scores and are not Task3B expansion. |
| Wrapper/controller bypass | Protected/direct branch and cross-city queue results | Sparse admitted bypass/controller roots and exact native action outcomes; no globally duplicated push/completion logging. |

## 13. Proposed logging contract

### Existing tables and root contract

Retain `AIProductionDecision`, `AIProductionCandidate`, `AIProductionTerm`, `AIProductionFilter`, `AIPlayerFlavorState`, `AICityFlavorState`, `AIProductionEvent`. [Current fields, exact bind order and API signatures](non-unit-production/telemetry.md) are normative. Current `Scope::Begin` admits only ChooseProduction/ChooseHurry; `Arithmetic` accepts unit accumulator names and numeric site is discarded. New operations require logger domain/API extensions, not calling those APIs with unsupported labels and assuming they persist.

New DecisionType strings: **ChooseDesiredWonder**, **AssignBestWonderCity**, **ProductionBypass**, **DirectDesiredWonder**, **VictoryProductionAllocation**. Existing ChooseProduction/ChooseHurry keep their existing behavior. New player roots include `player=<native PlayerID>` in DecisionTrigger and use FlavorStateID=-1 unless an actual applicable city-cache state was consumed; they skip city queue-head capture; summary City is empty, production before/after empty, OrderOutcome=NOT_APPLICABLE. Assignment root DecisionTrigger uses `SET_BEST_WONDER_CITIES|building=<Type>|class=<Type>|occurrence=<native outer index>`. It ends with selection/state outcome, not a queue result. No-choice assignment retains an explicit `wc005.no_assignment` marker; previous flags remain native state.

Best-city candidate: `BuildableKindName=WONDER_CITY`, `ObjectType=CITY:<native CityID>`. The selected object is the city, so WinnerObjectType needs no WinnerCity column. Candidate City is display name; canonical object is player-scoped city ID. Desired candidate: `BuildableKindName=DESIRED_WONDER`, canonical `ObjectType=BUILDING:<Type>|CITY:<id>|OCC:<native occurrence>`. This preserves duplicate building occurrences across flagged cities, while actual selected desired state is building-only; root `w006.return` reports that actual building. `ParentObjectType` contains actual building Type for related terms. The in-memory candidate key/resolver must accept these canonical identities rather than treating native building integer alone as globally unique. Normal class candidates retain existing kinds and ObjectType=GameDB Type.

For desired selection, retain a diagnostic insertion record `(building, city, occurrence, finalWeight)` at each native insertion. After native stable sort, map each sorted `(building,weight)` occurrence to the earliest unmatched insertion record with that same pair. Stable native ties make this deterministic. Bind final-source index to canonical identity before the existing weighted call, and map its actual callback index to the selected pair. Do not infer city from the returned building alone or run another draw/sort/scorer on native state.

No implicit lineage from adjacent IDs or same turn. Actual desired Type/best flag/dirty state read by a scorer is logged at consumption. Optional known same-run producer DecisionID may be a named LINK Term; unavailable after load means unknown, not fabricated. No persistent diagnostic queue lineage or save-format change is requested.

Root finalization values are fixed: ChooseDesiredWonder uses SelectionMode WEIGHTED or NO_CHOICE and ProposedAction SET_DESIRED_WONDER; AssignBestWonderCity uses BEST_CITY_MAX or NO_ASSIGNMENT and ProposedAction SET_BEST_WONDER_CITY; ProductionBypass uses PROTECTED_CURRENT, ProposedAction NONE, OrderOutcome PRESERVED and no selected alternative; DirectDesiredWonder uses DIRECT_DESIRED_WONDER and ProposedAction QUEUE_CONSTRUCTION; VictoryProductionAllocation uses PLAYER_ALLOCATION and ProposedAction ALLOCATE_VICTORY_PRODUCTION. New roots preserve an explicit no-result summary where their source branch actually ran; option/player suppression still emits nothing. Native states and outcomes are separate from these descriptive strings.

### Evaluation frame and stable sites

Add a logging-only nested evaluation frame with root candidate identity, actual subject kind/Type, evaluation CityID, caller enum, actual input/flags, per-root evaluation ordinal, parent ordinal/site, and current loop keys. The frame restores prior context on **every** return and recursive call. It does not allocate another DecisionID. Process capital proxies and free-building recursion remain under the parent candidate; they must never overwrite a final competitor's identity. All helper terms inherit parent root/candidate and put actual nested subject in ParentObjectType.

Persist **Step** as `BUILDING:bNNN`, `BUILDING_YIELD:yNNN`, `BUILDING_YIELD_CONTROL:ycNNN`, `BUILDING_RELIGION:rNNN`, `BUILDING_GS:gsNNN`, `BUILDING_POLICY:polNNN`, `BUILDING_BASIC:bsNNN`, `BUILDING_TRAIT:trNNN`, `PROJECT:prNNN`, `PROCESS:pcNNN`, `WONDER:wNNN`, `WONDER_CITY:wcNNN`. Existing t/shared labels remain untouched. Every grouped row's separate ordered operations get suffix `.01`, `.02`, … **in the catalog's written native-operation order**; the specialized w/wc readable suffix tables take precedence. Subdivision is mechanical, not permission to invent new scoring stages. Documentation-only gates/aliases/dead-code entries get no hook. y029 is reserved NO_HOOK.

Reason begins `ctx=<caller>;eval=<n>;parent=<n>;eval_city=<id>` followed by actual named indices (`yield=`, `resource=`, `class=`, `unitcombat=`, `domain=`, `belief=`, `strategy=`, `league=`, `reward=`, `tier=`, `inner_yield=`, etc.). Caller tokens are NORMAL, HURRY_GOLD, DESIRED_WONDER, BEST_WONDER_CITY, FREE_BUILDING_PROXY, PROCESS_BUILDING_REWARD, PROCESS_UNIT_REWARD. No raw pointer addresses. For compound conditions preserve actual short-circuit subset; do not evaluate skipped operands to fill logs. A nested helper scope requires one of these admitted caller frames; unrelated policy/advisor estimators remain inert.

### Term field semantics

| Family / native hook | Root / kind | Before → Operand → After | Emission / rejection |
|---|---|---|---|
| b and helper mutations, pr/pc/w/wc arithmetic | Matching root; root candidate preserved | Target's exact before → actual RHS addend/factor/divisor → native after. Target names native accumulator semantic bucket; VariableName native variable | Changed accumulator operations; initialization/return once per retained evaluation. Preserve every sequential division/overwrite. |
| Runtime leaves forming compound operands | Same frame/site plus `.input.<name>` | 0 → 0 → actual consumed integer/bool/enum | READ only when native evaluated and needed for material operation/gate. Named getter and parameters in catalog; no separate static DB dump. |
| Root/compression/clamp/floor/return | Same | Actual input/last accumulator → material bound/degree or sentinel → actual output | ROOT/CLAMP/RETURN, explicit site/reason. No invented floating operand cast. |
| Eligibility/context/early return | Same or admission boundary | 0 → threshold if meaningful → actual boolean | GATE for every evaluated runtime-dependent scoring/control predicate, true or false; static GameDB-only field gates and loop-header bookkeeping are documentation-only. Rejection retains exact site, evaluated inputs and returned sentinel. False static yield-table gates need no exhaustive rows. |
| Duration | Existing normal/Hurry, w root | Actual before → native turns → actual after | Existing native helper boundaries; no second pow. Normal candidate stage columns remain; add w/Hurry/context evidence as needed. |
| Hurry progress | ChooseHurry/BUILDING | READ stored100/needed; ASSIGN quotient; multiply then divide with exact after | `HURRY_BUILDING:progress_stored`, `progress_needed`, `progress_quotient`, `progress_multiplier`, `progress_divisor`; no assumed percent conversion. |
| Final list and control | Decision-wide | FINAL_ORDER: before0, operand=native final ordinal, after=actual competition weight; cutoff: before=highest, operand=actual percent, after=cutoff; scan gate: actual candidate/current/victory tests | `SELECTOR:final_order`, `SELECTOR:cutoff`, `SELECTOR:continuation_band`, `SELECTOR:override`; candidate identity on order term, root control once. Existing draw callback reused. |
| Actual weighted/uniform draw | Matching selecting root | Existing DRAW placeholders/metadata convention | Reuse native callback and actual draw; do not add RNG or independently rebuild eligible pool. |
| Best flags and desired state | Player root and corresponding candidate | Actual known prior value if already captured → native assigned bool/Type identity → actual new value; Type identity in Reason/ParentObjectType | ASSIGN at native write/call, not extra setter invocation. For value not previously captured, use documented semantic marker; do not claim measured Before. |
| Frozen city cache input | Active consuming root, pseudo-kind FLAVOR_STATE, ObjectType=FlavorType | 0 → 0 → exact effective multiplier captured at native rebuild | `FLAVOR:city_cache_input`, READ, once per root/state/flavor relevant to represented candidates; signed latest differs from multiplier. |
| Wonder cumulative cache input | ChooseDesiredWonder, pseudo-kind FLAVOR_STATE | 0 → 0 → actual observed cumulative multiplier | `FLAVOR:wonder_accumulated_input`; emit only if complete diagnostic shadow from native reset. Always emit native scalar cache seed and status. |
| Controller and wrapper control | Respective new root | Actual native gate/helper output and minimum-turn update; target-city key in Reason | `BYPASS:<guard>`, `VICTORY:utopia_city_turns`, `VICTORY:utopia_best_city`, `VICTORY:space_city_output`. No extra focus switches, turns queries or allocation calls. |

Before/Operand/After are INTEGER columns. For READ/GATE/RETURN/DRAW they have the explicit semantics above and are not inferred arithmetic. When Before was not natively observed, store -1 with `before_status=UNOBSERVED` in Reason; this status distinguishes an unknown placeholder from a measured negative value. Do not invent a prior state or read a native value again solely to fill Before. Float duration uses actual integer before/turns/after and the audited native float exponent plus matching configuration; no integer-coerced denominator. Fraction inputs use actual integer numerator/denominator where needed and available, static denominators from GameDB, then native truncated result. No arithmetic widening/overflow repair is permitted.

Runtime leaf outputs are sufficient **at separately audited producer boundaries**; they do not claim to reconstruct all prior diplomacy/religion/policy history. Helpers inside the target decision are decomposed by the catalogs. Materialized observation temporaries must use original native types and exactly one evaluation at the original expression boundary; do not change short-circuiting or the order of stateful/expensive calls.

### Filters, retention and flavor

`AIProductionFilter.Rule` uses `BUILDING/<site>/<reason>`, `PROJECT/<site>/<reason>`, `PROCESS/<site>/<reason>`, `WONDER/<site>/<reason>` and `WONDER_CITY/<site>/<reason>`. Distinguish SOURCE_ADMISSION, NATIVE_LEGALITY_FALSE, NONPOSITIVE_CACHE, SANITY_REJECT, CUTOFF_EXCLUDED, ORDER_REJECTED in interpretation. CUTOFF_EXCLUDED is a selector fact, normally derived from final/cutoff rows rather than a duplicate Filter; ORDER_REJECTED is existing application outcome, not a scorer rejection. Telemetry-scope exclusion is not gameplay legality.

Useful default domain is actual PRE-admitted/scored candidates. FILTERS optionally records explicit puppet/automation/ignored/native false/cache<=0 boundaries in the actual native traversal. For native false, constrain named rows to civilization-mapped entries or current/desired relevant objects, and retain broad stage counters for the rest; do not generate a second all-DB traversal. This optional telemetry-domain test uses static class mapping, never a new legality/scoring call. Unmapped foreign replacement definitions are not useful per-object rejection rows. No internal canConstruct clause or Lua-listener attribution is promised: record the existing bool with actual parameters. Missing PRE means not observed admitted, not proof of a particular gate.

New non-unit rejection support retains one compact shell with measured initial seed, actual sanity sentinel, FinalWeight0, PoolIndex-1 and exact SANITY_REJECT reason when terms/filters require it. Inner hard-rejected arithmetic can be discarded as in existing unit policy, but retain rejecting predicate inputs and score needed to explain rejection. A later raw fallback keeps RAW_FALLBACK, SanityWeight=-1 diagnostic sentinel and raw FinalWeight; earlier rejection is not relabeled success. Do not modify unit retention. Retained positive candidates include below-cutoff scored terms; distinguish final list from cutoff membership.

Freeze actual city flavor callback inputs in a small in-memory vector alongside existing observed cache generation. Emit only on admitted relevant root consumption, and only flavor indices with nonzero coefficients for represented objects. No new vector/detail SQL from Reset/FlavorUpdate/startup. Existing sparse state writer gates are separately qualified below. After load before an observed rebuild, `FLAVOR:cache_origin` status UNAVAILABLE with actual scalar; never fill from later latest state. Existing sparse player/city state tables keep their semantics and StateID axis.

Wonder cache recurrence is `W_t[b]=W_(t-1)[b]+sum_f coeff[b,f]*max(0,recipient_t[f])`. For complete **observed-from-reset** origin, maintain a logging-only cumulative effective vector `A[f]+=native callback input` in memory, plus completeness flag. Reset clears it; load invalidates it, because native weights restore without recipient history. At desired root emit relevant A[f] only if complete, otherwise `FLAVOR:wonder_cache_origin=UNAVAILABLE` plus actual seed. No save fields, startup SQL, full building×flavor shadow or gameplay cache fix. This gives useful decomposition without pretending restored history exists.

### Task3B flavor-observation clarification

A bounded follow-up resolved a getter-timing gap in the original hook contract: the chooser reads cached weights, while static coefficients are read in native AddFlavorWeights only for nonzero callback inputs. To obey the no-repeat-getter requirement, Task3B captures **only static coefficient-presence bits** `(kind,object,flavor)` from each existing getter result and reuses that same native result in the unchanged integer product. This is shared GameInfo relevance metadata, not a numeric coefficient/product matrix or per-city shadow. City and wonder runtime input shadows remain O(flavors); no startup SQL, schema or save fields.

Sparse input emission is explicitly the domain of **nonzero frozen effective inputs with a known nonzero coefficient** for a represented object. Zero native callback inputs skip coefficient getters and contribute zero; a missing bit for such an input must not be presented as proof that its coefficient is zero. After native FlavorUpdate, completeness is marked only when the whole flavor loop completed. Consumers use the captured input/presence data and the actual observed scalar seed; they do not call coefficient/latest/cache getters again or recompute products. Conservative load/DB-identity reset may discard presence metadata as well as runtime shadows; resulting origin remains UNAVAILABLE until adequate native callbacks recur. Keeping that immutable metadata would be safe for the same DB, but is not required and must not manufacture cache history.

This is an implementation clarification of sparse observation, not new mechanic archaeology or gameplay behavior. The native loops/getter/loading evidence is maintained in the flavor-cache appendix; current compiled/runtime acceptance remains unperformed.

### Event and application contract

Keep existing `ProductionOrderResult`, `Action::Begin/Success` and `ProductionEvent` paths. Add no duplicate completion, purchase, investment or normal queue event. Summary retains normal STARTED/RESELECTED/REPLACED/REJECTED queue outcomes and actual head. New direct desired root passes its ID to that same outcome path. For cross-city victory controller, extend outcome context to target city (current helper assumes root city); emit `VICTORY_ORDER_CANCELLED`, `VICTORY_ORDER_PROPOSED`, `VICTORY_ORDER_RESULT` with actual order kind/object, currency NONE, Result CANCELLED/PROPOSED/APPLIED/REJECTED and controller origin. Cancellation is observed after actual clear; proposal precedes actual push; APPLIED requires observed accepted native order, not unchanged preexisting head. No extra native push or validation call.

Emergency building uses one Action, normal `BUILDING_PURCHASE`, GOLD, origin0; existing create bool determines Success. Existing annex NONE investment and direct faith/manual APIs need no duplicate rows. Full DoHurry budget skip telemetry is **not required** by Task3B building-score reconstruction and remains the maintained Hurry audit's explicit gap; do not expand into a player treasury framework. Existing considered event is reached, not approved. Missing action is not failure. Completion stays origin0 with no cross-turn causal claim.

## 14. Schema decision

**NO_SCHEMA_CHANGE.** All required semantic values fit existing INTEGER/TEXT fields. Independent player roots require admission/context changes; city candidates use canonical city object identity; duplicate desired city/building occurrences use canonical composite identity; stable sites, eval/loop keys and parent object use existing text fields. No new building/project/process tables, CityID columns, site-ID columns, cache tables or FLOAT columns are irreducibly necessary.

This is not “no logger work”: current kind resolver, in-memory candidate key/context, player-root admission, target allowlist, textual Step dispatch and ParentObjectType handling must be extended. Current ParentObjectType is process-proxy-specific; passing a building integer to it without extending semantic resolution is incorrect. Generic SQLite registration/binding code and seven schemas remain unchanged.

## 15. Implementation-ready hook map

Paths are under `CvGameCoreDLL_Expansion2/`; baseline line anchors are in catalogs, telemetry offsets in the [API audit](non-unit-production/telemetry.md). Do not transplant baseline line numbers blindly into advanced telemetry source.

| File/function | Native boundary / evidence | Logger helper to reuse or extend |
|---|---|---|
| `AIUnitDecisionTrace.h/.cpp` | Player roots, canonical kind/object, eval stack, stable nonunit sites/targets, retained sentinels, sparse flavor consumption | Existing Scope, SetCandidate, Arithmetic, Reject, Event/Weighted/Duration, batches; add domain methods/frames with exact semantics in section13. One writer owns this surface. |
| `CvBuildingProductionAI.cpp::CheckBuildingBuildSanity` both overloads | Input/caller flags, b mutations/gates/return, nested helper calls | Evaluation frame + generic nonunit arithmetic/input/return/filter API. Convenience overload must not produce duplicate scoring terms. |
| `CvCityStrategyAI.cpp::CityStrategyAIHelpers::GetBuilding*Value` six helpers | y/yc/r/gs/pol/bs/tr operations and loop identities; recursive free building | Same frame and generic Term API; child eval frame for recursion, no new candidate or root. |
| `CvProjectProductionAI.cpp::CheckProjectBuildSanity` | pr guards, root, modifiers, victory early exits, resource/happiness, return | Generic Term/reject; no RecommendProject startup root. |
| `CvProcessProductionAI.cpp::CheckProcessBuildSanity` | pc modifier/yields/defense/League/rewards/combine; existing unit proxy | Parent PROCESS frame; nested capital building/unit evaluation; reuse existing unit instrumentation once. |
| `CvCityStrategyAI.cpp::ChooseProduction/ChooseHurry` | Native admission result, seed/defense overwrite, actual sanity return, Hurry progress, final order/cutoff/mode/winner | Existing root/candidate/Duration/Weighted hooks; add observed nonunit return/context and final-order control. |
| `CvCityStrategyAI.cpp::FlavorUpdate` | Actual native effective callback inputs, shared cache generation | In-memory capture only, later root-scoped sparse terms; existing CacheFlavorState semantics preserved. |
| `CvWonderProductionAI.cpp::Reset/FlavorUpdate/AddFlavorWeights/ChooseWonder` | In-memory cumulative callback inputs; w root through actual selection | Player Scope + w/weighted terms; no generic initialization emission. |
| `CvCitySpecializationAI.cpp::DoTurn/FindBestWonderCity` | Actual desired result/reference total/choose flag and lookup result/default | Current desired root evaluation/state Terms; capture actual NULL. No repair. |
| `CvPlayer.cpp::SetBestWonderCities` | Per concrete building occurrence and each actual city score/order/flag | Player Scope; WONDER_CITY candidate; wc Terms; no unreachable penalty emission. |
| `CvCityAI.cpp::AI_chooseProduction` | Only reached protected/direct-wonder branches | Sparse bypass/direct root, existing generic order outcome; normal delegation gets no second root. |
| `CvPlayerAI.cpp::AI_doSpaceshipAndUtopiaProduction`, `GetBestCityForUtopiaProject`, existing spaceship helper output | Controller entry, actual candidate turns/minimum update, returned city set, actual clears/pushes | Player controller Scope + state/control Terms + sparse cross-city Events. Never rerun helper/focus switch. |
| `CvMilitaryAI.cpp::BuyEmergencyBuilding` | Actual CreateBuilding result after native debit | Existing Action, one outcome. |
| `CvCity.cpp::pushOrder/produce/PurchaseBuilding/DoAnnex`; `CvEconomicAI.cpp::DoHurry` | Already generic native outcomes | Preserve existing hooks; extend only direct/controller origin context; no new duplicate setter/completion hooks. |
| `SqliteLogger.*`, schema registration | No new schema requirement | Reuse batching/bind infrastructure unchanged unless strictly required to expose current API; no parallel logger. |

## 16. Expected row volume

Rows scale with actual admitted root/candidates and executed operations, not startup players×all DB objects. A city contest may retain many building candidates, few projects/processes, and repeated helper terms per scored yield. The 180-number yield catalog includes a reserved dead-code slot; it is a site inventory, **not 180 unconditional rows per building**. Other helpers have condition/loop families; beliefs, GS priorities, policies, plots/resources, specialist and building interactions can multiply occurrences. Desired roots score city/building pairs; best roots score owned cities for each eligible concrete wonder occurrence. These are potentially much larger than unit traces even without initialization emission.

Use changed-only accumulator operations, needed runtime leaves, no false static-field gate stream, sparse consumed flavor indices, deferred candidate retention and existing term/candidate batches. No silent truncation if claiming exhaustive evidence. No new detailed SQL at startup/Reset/FlavorUpdate. At f816cee the existing sparse player/city state writers are not active-root gated: positive game database ID, enabled logger and flavor/player options admit a one-time observed baseline and later sparse changes, including cache completion calls. Preserve and qualify that bounded existing behavior; do not claim every current flavor row is root-emitted. New frozen/cumulative-vector persistence occurs only at admitted consumption; diagnostic cache vectors are O(flavors) per city/player, not O(buildings×flavors×players). Filter option remains off by default; whole-DB impossibility reasons are excluded. A static DB value is recovered from matched data, not repeated as anonymous input rows.

Measure candidate rows, retained/rejected terms, filters, flavors, upstream root count and write time per decision and per turn in future runtime validation. Test pregame/frontend latency, first city turn, established empire and late League/wonder-heavy turns separately. Compare transaction counts/batching. If volume is excessive, revisit explicit reconstruction requirements and retention with Sol; do not silently drop required terms or add global producer histories.

## 17. Validation plan

Static/source acceptance for Task3B:

1. Generate a manifest from normative catalog IDs/suffixes with hook location, target and condition. Every executable scoring/control site has hook or explicit documentation-only/no-hook disposition. Reserved dead code is absent. Stable IDs are unique within namespace; all grouped suboperations preserve source order.
2. Compare implementation diff against **current verified telemetry HEAD**, and compare gameplay projection against baseline. No changed native constants, conditions, types, expressions, returns, candidate insertion/sort, native calls, queue flags or RNG order. Logging observations may materialize a once-evaluated native value only at its original boundary.
3. Search/check every new emission for active admitted root and subordinate gate; in-memory cache capture performs no SQL. Unscoped policy/advisor/religion estimators create no score roots. Action coverage remains deliberate sparse exception with existing semantics. Verify all early-return/recursive/capital-proxy contexts restore root candidate correctly.
4. Verify unchanged seven table declarations and bind counts: explicit columns Decision14, Candidate12, Term15, Filter6, PlayerFlavor5, CityFlavor6, Event9, plus logger-added GameId/Turn. No SQL placeholder/bind mismatch; schema registration remains generic. Exercise row-builder/batch API with actual logger-compatible static fixture if available; a fixture is not game runtime.
5. Diff/count existing unit t001–t043/recommendation/proxy hooks and selector callbacks. No removed/duplicated unit terms, no renamed existing Step/Reason interpretation, no new unit scorer call, no change to unit rejection pruning. Preserve process unit-proxy attribution and add exactly one parent contribution.
6. Verify each real purchase/investment/completion has exactly one existing outcome observer. Emergency create adds one, direct controller events only at missing actual calls. No global setter duplicate. Generic normal push count/flags/outcome tests unchanged.
7. Check no helper/native legality/RNG call was added solely to log; no second pow/duration estimate, no new cache rebuild, no focus mutation, no reordering compound short circuit. Review source-sensitive before/operand/after rows against actual types/truncation and corrected project/process initialization order.
8. Parser fixtures replay native integer chains, negative/zero and early-return cases, composite identity/recursive contexts, cutoff/fallback/zero-weight modes, float exponent conversion, unknown/restored flavor status. Assert no false COMPLETE reconstruction.

Then separately compile the actual Windows DLL. Static syntax/mock checks are not COMPILED. Future runtime acceptance needs recorded build/content/options identity and a fresh seven-table DB, never an old recording as authority:

- Normal ordinary/unique/religion/defense/courthouse building survivor, sanity reject, negative/zero cache exclusion and world/national/team predicates; confirm arithmetic and independent native outcome.
- Ordinary building preservation and explicit interruption; direct desired/Engineer branch; no duplicate ChooseProduction root.
- Best-city tie/current/stored/zero/negative score, no legal city/stale flags, duplicate-class definitions where present, NULL FindBestWonderCity; verify no spreading term executes.
- Desired ×25 stored progress, duration-before-sanity/ignore-situational flags, duplicate building occurrences if flags permit, empty choice retaining reference total, actual native draw and state writes.
- Project space/culture early return, generic happiness/resource/siege/repeatable cases; in-band victory/current rank precedence; direct Protocol allocation and push reject/accept.
- Process cache100 defense overwrite, zero-damage rejection, deterministic defense override, ordinary yields/early zero, League 3→2→1 rewards/current+10000/capital and no-capital proxies, percent versus additive combination; ordinary maintain vs optional stockpile removal.
- Raw PRE fallback containing earlier rejected building/project/process, duration-truncated zero final candidate, empty PRE, all-zero uniform draw if reachable without gameplay changes; compare actual list/order/pool/draw.
- Hurry building duration/progress terms; nominee without application; one actual investment and immediate purchase; direct faith/manual purchase, free NONE courthouse, uncovered emergency create success/failure. Independently verify building/investment/gold state and queue; FAILED does not certify no debit.
- Fresh rebuild versus specialization changed without rebuild; same-turn multiple flavor generations; save/load before new rebuild; late observation; player wonder accumulation and unavailable restored history. Show scalar seed when decomposition unavailable.
- TERMS/FILTERS/FLAVORS/master disabled, minors/major gate, frontend/new-game startup, large empire row-volume/performance. Gameplay results/RNG/order must match logging disabled under identical native setup.

## 18. Task 3B implementation decomposition

Use an independent implementation branch/worktree from the intended telemetry lineage; do not edit the baseline or assume local main is a clean base. Preserve existing work and do not commit without explicit instruction. This task implements nothing.

| Sequence / owner | Independent write surface | Contract |
|---|---|---|
| 1. Sol review; one Terra logger writer | `AIUnitDecisionTrace.h/.cpp` | Implement exact generic frame/player-root/pseudo-object/term-target/root-retention API and stable text semantics first. Publish signatures before callers. One writer owns shared logger, schema stays unchanged. |
| 2. Terra scorer implementer | `CvBuildingProductionAI.cpp` | Mechanical b sites/entry/return/caller frame once APIs freeze. No helper rescoring. |
| 3. One Terra city-strategy writer | `CvCityStrategyAI.cpp` | Own six helper catalogs **and** ChooseProduction/ChooseHurry/cache capture/shared-final hooks in this large shared file. Do not concurrently assign its helper and selector sections to competing writers without a prepartitioned patch plan. |
| 4. Parallel bounded Terra implementers | `CvProjectProductionAI.cpp`; `CvProcessProductionAI.cpp` | pr/pc terms; process nested frame/proxy integration; project corrected gate/root order. Each uses frozen shared API. |
| 5. One wonder controller writer | `CvWonderProductionAI.cpp`, `CvCitySpecializationAI.cpp`, `CvPlayer.cpp` | Separate roots, w/wc and native state writes, in-memory accumulation capture. Coordinate CvPlayer serialization/load touch only if diagnostic reset placement is required; no new save fields. |
| 6. One bypass/action writer | `CvCityAI.cpp`, `CvPlayerAI.cpp`, `CvMilitaryAI.cpp`; tightly owned optional `CvCity.cpp` outcome extension | Missing direct/protected/controller/emergency observations; preserve existing generic event count. Shared logger changes go back through its single owner. |
| 7. Separate verification role | Whole diff, site manifest, logger bind/gating/unit/event checks | Read-only verification; repairs go back to implementer. Windows build and runtime follow as separate evidence stages. |

The edits are mechanical only after API and per-site manifest are settled. Terra is suitable for placing native observations from these catalogs; Sol must review root identity, player/city candidate representation, recursive/capital contexts, cutoff/final-list semantics, source arithmetic/order projection, retention/volume, and every shared logger change. Do not let implementers reinterpret the historical wonder bugs or broaden into policies/religion/AI rebalance. No implementation child should begin new mechanic archaeology; a concrete unresolved semantic claim returns to an audit role.

## 19. Uncertainties and blockers

**BLOCKS_IMPLEMENTATION: none for the specified observational extension.** The design records actual native query results and consumed outputs; it does not require an exact internal canConstruct/Lua-listener rejection attribution. That stronger requirement would require additional scope and is deliberately excluded, resolving the admission appendix's conditional blocker. It does not block the agreed useful boundary.

**NONBLOCKING_UNCERTAINTY:** no certified effective VP5.4.8 loaded DB/mod/options snapshot; the historical reference DB has explicit hash and freshness limits. Actual coefficients/Defines/options, runtime listener sets, overflow behavior on pathological inputs and exact runtime startup/performance remain untested. Later validation must identify them; source defaults are not runtime facts.

**NONBLOCKING_UNCERTAINTY:** restored or late-observed city flavor cache origin and accumulated wonder history cannot be recreated by logging current state. Preserve actual seed and explicit UNAVAILABLE status. No implementation may promise complete historical reconstruction for such cases. Whole manager/strategy/policy/religion histories and arbitrary script setter actions remain outside the consumed-output/source-interface boundary.

**NONBLOCKING_UNCERTAINTY:** no Windows DLL compilation or live Civ V validation was performed. Semantic source audit, documentation checks, reference SQLite observations, future compilation and future runtime evidence are distinct. Current source quirks and unreachable spread behavior were documented, not fixed. Cross-turn completion-to-choice lineage remains intentionally unavailable.

### Task 3A handoff validation actually performed

- Both selected source trees retained their exact verified HEADs and clean full porcelain at exit; no C++/schema/gameplay source edits, staging or commits. Existing unrelated audit-repository work was preserved.
- Catalog scan found **865 unique primary IDs** with contiguous expected ranges: b35; y180 reserved (179 active, y029 NO_HOOK); yc133; r17/rg19; gs70/gsg70; pol52/polg64; bs44/bsg55; tr29/trg32; pr24; pc29; w6; wc6. [Machine-readable catalog](non-unit-production/site-catalog.json) maps each primary ID to its documentation line/disposition. These are source-audit/catalog identities, not a claim that 865 implementation hooks already exist or all should emit.
- All local Markdown file/anchor links in the new main/annex documents resolved. Documentation diff whitespace check passed. Numbering/link checks establish document integrity, not an independent proof of every source formula.
- Bounded coordinator spot checks resolved the wonder accumulation/reset and assignment-loop invariant, NULL lookup, project/process gate/root/init order, native limited-project classification, no-annexing queue exception, sparse flavor writer gating, and fraction-table key. Source formulas were not changed to fit old audit assumptions.
- Reference SQLite work was targeted and read-only. No DLL compilation, gameplay runtime, AI/autoplay run or fresh telemetry DB acceptance was performed; those are future Task3B/validation stages.
