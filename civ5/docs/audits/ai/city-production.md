# City Production AI

**Task3A current non-unit expansion:** [implementation specification](non-unit-production-specification.md) owns the exhaustive building/helper/project/process/wonder catalogs, non-unit bypass map and logging design. It reuses this owner’s shared selector and distinguishes gameplay `7307aef…` from telemetry `f816cee…`. Current seven-table schema is in [Task3A telemetry appendix](non-unit-production/telemetry.md); older six-table descriptions below remain historical.

**Current unit specification and telemetry:** [Unit production §§1–16](units/production.md) now provides the readable exact algorithm, formulas and current seven-table Task2U schema at `f816cee1961bc440d855ec188abad5650c183ba3`. This owner's gameplay/lifecycle findings remain applicable within their stated scope. Its six-table instrumentation discussion and “final” review below describe the earlier recorded Task2U snapshots; for current retention, sparse flavor cutoffs and reconstruction limits use [the current telemetry section](units/production.md#current-telemetry). No fresh runtime recording is certified by this documentation update.

## Status

- Target: Vox Populi **5.4.8**, commit `7307aefdf985a4f401a7996a896283557b896e2b`, at `~/civ5/baseline/vox-populi/5.4.8/`.
- Prior-version evidence: detailed VP 5.4.6 Production AI report (`../../reference/production-ai/VP_5.4.6_AI_City_Production_Guide.md`, external evidence); recovered VP 5.2.6 material is historical, not current proof.
- **SOURCE_AUDITED: YES** for the bounded end-to-end pipeline below. Detailed unit terms are owned by [unit production](units/production.md); exhaustive non-unit term provenance remains PARTIAL.
- **RUNTIME_OBSERVED: PARTIAL** — accepted/user-supplied Task 2U observations, with historical gaps described below; no new game run in this consolidation.
- **INSTRUMENTED: PARTIAL** — detailed unit scoring and shared competition/application; not every building/project/process term. Final semantics checked in Task 2U commit `0a7f474d09332596db2860091e16ce7a4c442f44` at `~/civ5/scratch/task-2u-vp548/`. This instrumentation is separate from baseline gameplay source.
- Key symbols: `CvCityAI::AI_chooseProduction`, `CvCityStrategyAI::ChooseProduction`, `CvUnitProductionAI::CheckUnitBuildSanity`, `ReweightByDuration`, `ChooseAbovePercentThreshold`, `CvCity::pushOrder`, `CvCity::produce`, `CvCity::popOrder`.
- Related owners: [flavor architecture](../architecture/flavors.md), [Hurry/purchase/investment](hurry-purchase.md), [operation demand](units/operation-demand.md), [shared queue mechanics](../mechanics/production/queue-and-creation.md).
- **OPEN QUESTIONS:** final telemetry runtime acceptance, pure army-fill filtering intent, effective mod/DB identity, and full non-unit score decomposition. See the bounded questions below.

## 1. Scope and entry points

This owner explains normal city production from invocation through completion, including shared competition between units, buildings/wonders, projects and processes. It consolidates the former `production/city-selection.md`, Task 1U/1U-B selector contracts, Task 2U lifecycle findings and the nearby-version report. Read [flavors](../architecture/flavors.md) for signal origins and [Hurry](hurry-purchase.md) for spending. Those are separate mechanisms.

`AI_chooseProduction()` is the wrapper and sole direct caller of strategy `ChooseProduction()`. `CvLuaCity::lChooseProduction` instead calls the human `CvCity::chooseProduction` notification/UI path. AI majors are the main model; human automation, minors, puppets, barbarians and options alter admission and scoring. Native legality queries remain authoritative for a live city.

The verified pipeline is:

```text
wrapper protection/direct assignments
  → admitted raw PRE candidates
  → category sanity/value
  → duration reweighting → sorted final competition
  → restore raw PRE if all sanity candidates disappeared
  → continuation/victory scan → defense override or cutoff-weighted choice
  → pushOrder recheck/application → normal production/completion
```

## 2. Invocation and reconsideration triggers

The six current source call sites into the wrapper are listed below. Trigger names are final Task 2U diagnostic labels; baseline gameplay has the corresponding conditions without those string arguments.

| Caller | Trigger | Condition/meaning |
|---|---|---|
| `CvCity::init` | `CITY_INITIALIZED` | Initial AI production selection; the caller alone does not prove an empty queue in every reconstruction context. |
| `CvCity::setProductionAutomated` | `AUTOMATION_ENABLED` | Automation change, optional queue clear, then no current production. |
| `CvCity::popOrder` | `QUEUE_FINISHED`, `QUEUE_REMOVED` | `bChoose` and now-empty queue; `bFinish` distinguishes the request, while successful creation separately proves completion. |
| `CvCity::doProduction` | `TURN_NO_PRODUCTION`, `TURN_PROCESS_RECONSIDERATION`, `TURN_DIRTY_RECONSIDERATION` | No production, process head, or choose-production dirty flag, tested in that order for AI/automated production. |
| `CvCitySpecializationAI::DoTurn` | `SPECIALIZATION_INTERRUPT` | Dirty building-producing city with authorized building/wonder interruption. |
| `CvGame::setAIAutoPlay` | `AI_CONTROL_ENABLED` | Human-to-computer takeover with no production or a process head. |

Thus normal production is **conditionally reconsidered**, not an unconditional full contest every turn. Processes trigger reconsideration each production tick. `SetSpecialization` marks production dirty. War authorizes building interruption; city capture and siege authorize both building and wonder interruption through `SetSpecializationsDirty`. Protection can still stop the wrapper before a strategy scope is entered.

## 3. Existing-production protection and interruption

The wrapper preserves spaceship parts and, under `MOD_BALANCE_CULTURE_VICTORY_CHANGES`, Citizen Earth Protocol because the player-level allocator owns them. Existing buildings return early when building interruption is forbidden; wonders also require wonder interruption permission.

This is stronger than top-half inertia. The strategy's building-continuation branch requires `!bInterruptBuildings`, but the normal wrapper returns before reaching it in that case. Ordinary buildings therefore are protected, or explicitly released for a new contest; do not describe their ordinary persistence as the same 50% test used for units/projects.

When building interruption is requested, strategy `ChooseProduction` itself refuses to replace an existing combat unit. It also guards a world wonder when wonder interruption is disallowed. The desired-wonder/Engineer direct assignment can bypass the strategy entirely (section 5).

## 4. Candidate generation and admission

`CvCityBuildable` / `CityBuildableType` identify an item plus its candidate context. `m_BuildablesPrecheck` is the admitted raw list; `m_Buildables` is the sanity-surviving competition.

| Class | PRE admission |
|---|---|
| `UNIT` | Not ignored; native `canTrain(unit, currentlyProducingThisUnit)`; positive unit cached weight. Human automation admits only VP noncombat work-rate civilians. |
| `BUILDING` | Valid definition, not ignored, puppet/automation filters, native `canConstruct` with total building counts/current-continuation context; positive cached weight. Wonders use this class. |
| `PROJECT` | Native `canCreate`, positive cached weight; **puppets skip limited projects before sanity**. |
| `PROCESS` | Enumerate only if raw production is at least 500 hundredths (5/turn), or PRE is empty; native `canMaintain`; positive weight. A positive-DefenseValue process is assigned raw weight **100**, independent of its cache. |
| `UNIT_FOR_OPERATION` / `UNIT_FOR_ARMY` | Separate requests from city operation demand / military army recommendation, with composite wrapper scores (section 13). They are not ordinary `canTrain` enumeration entries. |

Annexable puppets under `MOD_CORE_PUPPET_BUILDING_LIMITATIONS` skip buildings newer than `current era - 1`; while losing money they skip maintenance-paying buildings without positive `DefenseModifier`. Human automation applies the deficit filter and refuses limited wonders. These are PRE filters, which fallback cannot reverse.

An absent candidate is not proof that a specific sanity rejection ran. Earlier legality, zero/negative cache affinity or automation filters can prevent scoring altogether. Full legality depends on player/plot/resource/Lua gates; [unit production](units/production.md#structured-native-legality-contract-548) records the bounded native contract.

## 5. Initial scoring and category value

Ordinary unit/building/project/process cached affinity is a sum of effective city flavor × object coefficient, rebuilt by `FlavorUpdate`. See [flavor cache semantics](../architecture/flavors.md#6-production-flavor-and-cache-interaction). For normal production, ordinary PRE `InitialWeight` is the consumed affinity; it is not the later sanity or final competition score. Special contexts can replace it with a composite/constant. Hurry field capture differs by candidate class (section 14).

All four sanity evaluators start with native `sqrti(10 * input)` compression and then apply different heuristics. There is **no universal marginal economic-value formula** shared by buildings and units. Native `sqrti` converts through float before the integer result; the report's mathematical `floor(sqrt(...))` is an approximation, not exact machine arithmetic near rounding boundaries.

### Buildings: the useful current subsystem model

The 5.4.6 report's layered building model is verified in 5.4.8: compressed seed; structural/situational checks and bonuses; military/defense/infrastructure fit; Basic, Grand Strategy and Policy helpers; per-yield and Trait helpers; maintenance veto; Religion helper; war penalty; late era/prerequisite/UB bonuses. Cost/duration is applied afterward by the city chooser.

Important source-verified families:

- Danger of falling rejects buildings in normal sanity. Small non-capital cities (population ≤6) reject limited wonders. World/national wonders normally require this city's `IsBestForWonder` flag, giving +500 when accepted. Desired-wonder bonuses cap at 1000 national / 1500 world; known rival construction penalizes ordinary world-wonder scoring.
- Building investment adds **1000** in the situational branch. Needed occupation-unhappiness removal adds **5000 × population**. Unit unlocks, prerequisite infrastructure, resources, corporations, happiness/need reduction and policy/trait/religion synergies are independent terms. Do not treat each as another flavor.
- Defense valuation is geographically amplified: the report's ordinary multipliers (peace interior 100%, border/coastal 600%; war interior 250%, border/coastal 1100%; siege +1000 percentage points) remain present. Military training/XP value favors the best military city and can reward existing concentration rather than only the candidate's marginal increment.
- `GetBuildingYieldValue` builds flat, instant and percentage-modifier buckets. Positive flat value is compared with current yield (`100 × flat / max(1,current rate)`); instant yields use era scaling and `max(instant/2, instant/current rate)`; percentage modifiers gain an era-cubed factor before multiplication by current rate. Net-negative buckets are not symmetric negative contributions. The combined positive yield value then uses existing city base modifiers and strategic multipliers.
- At population ≤10, Production ordinary/trait value ×4; Food ordinary value ×10 unless avoiding growth (Food trait value is not ×10); Tourism/GAP ordinary/trait value ÷2. Matching citizen focus multiplies ordinary and trait value ×5. Gold deficit adds urgency to both Gold components and can exempt a building from the bankruptcy veto. Distress flat reduction appears in both Food and Production passes.
- Basic handles non-yield effects and recursive free-building sanity. Policy value is a broad synergy detector scaled by `(era+1)`. Grand Strategy values special victory effects, with caller-side `(era+1)` scaling. Religion is front-loaded by era and founding conditions; **Pantheon-only state religion can contribute** (`GetStateReligion` defaults to including Pantheon). The Religion helper's Faith-loop multiplier affects the belief accumulator built so far, not only Faith-derived effects.
- The war multiplier affects the accumulated **pre-era situational bonus**, not the compressed baseline or late bonuses. Tiny army alone adds 75 penalty even at peace; war can add `50 + city threat` under its narrower `DefenseModifier` check, capped at 99 total. Late `200 × max(1,current era − prereq era)` gives at least +200 even for same-era buildings; prerequisite chain and unique-building bonuses follow. Do not describe all of this as pure old-building catch-up or a penalty to the whole final score.

This preserves the report's actionable valuation model without claiming every field's transitive gameplay implementation was re-audited. [Building valuation](buildings/valuation.md) retains older specialist detail with its original version limits.

### Projects and processes

Project sanity rejects siege, minors and annexable puppets; repeatable projects also reject resistance. Nuclear-enabling projects multiply value by 25 at war / 10 at peace. Space-victory projects concentrate in best/competitive production cities (+5000/+1000 families), boosted by pursuit/homestretch; cultural victory projects use +10000/+5000. Other projects value events, supply, security, resources, happiness and needs. These sanity rejections differ from PRE limited-project filtering.

Ordinary processes scale compressed affinity by a percentage modifier responding to deficient yield, actual conversion, city needs and military pressure. Defense processes value damage/danger/siege; if top in final competition they have a deterministic override. Minors return half the compressed score before the major-civ process logic.

League-project processes sum reward tiers **3, 2 and 1**, rather than estimating their probability; already contributing adds 10000. Their reward accumulator is added to compressed weight rather than used as the ordinary process percentage. The free-unit reward proxy starts from **1500** and, if a capital exists, calls capital unit sanity `(operation=false,purchase=false,free=false)`. It does not consume that unit's flavor cache, recommend a role or create a competing unit. Task 2U calls this diagnostic context `PROCESS_UNIT_PROXY` (-2).

### Wonder and victory controllers outside the ordinary contest

`CvPlayer::SetBestWonderCities` scores legal city/wonder pairs using fixed sanity input 1000, bypasses best-city checking, ignores selected situational branches, multiplies begun/current wonders ×10 and subtracts `50 × turns`. The score map is resolved inside each building loop, limiting the intended cross-wonder diversification. `CvWonderProductionAI::ChooseWonder` uses best-city flags, raw-production estimates, ×25 for existing progress, duration **before** building sanity and near-top weighted selection. Its returned total wonder weight also feeds specialization. `bIgnoreSituational` is a selective mode, not permission to skip all building valuation.

The wrapper can directly start the desired wonder when interruption is allowed, this is the best city and an Engineer-role unit exists; it does not require immediate Engineer expenditure. That call uses `bPop=false,bAppend=false`, unlike strategy winner pushes. It is outside a strategy decision scope in final telemetry.

`AI_doSpaceshipAndUtopiaProduction`, before city turns, assigns/cancels/resumes space parts and Protocol production. Ordinary unit/project sanity defers AI ownership to that controller, and the wrapper protects existing assigned production. These are direct controllers, not merely high-flavor competitors.

## 6. Unit sanity scoring

`CheckUnitBuildSanity(unit,bForOperation,input,bForPurchase,bFree)` combines the compressed input with an ordered `iBonus` accumulator. [The 43 Task 1U term families](units/production.md#t005) remain the detailed owner; producer outputs and operation lifecycle have separate owners. Important families include:

- maturity (fewer than two buildings), puppet/free/purchase/desperate exceptions; upgrade availability; bankruptcy/maintenance; placement; recommended land/naval/explorer counts, with current production removed from relevant counts during non-purchase reevaluation;
- ocean access, strategic resources and aluminum reservation, landmass and force composition, air capacity/roles/carriers and military NEED/ENOUGH flags;
- settlers' expansion desire/settlement quality/skipped pressure; worker improvement demand and separate WANT/NEED additions; reachable workboat resources; archaeologist, diplomat and trade demand;
- war/threat/domain, tiny army/navy and siege, best military city, promotions/uniques, religion and completion yields; operation support bonuses and current-combat-unit inertia.

Operation-tagged sanity is not blanket exemption from all gates; army and operation context matter. Under `MOD_AI_UNIT_PRODUCTION`, role NEED gives +100 and ENOUGH rejects as coded (naval melee ENOUGH rejection is commented out). The broader old supply-proximity scoring block is commented out, but **native `canTrain` still has supply gates**; do not conclude supply never restricts production.

If net `iBonus < 0`, return `SR_UNKNOWN`, even if compressed input plus bonus would still be positive. Otherwise add bonus, divide occupied-city result by five unless occupation unhappiness is removed, and return at least 1. Nonpositive results are sanity rejection sentinels, not competitive weights. These normal rejections remain subject to raw fallback.

## 7. Duration reweighting

Both city roots obtain finite-item estimates from native `getProductionTurnsLeft(object,0)`. Needed/stored/rate/overflow inputs use hundredths. Stored object progress counts when its first matching queued order is absent or at index 0; the overload uses the hypothetical item's rate/modifiers (unit food-production rules included), and overflow plus feature production at index 0. Needed cost includes applicable investment and project scaling.

For `N` needed, `S` actually counted stored progress, `R` rate, `O` included overflow/feature production:

```text
L = max(0, N − S − R − O)
turns = L + 1                         if R == 0
turns = max(1, ceil(L / R) + 1)       for positive native R
```

The zero-rate result is native sentinel-like arithmetic, not an invented infinity. Processes use **literal 1** in this chooser, including stockpile candidates; that is a scoring convention, not a promise about finite process completion. Role recommendation has its own duration transformation; it is not a different production-completion formula.

`ReweightByTurnsLeft` returns integer conversion of `weight / pow(turns, base + turns × perTurn)`, with source defaults `AI_PRODUCTION_WEIGHT_BASE_MOD=0.15`, `AI_PRODUCTION_WEIGHT_MOD_PER_TURN_LEFT=0.015`. Ten turns retains roughly 50%, thirty roughly 13%; over ordinary durations it is gentler than dividing by turns, despite being a strong penalty. These are source-default illustrations, not measured effective DB values.

Normal production applies duration **after sanity**; Hurry applies it **before sanity**. Final telemetry retains `EstimatedTurnsLeft` from the existing candidate record, with -1 for unavailable recommendation/proxy-only estimates. It does not retain the earlier diagnostic N/S/R/O/input columns or recompute them. Duration terms capture prior weight, native `iTurns` operand and result when changed.

## 8. Competition and raw fallback

Positive sanity results enter the common competition; duration then stable sorting yields final weights. If this list is empty, source restores the already-sorted raw PRE list **after duration processing**. Those fallback weights bypass both sanity results and duration discount. This includes special operation/army entries whose second-pass checks failed. Final instrumentation records the restored pool, rather than pretending the empty POST list was the actual selector input.

PRE legality/admission exclusions cannot be restored. Thus “sanity rejects projects under siege” is a normal-path rule, while “canCreate/admission excluded it” is a different boundary. An empty PRE and final list produces no choice.

## 9. Cutoff and weighted selection

Absent continuation/overrides, `ChooseAbovePercentThreshold` clamps threshold to 0–100, computes integer `highestWeight × percent / 100`, and includes candidates **at or above** cutoff. Draw probability is proportional to included weights. Highest weight zero uses uniform random; threshold zero delegates to no-cutoff weighted selection. The source schema default `HandicapInfos.CityProductionChoiceCutoffThreshold` is **90**; loaded mod overrides require effective-data evidence.

Production uses seed `0x0e36d18b.mix(cityID)`; native game RNG additionally incorporates map seed and game turn. Stable ordering and exact weights matter. There is no extra diagnostic draw, nor a generic difficulty-quality multiplier in this city selector. Difficulty can affect upstream state.

**Final `PoolIndex` semantics:** index in the sorted final **source list**, persisted only if native weighted selection admits the candidate; otherwise **-1**. Admitted indices are not renumbered after cutoff and can have gaps. Below-cutoff and draw-not-run both have -1; it is not a legality flag, queue index, rank among survivors, or universal participation indicator. The source correction supersedes old D5/pruning prose. `WeightedDrawStatus` is absent from the final schema.

## 10. Continuation and overrides

The sorted list is scanned until weight falls below integer `best / 2`. The first qualifying current unit/project continues; an enabled victory-prerequisite project encountered in this band can instead win immediately. This is one rank-ordered scan: a higher current unit can preempt a lower victory project and vice versa. Current processes are deliberately ignored for inertia. The building branch's wrapper limitation is in section 3.

Modes are `CURRENT_PRODUCTION_CONTINUED`, `VICTORY_PROJECT_OVERRIDE`, `DEFENSE_PROCESS_OVERRIDE`, `WEIGHTED`, `NO_CHOICE`. After no scan winner, top DefenseValue process wins deterministically under VP; otherwise the weighted selector runs. Selected continuation/override can legitimately have `PoolIndex=-1` because no weighted draw ran.

Continuation means choosing the same object/context, not skipping queue application. `pushOrder` still removes/reinserts. Stored progress belongs to the object in the city, so that operation alone does not erase it. A weighted choice can also reselect the current object; distinguish selection reason from resulting object identity.

## 11. Queue application

Every strategy winner uses TRAIN/CONSTRUCT/CREATE/MAINTAIN `pushOrder` with **`bSave=false,bPop=true,bAppend=false`**; units pass their default UnitAI and processes force `bRush=false`. These calls clear the entire queue before native legality recheck. If accepted, the result is the selected head alone; rejection can leave an empty queue. A logged winner does not establish acceptance.

`bSave` means repeat-on-finish; `bPop` clears the queue; `bAppend` inserts at end (with native movement ahead of trailing ordinary processes), while false inserts at head. This selector does not append behind an earlier building. General/manual/direct-controller callers can use other flags.

Chosen finite builds exceeding `AI_ATTEMPT_RUSH_OVER_X_TURNS_TO_BUILD` (source default 15, scaled by game-speed TrainPercent) set `bRush`. `CvBuilderTaskingAI::DoesBuildHelpRush` consumes this for Production-yielding feature chops. **It does not trigger gold/faith Hurry.**

## 12. Completion and queue lifecycle

`doProduction` can reconsider, then adds native current production plus overflow/feature production. At threshold it calls `popOrder(0,!isProductionProcess(),true)`. Successful `produce(UnitTypes/BuildingTypes/ProjectTypes)` calls create the object and handles native progress/overflow/side effects; `popOrder` removes the order and can immediately request production when the queue is empty. Therefore completion → `QUEUE_FINISHED` → a second decision **in the same GameTurn** is expected source behavior.

Historical user-supplied Ballista rows showed continuation at one estimated turn and a later weighted choice at six. Completion/reset and empty-queue reselection can explain this without a continuation-specific estimate. Missing historical completion/progress/overflow records prevent identifying the unique cause. Likewise repeated selection alone proves neither completion nor replacement.

Final telemetry reports successful `PRODUCTION_COMPLETED` at the three native produce sites, **DecisionID=0, Currency=NONE**. It has no persisted cross-turn queue origin, order identity, positional mirror or completion-to-old-decision join. Unit assignment/recruitment is a later lifecycle; selecting an operation candidate does not certify fulfillment of a promised slot. Native order-node addresses are not stable logical identities (list storage shifts/swaps), but no mirror is retained by final Task 2U.

## 13. Special unit candidate classes

| Context | Source/default raw score | Normal production sanity path |
|---|---|---|
| `UNIT` | Consumed cached affinity | `bForOperation=false`. |
| `UNIT_FOR_OPERATION` | `5000 + (GS-adjusted OFFENSE + skipped operations) × 250 + unit cache` | Valid operation slot and same muster city; sanity `bForOperation=true`; positive result ×3 in early expansion. Insertion bumps skipped pressure; selected operation class resets it. |
| `UNIT_FOR_ARMY` | `750 + GS-adjusted OFFENSE × 250` | **Same operation-slot/muster test as operation class**, and `bForOperation=true`, despite its independent request origin. Intent remains unresolved. |

Defaults name `AI_CITYSTRATEGY_OPERATION_UNIT_BASE_WEIGHT`, `AI_CITYSTRATEGY_OPERATION_UNIT_FLAVOR_MULTIPLIER`, `AI_CITYSTRATEGY_ARMY_UNIT_BASE_WEIGHT`. Actual values follow loaded Defines. Same unit type may occur in multiple context entries; there is no ordinary-loop deduplication. Task 2U keys context separately. Composite weights do not have a pure unit-flavor breakdown (`NOT_APPLICABLE`); the operation cache addend does not make the full initial score flavor-only. Recommendations are demand inputs, not proof of a committed order, created unit or assigned army slot.

## 14. Instrumentation semantics

Six tables in final Task 2U, with shared implicit `GameId,Turn`:

| Table | What it establishes / limitation |
|---|---|
| `AIProductionDecision` | Finalized city root, trigger, mode, entry current object, winner kind/object and proposed action. `ChooseHurry` winner is a nominee. Both winner fields agree with selected candidate; no-winner uses UNKNOWN. |
| `AIProductionCandidate` | Context/object, Initial/Sanity/Final weights, native estimate, weighted `PoolIndex`, Selected, semantic reason and initial breakdown status. Retains evaluated/rejected evidence; does not list all failed native legality checks. |
| `AIProductionTerm` | Ordered executed unit arithmetic/rejections and shared duration/selection terms. BeforeValue/Operand/AfterValue describe arithmetic; non-arithmetic SELECTED/DRAW markers use zero placeholders whose meaning is in Operation/Reason. No-op mutations are generally suppressed; root compression remains meaningful. No exhaustive non-unit valuation trace. |
| `AIUnitFlavorContribution` | Unit candidate's consumed effective flavor × coefficient products; full initial reconstruction only where applicable/available. |
| `AICityFlavorComponent` | Named origins of consumed city-flavor state, lazily persisted by state/flavor. See [flavor instrumentation](../architecture/flavors.md#10-instrumentation-model). |
| `AIProductionEvent` | Immediate semantic production order result, completion, player Hurry consideration and final purchase/investment outcomes. Sparse, not a queue transcript. |

Initial/base, sanity result, duration-weighted competition and selection are separate stages, but the summary columns are not a uniform stage transcript for every class:

- Normal production units record native scorer output in SanityWeight and post-duration/restored-PRE competition in FinalWeight. Surviving non-unit normal candidates get SanityWeight from the Duration observer's actual pre-duration input; rejected non-unit paths without that observation can retain default zero, which is not a measured rejection result.
- Hurry units preserve their traced cache/composite InitialWeight, then run duration before native unit sanity. SanityWeight is the unit return; surviving FinalWeight is the POST competition value. A rejected Hurry candidate can retain a positive earlier duration result in FinalWeight: that alone does not prove it survived into the final competition.
- Hurry buildings have no detailed unit-style RETURN hook. Their existing BASE_WEIGHT event preserves **raw cached InitialWeight** before duration; the later PRE observer respects hasBase and cannot overwrite it. Their Duration observer seeds SanityWeight from the **raw pre-duration input**; POST supplies FinalWeight after building sanity/progress adjustment. Thus SanityWeight is not an actual building-sanity result. The 2026-10-31 adversarial review corrected the earlier durable claim that post-duration PRE supplied these buildings' InitialWeight; current source was already correct.

Inspect executed terms, rejection reasons and native final-selection context rather than treating every positive summary as pool admission. `PoolIndex=-1` alone cannot separate rejection, cutoff exclusion and a bypassed draw. Proxy terms explain process scoring; they are never native competing unit orders.

`DecisionID` correlates a synchronous root and its locally passed application ID, within GameId. It can have gaps from suppressed scopes and is **not chronology**. `ObservationID` is one shared counter allocated only when an immediate Event or finalized Decision row is actually emitted. It orders **emission/finalization**, not selector entry. A linked push result can precede its decision summary; completion and the next summary follow independently. Consecutiveness assumes one uninterrupted recording and successful writes; do not join different games/runs by the integer alone.

Candidate shells survive only on actual scoring, a meaningful term, a rejection reason, recorded final-list membership or selection. The root survives retained candidates, meaningful terms, actual flavor consumption, same-city linked authoritative action, or a non-NONE proposal. Empty roots write nothing and allocate no ObservationID. Meaningful `NO_CHOICE` and `FlavorStateID=-1` remain valid. Missing rows can mean suppression, a disabled logger, an uninstrumented path or unavailable history; they do not prove the native function was not called.

Production order events are STARTED, RESELECTED, REPLACED or REJECTED. Only the four strategy application sites pass diagnostic origin. Direct wonder assignment and arbitrary/manual queue changes do not manufacture a strategy decision. Completion is deliberately unlinked. Purchase/investment APPLIED/FAILED semantics and legitimately unlinked actions belong to [Hurry](hurry-purchase.md#11-instrumentation-semantics).

Configured tracing requires `AI_UNIT_DECISION_LOGGING` and `SQLITE_LOGGING`, plus the enabled native logger; detailed scopes are restricted to `ChooseProduction`/`ChooseHurry`. A fresh matching-schema stats database is required. Source instrumentation is not runtime proof. Prior D5/D5.1 runs were accepted/reported by the user; final pruning/schema correction/source cleanup records certify static/synthetic checks, not a fresh final DLL run.

## 15. Known quirks, defects and interpretation hazards

- **Still present in 5.4.8:** report's `FindBestWonderCity` initializes `pBestCity=NULL` and returns it without assigning the matching city. Proactive wonder specialization falls back; ongoing wonder assignment is a separate path. No fix is made here.
- **Still present:** raw fallback bypasses sanity/duration; army candidates share operation muster gating; wonder map is resolved per building rather than maintaining simultaneous cross-wonder alternatives. Design intent is not inferred.
- **Checked report building quirks:** local Great Work yield tests the local field but uses the global getter; existing-specialist synergy loops all yields inside each outer yield pass; first specialist-slot valuation multiplies slot count twice; YieldFromYield affinity divides current source yield by the conversion field rather than a direct percentage estimate. These are literal scorer expressions. Broader gameplay-impact claims require effective rows and targeted tests, not just a suspicious expression.
- The report's exact-root notation is corrected to native float `sqrti`. Its “puppet unit/project can return through fallback” warning must distinguish current PRE limited-project exclusion. These are precision corrections; this task does not establish when they arose between releases.
- Historical Task 1U tables accurately described then-missing logging. Use section 14 for final instrumentation, while preserving the term catalog's source scope. Obsolete queue mirrors, rank events, ATTEMPTED rows, cost/input columns and `WeightedDrawStatus` are not current contracts.

## 16. Open questions

1. Final Task 2U build/runtime acceptance after schema correction/source-shape cleanup: empty-scope suppression, weighted pool sentinel, winner agreement, flavor reconstruction, events and same-turn chronology need a fresh matching recording.
2. Why does ordinary army-fill sanity require an operation slot/muster city? Behavior is source-proven; intent and observed incidence remain open.
3. Effective loaded coefficients, Defines/options and mod origins (especially recovered UPAI) need identified DB/build/content evidence; no compatibility or numerical marginal-impact claim follows from symbolic source.
4. Full non-unit term reconstruction and transitive unit-demand producer internals are deliberately bounded, not erased by the end-to-end model. Consult existing specialist owners before extending them.
5. The historical Ballista/Walls/Rome sequences lack sufficient queue/action/input evidence for unique attribution. Do not manufacture missing historical events.

## 17. Source anchors and evidence provenance

Paths below are relative to the selected baseline, under `CvGameCoreDLL_Expansion2/` unless noted. Symbols are stable lookup keys; line numbers refer only to commit `7307aef…`.

| Source anchor | Verified scope |
|---|---|
| CvCityAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvCityAI.cpp`, external evidence), `AI_chooseProduction` (74) | Wrapper, protection, direct desired-wonder start. |
| CvCityStrategyAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`, external evidence), `ChooseProduction` (698), `ChooseHurry` (1150), `ReweightByDuration` (1748), `ReweightByTurnsLeft` (2261) | Entire shared selector and ordering comparison; flavor and helper symbols referenced above. |
| CvUnitProductionAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`, external evidence), `AddFlavorWeights`, `GetWeight`, `RecommendUnit`, `CheckUnitBuildSanity` | Task 1U term/cache/demand contracts, bounded current sanity checks. |
| CvBuildingProductionAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvBuildingProductionAI.cpp`, external evidence), `CheckBuildingBuildSanity`; `CityStrategyAIHelpers::GetBuilding*Value` in CityStrategyAI | Report-derived layering, large bonuses, multipliers, order and selected quirks. |
| CvProjectProductionAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvProjectProductionAI.cpp`, external evidence), `CheckProjectBuildSanity`; CvProcessProductionAI.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvProcessProductionAI.cpp`, external evidence), `CheckProcessBuildSanity` | Category output contracts, defense and league reward proxy. |
| CvCity.cpp (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLL_Expansion2/CvCity.cpp`, external evidence), `init`, `setProductionAutomated`, `pushOrder`, `popOrder`, `produce`, `doProduction`, `getProductionTurnsLeft` | Invocation, native estimates, queue and same-turn completion. |
| CvWeightedVector.h (`../../../baseline/vox-populi/5.4.8/CvGameCoreDLLUtil/include/CvWeightedVector.h`, external evidence), `ChooseAbovePercentThreshold`, `ChooseByWeight`; `CvGame::randCore` | Cutoff, stable weighted inputs, RNG context. |
| `CvCitySpecializationAI::{DoTurn,SetSpecializationsDirty,FindBestWonderCity}`, `CvPlayer::SetBestWonderCities`, `CvWonderProductionAI::ChooseWonder`, `CvPlayerAI::AI_doSpaceshipAndUtopiaProduction`, `CvBuilderTaskingAI::DoesBuildHelpRush` | Report's outside controllers, interruption and chop semantics rechecked in current source. |
| `CvGameCoreUtils.h::sqrti`; `(1) Community Patch/Database Changes/Difficulty/DifficultyTableChanges.sql`, `Defines/CoreDefineChanges.sql`; VP `CustomModOptionChanges.sql` | Machine root, source cutoff/Define/option intent; no effective DB certification. |

The **entire 5.4.6 report was reviewed**, then relevant paths/selected term families checked directly in 5.4.8. The main architecture, persistence, fallback, operation composites, duration/cutoff, building valuation, wonder/space overrides and `bRush` consumer were verified unchanged in the sense that current source supports the report's model. No complete 5.4.6 source checkout/diff was used, so this is not proof of byte-for-byte subsystem equality or a comprehensive release-delta inventory. Exhaustive obscure building-field defects and untested effective difficulty/profile claims were not promoted merely because the report listed them.

Task 1U/1U-B durable dependencies: [unit scoring](units/production.md), [producer contracts](strategies/managers.md), [operation bridge](units/operation-demand.md), [scope/closure record](units/task-1u-scope.md). The historical detail remains usable with its original qualifications.

Task 2U history: D5 source findings (`../../handoffs/task-2u-d5.md`, external evidence), D5.1 reduction (`../../handoffs/task-2u-d5.1.md`, external evidence), final pruning (`../../handoffs/task-2u-final-pruning.md`, external evidence), schema correction (`../../handoffs/task-2u-schema-correction.md`, external evidence), source-shape cleanup (`../../handoffs/task-2u-source-shape-cleanup.md`, external evidence). Durable semantics are stated here and in related owners; future work need not reconstruct them from chronological handoffs. Final schema/emitter implementation was checked directly in Task 2U `SqliteLogger.cpp`, `AIUnitDecisionTrace.h`, `CvCityStrategyAI.cpp`, `CvUnitProductionAI.cpp` and immediate action hooks. Historical user-supplied observations are **reported runtime evidence**, source-permitted explanations are **VERIFIED_IN_SOURCE**, and numerical examples/fixtures are **STATIC_VALIDATED/illustrative**, not newly measured game events.

## 18. Final Task 2U adversarial review — 2026-10-31

### 1. Verdict

**FOLLOW_UP_REQUIRED.** The review-entry patch preserved native gameplay expressions and the accepted six-table telemetry, with the score-stage limitations below. This review removed demonstrably dead diagnostics. It found a **CLEAR_STATIC_INEFFICIENCY**: three high-volume child tables bypassed VP's existing transactional batch writer. The subsequent bounded final implementation pass resolved batching and implementation ownership as recorded in section 7. Simulation overhead remains unmeasured; compilation and fresh runtime acceptance are also still open in this environment. Historical review findings below retain their original snapshot scope.

Authority: clean VP 5.4.8 baseline `7307aefdf985a4f401a7996a896283557b896e2b`; implementation branch `task-2u/unit-decision-logging`, HEAD `0a7f474d09332596db2860091e16ce7a4c442f44`, plus the six unstaged cleanup files listed in section 10. The entry worktree and index were clean. Phase 0 read the index, this owner, Hurry and flavors before targeted delta review. All 171 final baseline diff hunks were classified. Historical handoffs did not override current source.

Evidence vocabulary here: **CURRENT_SOURCE_VERIFIED** means inspected current source, including static recovery against baseline; **PREVIOUS_RUNTIME_OBSERVED** means qualified user-reported prior runs; **CURRENT_RUNTIME_NOT_YET_CHECKED** applies to this final tree. None substitutes for another.

### 2. Correctness findings

Source links below point to the reviewed worktree; line numbers describe this review snapshot.

| Severity / finding | Current behavior and assessment | Action |
|---|---|---|
| No blocker found: decision and candidate identity | roots (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp#L740`, external evidence) begin at `ChooseProduction` / `ChooseHurry`, not wrapper entry or arbitrary unit sanity calls. `(kind,object)` separates ordinary, operation, army and process-unit-proxy contexts. Nested scopes restore ambient city/player/object identity. Unit sanity consumes the actual input; macros evaluate each original operand once and retain native arithmetic. Native selector RNG calls, seeds, ordering and fallback expressions recover exactly. | Preserve. These checks establish source behavior, not DLL execution. |
| No blocker found: selected winner / weighted pool | Event and Weighted (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/SqliteLogger.cpp#L1026`, external evidence) capture the already-selected native kind/object; summary winner matches the sole selected candidate. Pool indices are original final-list indices only for callback-confirmed inclusion. Cutoff-excluded and deterministic/no-draw candidates emit `-1`. Actual native cutoff/draw outputs are observed, not recomputed draws. | Schemas, selected-count and winner-agreement fixtures pass. No replacement draw-status field. |
| Medium interpretation limitation: score columns are class-specific | Duration (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/SqliteLogger.cpp#L876`, external evidence) seeds a zero SanityWeight from its native input. Normal surviving non-unit candidates consequently expose actual pre-duration sanity output. Hurry runs duration first: a building's SanityWeight is the raw duration input, **not** a building-sanity return; its existing BASE_WEIGHT hook preserves raw cached InitialWeight. POST supplies final building sanity/progress-adjusted competition. Rejected non-unit paths can retain unobserved zero SanityWeight; rejected Hurry units can retain a positive earlier duration value in FinalWeight. | Preserve accepted schema/capture; prohibit universal stage interpretation. Corrected STALE_OR_MISMATCH durable prose about Hurry building InitialWeight, not DLL behavior. Positive FinalWeight is not proof of pool membership. No exhaustive non-unit trace was added. |
| Low interpretation limitation: selection-wide terms | CUTOFF/DRAW terms use `Target=SELECTION` but retain the ambient last candidate identity. They describe the whole contest, not that candidate's own draw. The inspector deliberately excludes them from candidate traces and presents them once at decision level. Role recommendation DURATION uses an unavailable zero operand, unlike shared duration's measured `iTurns`. | Treat these records according to Target/Step/Operation; do not join them as candidate arithmetic or interpret the recommendation placeholder as zero turns. No schema expansion. |
| No blocker found: Hurry nomination versus application | ChooseHurry (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp#L1224`, external evidence) proposes and returns a nominee/diagnostic ID. Economic sorting retains that ID, emits EVALUATED only when consideration reaches a valid city, and separately observes actual setters/creation. The two religion nomination purchases pass the ID. Other direct actions use 0. `Action` observes early failure and actual creation/investment success, never nomination as APPLIED. GOLD sanity within FAITH nomination remains native. | Preserve bounded correlation, including legitimate unlinked actions. No cross-turn fulfillment state. |
| No blocker found: queue / semantic events | pushOrder (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/CvCity.cpp#L29324`, external evidence) snapshots the old head before native clear/recheck and emits STARTED/RESELECTED/REPLACED or REJECTED only for the four linked strategy application calls. Successful `produce` sites emit unlinked COMPLETED. Purchase/investment outcomes have actual currency. Internal pop/insert noise, costs and old compatibility events remain absent. | Preserve. Native queue clearing before failed recheck is not hidden by a fictitious successful application. |
| No blocker found: suppression / chronology | Scope finalization (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/SqliteLogger.cpp#L952`, external evidence) removes untouched shells; evidence, terms, actual consumed identified state, linked action or proposal keeps a root. NO_CHOICE/state=-1/NONE alone never veto real evidence. Any retained term makes its root meaningful, so cap flushing cannot create terms for an intentionally suppressed root. DecisionID can gap. ObservationID increments only at Event/summary emission sites; events can precede their finalized summary. | Empty and meaningful-NO_CHOICE fixtures pass. Contiguity assumes fresh uninterrupted successful writes; the native best-effort logger does not promise contiguity after SQL failure, crash or appending a restarted same-game recording. |
| No blocker found: flavors | rebuild (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp#L382`, external evidence) freezes actual effective inputs and unit coefficients, rather than rereading later city state. TraceWeight (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp#L175`, external evidence) checks exact product sum against the native cached read. Component status independently compares named signed sums to effective consumption. Unavailable/load/conflicting provenance stays explicit. Only represented nonzero products trigger lazy components once per `(FlavorStateID,FlavorType)`; no TOTAL rows or mutation SQL. | Both COMPLETE reconstruction fixtures pass. Zero effective products are intentionally sparse; this is not a full signed-vector history. |
| No blocker found: MilitarySummary | existing summary (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/CvMilitaryAI.cpp#L3002`, external evidence) retains its native logging ownership/gates. CSV has 40 gameplay columns; SQLite has GameId plus the same 40, with RecommendedExplorers, PlayerID, WarType trailing. Quoting, empty-threat fields and physical-empty-file header handling explain the related changes. | 40/41 parity passes; no duplicate/V2 table and no expansion. |

All six schema column sequences exactly match the requested final schemas (including implicit columns: Decision 14, Candidate 17, Term 16, Contribution 12, Component 8, Event 11). No CurrentOrderKindName, WeightedDrawStatus, old flavor-table alias, ProductionNeededBefore/After or quoted `SR_*` pseudo-reasons remain.

### 3. Minimality findings

Removed in this review, without changing persisted telemetry:

- Two write-only Candidate members `f,b`, their assignments, and Arithmetic's resulting unnecessary candidate-map lookup.
- Unused `Active()` declaration/definition, duplicate scope-state restoration, unused direct diagnostic include in religion code.
- Nine Event call sites whose handler unconditionally returned: enumeration/filter notices, FALLBACK_PRE and empty-choice notices. Retained native fallback-pool capture and the content-based suppression test.
- Six unused weighted-callback call sites across four payload names (THRESHOLD_PERCENT, ELIGIBLE, SELECTED_INDEX, BOUNDARY), including two extra traversal loops. Only MODE_UNIFORM, MODE_NO_CUTOFF, POOL, CUTOFF, WEIGHTED_DRAW and UNIFORM_DRAW remain.
- The unreachable FILTER reason handler and obsolete ignored-event comparisons, retaining the still-used HURRY_NO_CHOICE guard for the selected-result ternary.

Required complexity remains: transient candidate identity/scores/rejection flags; actual callback pool mapping; a scoped term writer and sequence; synchronous origin IDs; city component shadow; frozen unit-cache products; previous snapshot for unchanged-state reuse across native Reset; and lazy state/flavor persistence membership. Removing those outright loses accepted evidence or correctness. No producer histories, pending acquisition model, queue mirror or replacement lifecycle remains. Not every diagnostic read deserves a retained candidate.

### 4. VP convention / architecture findings

| Class | Assessment and smallest warranted response |
|---|---|
| HOT_PATH_OVERHEAD | Review-entry high-volume single-row writers missed an existing native optimization. Resolved in the final implementation pass using the three local BatchWriters in section 7; runtime cost remains unmeasured. |
| MAINTAINABILITY / OWNERSHIP_MISMATCH | Review-entry production orchestration and six compact schema registrations lived inside generic `SqliteLogger.cpp`. Resolved in the final implementation pass by extracting the existing domain implementation to `AIUnitDecisionTrace.cpp`. Public RegisterTable infrastructure needs no domain declarations, so domain-specific Ensure/Register/schema arrays stay with the AI implementation; existing centralized registrations, including MilitarySummary, remain unchanged. No tracing service or extra abstraction was introduced. |
| MAINTAINABILITY / retained-state overhead | The active namespace candidate map is logically scoped synchronously, but its allocation/content remains until the next root. The global `persistedStateFlavors` set never retires old states; its memory grows with all represented state/flavor pairs. Narrower cache-owned emitted flags could eventually avoid historical retention, but that changes ownership/dedup lifetime and is not an obvious deletion. No retirement system was introduced; there is no measured memory bottleneck. |
| STYLE_ONLY | Dense one-line helper declarations, mixed local names and compact I:/T: schema decoding differ from nearby multiline Register* helpers. Do not spend review scope cosmetically reformatting them. |

The city strategy/component and unit-production/cache owners are appropriate; recipient virtual no-op hooks extend the existing flavor callback boundary. `std::map`, `std::vector`, `std::set`, CvString, NULL and C++03-style private copy declarations are compatible with nearby code/toolchain idioms; no new modern-language requirement was found. The stack Action object handles many native early returns without a pending-action registry. Scope restoration is bounded to synchronous evaluation. Neither RAII helper introduces a second game lifecycle. Decision counters and global synchronous context alone are not evidence of a cross-turn simulation model.

CustomMod plumbing uses native MOD_OPT_DECL/CACHE, a default-zero XML row and matching manifest hash; the enabling modmod sets only the two logger options. It does not enable AI_UNIT_PRODUCTION. Both manifests' changed file hashes and XML parsing pass. No local modmod file entered upstream Git.

Off gate: `Configured()` first checks cached AI_UNIT_DECISION_LOGGING and SQLITE_LOGGING. Root construction returns before registration, database opening, queue identity conversion or allocation. Terms/events/name conversions and flavor traversal/copies return behind gates. Empty vectors/scalar members, cheap predicate calls, added diagnostic arguments and recipient virtual hooks still exist; source supports small disabled-path overhead, **not a measured zero-cost claim**. Existing unrelated SQLITE_LOGGING tables can still open/write the DB when only Task 2U is off. No extra legality query, RNG draw or producer traversal is introduced by the disabled diagnostic path. Native operand expressions are still evaluated once.

### 5. Source-shape findings

No residual unrelated parenthesis, precedence, scalar-operator or native expression-token discrepancy was found. This review restored **four brace blocks**: three continue branches formerly holding ignored hooks and the weighted return branch formerly holding SELECTED_INDEX. It removed one unused include. Remaining braces/locals accompany actual instrumentation or the explicit MilitarySummary repair.

Strict recovery covers 21 participating CPP files (including unchanged adjacent surfaces), every changed source/header path, weighted templates, supporting declarations and CustomMod wiring. Negative controls reject extra outer parentheses, internal arithmetic regrouping, added native braces, scalar decrement rewrites and cutoff regrouping. All 171 final baseline hunks classify as 161 REQUIRED_DIAGNOSTIC, 5 REQUIRED_CUSTOMMOD_WIRING and 5 REQUIRED_MILITARYSUMMARY_REPAIR. No uninvestigated SUSPICIOUS or remaining REDUNDANT hunk; no VP build-support hunk. Validation tooling remains outside the VP patch. Token recovery supports minimality/gameplay-source equivalence, not timing or DLL validity.

### 6. SQLite/logger performance audit

CURRENT_SOURCE_VERIFIED at Statement::execute (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/SqliteLogger.cpp#L492`, external evidence), BeginLogBatch (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/SqliteLogger.cpp#L351`, external evidence), flush (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/SqliteLogger.cpp#L549`, external evidence) and addRowToBatch (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/SqliteLogger.cpp#L734`, external evidence):

1. Ordinary BeginLogRow binds the current game ID/elapsed turn into a cached prepared insert; execute steps and resets it. There is no enclosing Task 2U transaction or other source path opening an outer transaction on the logger's private connection. Normal successful ordinary writes therefore use one autocommit transaction per row. This is not one new prepared INSERT allocation per row; insert statements are cached.
2. BeginLogBatch captures owner/table/schema/prepared statement, GameId, Turn, cap and enabled state; cells/scratch strings buffer in memory. `addRowToBatch()` automatically flushes at `rows >= cap`. The default is still 1024 in CvGlobals and CoreDefineChanges.sql; nonpositive configured caps clamp to one.
3. A nonempty flush calls `Database::Connection::BeginTransaction()`, executes every buffered insert with the captured metadata, then `CommitTransaction()`, resets the insert and clears cells. One flush is one transaction, not one transaction per cell/row. No rollback-on-row-error or background I/O is added. Empty flushes do not begin transactions.
4. Imported wrapper implementation source is absent. Reference-binary inspection (details/hash in [observability](infrastructure/observability.md#vp-548-sqlite-diagnostic-api-lifecycle)) established that BeginTransaction issues **SAVEPOINT _;**, CommitTransaction issues **COMMIT** in the retained game DLL. An outermost savepoint opens a transaction and COMMIT closes it, per [SQLite's savepoint contract](https://www.sqlite.org/lang_savepoint.html). This binary is not certified as the loaded headless runtime. Do not claim source proof of literal BEGIN or runtime proof of journal/synchronous settings.
5. BatchWriter has no flushing destructor. Explicit flush is mandatory. Flushing does not refresh captured GameId/Turn. Multiple decisions/cities/players can share a writer within the same game and elapsed turn if bindings remain synchronous; spanning turns/games is unsafe. An empty-and-flushed writer still needs reopening at a metadata boundary. Prepared-insert sharing does not support interleaved half-bound rows.
6. Hard crash loses buffered rows; completed cap-flushes remain subject to SQLite transaction/durability semantics. Cross-table atomicity is not provided. The current term writer can already commit children before a summary, so orphan evidence after an interrupted scope is possible. Exact physical sync counts and milliseconds lost are not established by source.

Closest native patterns: `CvEconomicAI::LogReligionBeliefYields` opens a local writer after collecting a map and explicitly flushes after iteration; `LogBuildingYields` opens two writers for separate tables across one city loop and explicitly flushes both. `CvPlayer::doInstantYield` and `CvGame::LogMapPlotsState` / `LogMapUnitsState` similarly batch complete synchronous loops. These are preferred over any custom cross-turn writer registry.

The following table describes the **review-entry implementation**, before the accepted batching/extraction follow-through in section 7. Averages are illustrative ratios from the user-supplied earlier sample, not fresh final-tree measurements. Its domain write-site line numbers refer to the pre-extraction AI namespace in SqliteLogger.cpp; the final domain source is AIUnitDecisionTrace.cpp.

| Table | Construction / retained memory | Current write API and time | Batch lifetime / explicit flush | Approx rows per retained decision | Transaction concern |
|---|---|---|---|---:|---|
| AIProductionDecision | Root scalars/strings; content predicate checked at destruction | BeginLogRow.execute at line 986, after children | None | 1 | One small summary commit; low volume |
| AIProductionCandidate | Event/Duration/Flavor/Arithmetic observations populate map keyed by kind/object | BeginLogRow.execute at line 970, once per retained candidate in root destructor | None | 8.21 | One commit per candidate despite one contiguous emission loop |
| AIProductionTerm | Term constructs native numeric/semantic row and sequence; native BatchWriter stores flattened cells | termBatch.BeginLogRow.addRowToBatch at line 870 | Opens at root entry line 924; flush at cap and explicit destructor line 962; deleted immediately | 17.97 | Usually about 18 rows/transaction averaged over all retained roots, not 1024; actual distribution unknown |
| AIUnitFlavorContribution | TraceWeight captures observed products and components in Candidate::Part vectors | BeginLogRow.execute at line 980, during candidate finalization | None | 4.93 | One commit per contribution in a contiguous loop |
| AICityFlavorComponent | City shadow → frozen cache → copied candidate parts; global set deduplicates represented pairs | BeginLogRow.execute at line 977, only first retained consumption of pair | None | 22.53, highly uneven | One commit per nonzero component; largest supplied row total among unbatched tables |
| AIProductionEvent | Stack/native outcome values; Action retains only one local final result | BeginLogRow.execute at line 888, synchronous event/action completion | None | Not supplied | One commit per semantic event; retain immediacy initially |

Only the term table currently batches. Its writer buffers during the live decision; there is no manually held open transaction while gameplay runs. It flushes at root end even when the cap is not reached. This boundary is narrower than a whole player turn but is justified by the existing synchronous root and exact metadata; source review does **not** establish that it must be widened. Root finalization is already large enough to batch the three other child tables without any new lifetime model.

The supplied sample has 52,881 unbatched Decision/Candidate/Contribution/Component rows, plus Events, and 25,919 terms. With roughly one nonempty term batch per retained root, that suggests about **54,323 transactions plus Events**, allowing for empty term batches and cap overflows. This is a transaction-count estimate, not observed commits or storage waits. Three child-table batches would bound the simple sub-cap case to at most five transactions per root (three children, terms, summary), or 7,210 across 1,442 roots plus Events; absent tables make it smaller, cap overflows make it larger. This is roughly an order-of-magnitude opportunity in commit count, not a promised simulation speedup.

Review-entry classification: **CLEAR_STATIC_INEFFICIENCY** for those three write loops, now corrected in source. The six-instance CPU/disk observations remain **PLAUSIBLE_BUT_UNPROVEN** evidence of a logging bottleneck; memory pressure, paging and other SQLite/CSV tables are confounders. **RUNTIME_CONFIRMED_BOTTLENECK is not established**, and final optimized observer effect remains unmeasured.

### 7. Recommended batching correction

Historical implementation-ready recommendation from the review (implemented by the subsequent bounded final pass, below):

- Change only the finalization emission sites for **AIProductionCandidate, AIUnitFlavorContribution and AICityFlavorComponent** (SqliteLogger.cpp lines 970, 980, 977). Open three local native BatchWriters once before that candidate loop, using existing BeginLogBatch. Bind identical values with each writer's BeginLogRow/addRowToBatch. Explicitly flush all three after the loop and before emitting the finalized summary. Follow LogBuildingYields' multiple-local-writer pattern and LogReligionBeliefYields' retained-map emission pattern.
- Scope is **one synchronous root finalization**, covering all its retained candidates/flavors/components. No new city/player/turn hook, singleton writer, persistent member, generic transaction API, queue, thread or DB. Preserve the existing root term batch and its explicit flush. Leave Decision/Event single-row writes unchanged initially.
- Writers open and close without executing turn-advancing gameplay; they cannot cross an elapsed-turn/game boundary. Metadata therefore remains exact. No global 1024-row writer, and no reuse after flush across turns.
- Keep native event/summary emission sites and ObservationID increments exactly where they are. Candidate/term/component rows have no ObservationID. Flush children before the existing summary call; chronological Event/Decision semantics are unchanged. Do not reserve IDs at entry or reorder events to match table flush order.
- Preserve lazy pair insertion and suppression. A cap-triggered commit or end-of-loop flush need not make all tables atomic. Compared with per-row child commits, a crash can lose up to the current table's unflushed tail (cap-minus-one completed buffered rows); it can also interrupt a transaction. No new cross-decision loss window. Existing interrupted-root/orphan limitations remain explicit.
- Expected source surface: one finalization function in SqliteLogger.cpp; local validation matcher updates for the three fluent write APIs. No schema, DLL header, CustomMod, producer, save format or lifecycle changes. Native BatchCell text copying remains; do not mix in unrelated symbol caching or snapshot restructuring.
- Required checks: current full static suite, exact schema/bind/value equality, reconstruction/dedup/suppression/winner/chronology assertions; a real matching VP DLL build; fresh final-schema runtime across a turn boundary and same-turn multiple roots; more than 1024 rows for cap behavior where feasible; then section 8 timings. Handle empty writers with native no-op flush. Do not assert whole-root atomicity or extend the global persistence set as part of this change.

**Final implementation pass — IMPLEMENTED_SOURCE / STATIC_VALIDATED:** AIUnitDecisionTrace.cpp (`../../../scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/AIUnitDecisionTrace.cpp`, external evidence) now owns all previously appended Production-AI state, candidate/term/flavor bookkeeping, Scope/Action definitions, schema-specific Ensure/Register helpers and emitters. The paired public header is unchanged from the accepted cleanup. All existing private namespace state, including game-long `persistedStateFlavors`, is preserved. The generic SqliteLogger.cpp implementation matches pinned VP code, with only redundant trailing EOF blank lines removed to satisfy diff checks; no generic logger API changed. SqliteLoggerRegistrations.h and existing MilitarySummary registration are unchanged by this pass. Domain schema arrays stay local because public RegisterTable needs no centralized declaration or callback.

The unchanged content predicate now encloses child-batch construction and the existing child loop. Each writer therefore opens only for a retained root, after the native term flush/delete. Existing binds and lazy-pair insertion are unchanged. Explicit child flushes occur after the loop and before the existing direct summary write. Term lifetime and Decision/Event allocation/emission expressions remain unchanged.

| Table | Final write method | Lifetime | Explicit flush point |
|---|---|---|---|
| AIProductionDecision | BeginLogRow.execute | One finalized retained summary | Direct execute after child flushes |
| AIProductionCandidate | Local kCandidateBatch.BeginLogRow.addRowToBatch | One retained synchronous root finalization | kCandidateBatch.flush before summary |
| AIProductionTerm | Existing termBatch.BeginLogRow.addRowToBatch | Existing decision scope | Existing root-end flush before child batches |
| AIUnitFlavorContribution | Local kFlavorBatch.BeginLogRow.addRowToBatch | One retained synchronous root finalization | kFlavorBatch.flush before summary |
| AICityFlavorComponent | Local kComponentBatch.BeginLogRow.addRowToBatch, after existing pair dedup | One retained synchronous root finalization | kComponentBatch.flush before summary |
| AIProductionEvent | BeginLogRow.execute | Authoritative synchronous event/action outcome | Direct execute at existing emission site |

The native cap can still trigger earlier automatic flushes. All three new writers are constructed and destroyed within one synchronous finalization, with no turn-advancing gameplay call between them, so captured GameId/elapsed Turn remain exact. Empty suppressed roots open none of these writers. There is no persistent batch registry or wider metadata lifetime. Native buffering adds bounded cell/text storage and the documented unflushed-tail crash exposure; SQL-error behavior remains native best effort.

Actual primary build registration: source and existing header added to VoxPopuli.vcxproj and its filters using neighboring PCH/item patterns; one source-list entry added to each of build_vp_clang.py and build_vp_clang_sdk.py. VoxPopuli_vs2013.sln points at that project, covering the intended MSVC and Clang configurations. No build settings, libraries, unrelated projects or legacy project configurations changed.

Integrity: schema change **NO**; analytical semantic change **NO**; ObservationID change **NO**; DecisionID change **NO**; suppression change **NO**; FlavorStateID/dedup change **NO**; gameplay change **NO**. The retained-state set's historical growth remains deferred, not a blocker or a task for this pass.

### 8. Performance benchmark plan

Use one matching DLL and fixed settings/save for **A: Task 2U OFF** versus **B: current ON**. Keep SQLITE_LOGGING and all other SQLite/CSV settings identical; disabling all SQLite in A would confound the result. After the bounded fix has a separate matching build, add **C: optimized ON**, and compare B/C as well as A/B. Do not benchmark the unbuilt cleanup source as if it were a running binary.

For final acceptance after the implementation pass, **OFF versus final optimized ON is sufficient**. Measuring the older inefficient ON build is optional. The practical goal is acceptable final observer effect, not quantifying historical overhead; the matched conditions and wall-clock measurements below still apply.

Time an identical turn interval (for example 100 autoplay turns after the same warmup point), excluding startup/load. Record wall-clock seconds, completed turns and turns/minute; record table counts and final DB size, with process CPU time/I/O/paging only if readily available. Alternate A/B order and use at least three pairs to see noise; report paired slowdown `(B/A - 1) × 100%`, and B/C separately. Define a materiality threshold before judging results; 5% above repeat noise is a reasonable proposed criterion, not an already-agreed acceptance threshold. Verify equivalent gameplay outcomes where practical.

Start with one instance and fresh per-run recording. Then repeat the same conditions with six concurrent instances only if single-instance results or the original contention concern warrant it; measure elapsed time until all finish and aggregate completed turns/minute. Record available RAM/paging. Verify whether each instance has its own cache/stats.db or all resolve the same cache path: the source appends a fixed stats.db filename, and a shared file adds SQLite writer-lock contention as well as storage contention. Use identifiable per-instance outputs; do not let identical-save GameIds/IDs from several processes contaminate one recording. If shared-file behavior is the user's intended setup, test and label it explicitly rather than silently changing it.

Prior row counts establish workload size and help validate coverage. Task Manager percentages do not supply matched wall-clock A/B timing or attribute waits to Task 2U. New autoplay datasets can close semantic/runtime checks without blocking source review, but establish speed only if gate/build/save identity and elapsed-time measurements accompany them. No usable matched timing pair was supplied in this review.

### 9. Validation results

**STATIC_VALIDATED:** existing `scratch/task-2u-validation/run-final.py` passes after cleanup, with one focused added adversarial contract check. Schema/bind order and forbidden names; winner/no-winner agreement; no duplicate selected candidate; InitialWeight and effective-flavor reconstruction; native shared-duration operand; lazy pair deduplication and no TOTAL/old table; empty suppression and meaningful NO_CHOICE; ObservationID chronology; semantic events/FAITH/direct outcomes; MilitarySummary 40/41; no SR pseudo-reasons; strict baseline source-shape recovery/negative controls; both HEAD and baseline diff checks; empty index. Modinfo XML and the relevant upstream/modmod MD5 entries also validated. Relational fixtures are synthetic SQLite replays plus source assertions, not execution of the C++ helper. Obsolete D2/D3 scripts describe prior schemas and are not the current acceptance runner.

**NOT_COMPILED:** no actual Windows VP DLL compilation performed for this review. No cl/msbuild/wine/g++ was found on the current shell PATH; no generic syntax check is represented as a VP build.

**NOT_TESTED / CURRENT_RUNTIME_NOT_YET_CHECKED:** no current DLL startup, gameplay action, fresh stats.db, real reconstruction or AI/autoplay run performed here. PREVIOUS_RUNTIME_OBSERVED samples retain their historical build/schema limits.

**PERFORMANCE_NOT_TESTED:** no controlled wall-clock simulation comparison or measured commit/storage latency. Reference DLL disassembly is read-only static binary inspection, not RUNTIME_TESTED.

**Final implementation validation:** current run-final.py passes all retained schema, bind, reconstruction, suppression, pool/winner, event, chronology, MilitarySummary and strict gameplay-source checks. Location/API matchers now read AIUnitDecisionTrace.cpp and the three native batched fluent builders. A focused extraction check inverses only the authorized three writer substitutions, explicit flushes and unchanged-predicate relocation, then proves all remaining domain tokens equal the accepted post-review input. It also checks accepted cleanup files byte-for-byte and primary project/Clang manifest registration without unrelated build-setting changes. Focused assertions require all new batch declarations inside the unchanged content test, lazy dedup before component insertion and all three flushes before the direct summary. Decision/Event remain direct and the native term writer remains decision-scoped. Both HEAD/baseline diff checks and the new-file whitespace check pass; index remains empty. Synthetic relational fixtures and source recovery remain **STATIC_VALIDATED**, not execution of the C++ helper.

**Final implementation NOT_COMPILED:** attempted the established `python3 build_vp_clang.py --config release`; it stops before compilation with missing `VS90COMNTOOLS`. Windows cmd/PowerShell/compiler executables and the expected mounted Windows installation are unavailable, including an external-sandbox check. No compiler warnings can be classified because compilation never started; the failure is toolchain availability, not a C++ diagnostic. No generic parser was substituted for a VP build.

**Final implementation runtime NOT_TESTED:** the established authenticated civ5-live relay health check reports `RELAY_UNREACHABLE` outside the sandbox. The ordinary sandbox cannot discover the host route. No new DLL was installed, no game/session was mutated and no fresh runtime DB was certified. Required external smoke acceptance: build/install the matching DLL/modmod into the controlled test profile, record a fresh DB over multiple roots/turn boundary, then verify all six tables, winner/selected agreement, child presence, both reconstruction invariants, chronology, lazy pairs and MilitarySummary's 41 columns; require no old flavor table. Large autoplay/performance execution remains separate. **Final implementation performance NOT_TESTED.**

### 10. Final diff state

Task 2U worktree cleanup versus its entry HEAD: **6 modified files, 0 added files, +9/-42 lines**:

- `CvGameCoreDLLUtil/include/CvWeightedVector.h`
- `CvGameCoreDLL_Expansion2/AIUnitDecisionTrace.h`
- `CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`
- `CvGameCoreDLL_Expansion2/CvReligionClasses.cpp`
- `CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`
- `CvGameCoreDLL_Expansion2/SqliteLogger.cpp`

Whole implementation versus authoritative baseline: **22 modified files, 1 added file, +877/-206 lines**. The added file is AIUnitDecisionTrace.h. Other modified surfaces are CustomMods.cpp/h; CvCity.cpp/h; CvCityAI.cpp/h; CvCitySpecializationAI.cpp; CvCityStrategyAI.h; CvEconomicAI.cpp; CvFlavorManager.cpp/h; CvGame.cpp; CvMilitaryAI.cpp; CvUnitProductionAI.h; SqliteLoggerRegistrations.h; Community Patch NewCustomModOptions.xml and its .modinfo, in addition to the six cleanup files above. Every hunk is classified in section 5.

`git diff --check` and baseline `git diff --check` pass. **Index empty; no staging, commit or push.** HEAD remains `0a7f474d09332596db2860091e16ce7a4c442f44`. The pre-existing implementation commits remain intact.

Outside upstream Git: existing grouping/source-recovery matchers were narrowed for restored native shape, the final runner invokes a new local `adversarial_validation.py`, and scratch review artifacts retain validation output and per-hunk inventory. The diagnostics modmod was read/validated and is unchanged. Durable findings were merged into this owner, flavors, observability and the audit index; no new subsystem owner or source authority was created.

Final implementation snapshot, preserving that accepted cleanup: this pass changes **5 existing VP files and adds AIUnitDecisionTrace.cpp, +345/-321 lines** versus its post-review entry. The five are SqliteLogger.cpp, VoxPopuli.vcxproj, VoxPopuli.vcxproj.filters and the two Clang scripts. Including the accepted cleanup, final state versus HEAD is **10 modified files, 1 added file, +350/-359**; versus native baseline it is **26 modified files, 2 added files, +902/-207** (both diagnostic header and implementation are additions relative to baseline). New-file counts include the intentionally untracked .cpp; ordinary git diff alone omits it. Nothing staged/committed; HEAD unchanged. Existing modmod files remain unchanged. Local validation matchers/runner and the focused batching/extraction check are outside upstream Git. Evidence is retained under scratch/task-2u-validation/final-implementation; this audit contains the durable results without depending on those disposable files.

### 11. Remaining Task 2U work

1. Build the matching final DLL and obtain fresh runtime acceptance; the Windows toolchain and relay are unavailable in this session.
2. Run the controlled OFF versus final optimized-ON wall-clock comparison. Acceptance of low observer effect remains open until measured.
3. Final verification/freeze after those external acceptance checks. No further lifecycle/flavor-state refactor is requested.
