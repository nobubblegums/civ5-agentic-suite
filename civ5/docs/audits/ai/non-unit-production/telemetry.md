# Task 3A — current telemetry architecture

## Scope and evidence

Inspected the selected telemetry source at scratch/task-2u-vp548, branch logging/ai-decision-logger, HEAD f816cee1961bc440d855ec188abad5650c183ba3. The worktree was clean. The gameplay baseline remains VP 5.4.8 commit 7307aefdf985a4f401a7996a896283557b896e2b; it is not the telemetry implementation checkout. This note is source-only: no DLL build, stats.db recording, or runtime test was performed.

The selected source has seven tables declared in CvGameCoreDLL_Expansion2/AIUnitDecisionTrace.cpp:102-118. This matches the seven-table list in docs/audits/ai/units/production.md, but conflicts with the older six-table description in docs/audits/ai/city-production.md:181-204 and its later review text. There are no AIUnitFlavorContribution or AICityFlavorComponent tables in this selected source. The source declarations below govern this audit.

## Root and candidate lifetime

The public scope is AIUnitDecisionTrace::Scope::Begin(const char* caller, int player, int city) (AIUnitDecisionTrace.h:29). A root is admitted only when telemetry is configured, the player passes PlayerEnabled, the SQLite logger is open, there is no active decision or term batch, and caller is exactly ChooseProduction or ChooseHurry (AIUnitDecisionTrace.cpp:281-340). The default majors-only option is on. The other source defaults are filters off, terms on, flavors on (AIUnitDecisionTrace.cpp:31-38; XML defaults at (1) Community Patch/Database Changes/NewCustomModOptions.xml:1164-1169).

Nested scopes for RecommendUnit and CheckUnitBuildSanity attach evidence to that city root. Calls outside an admitted root are inert for detailed decision records. The unit scorer’s hooks are unit-specific, but the root, candidate, duration, selector, queue, and production-event paths already cover buildings, projects, and processes as well as units.

The root allocates an in-memory DecisionID at entry, captures its current queue head, and resets candidate/term/pool state. Candidate state is retained in a process-local map keyed only by (BuildableKind, ObjectType) (AIUnitDecisionTrace.cpp:23-59, 304-330). Candidate shells and their pending terms live until root destruction. At finalization, untouched shells with no score, pool membership, or selection are pruned; retained candidate terms are written, the term batch is flushed, candidate rows are batched, then one summary row is emitted if the root has meaningful evidence (AIUnitDecisionTrace.cpp:341-373). Therefore candidate/term rows are retained evidence, not a complete enumeration of every item visited.

DecisionID, FlavorStateID, and ObservationID counters are in-memory counters, so join them with implicit GameId and do not treat them as persistent global IDs across process restarts. ObservationID is allocated only when an immediate event or a finalized summary is emitted. It orders emission, not root entry: a push/order event can precede its summary. Candidate, term, filter, and flavor-state rows do not carry ObservationID. Empty roots emit no summary and consume no ObservationID.

## Seven-table schema and bind order

Every table has implicit leading GameId INTEGER, Turn INTEGER, automatically bound by SqliteLogger. The lists below are the explicit caller columns, in exact declaration and bind order. Register strips the I: / T: prefix and maps it to INTEGER / TEXT; this telemetry schema uses no BOOL or REAL columns (AIUnitDecisionTrace.cpp:87-91, 102-118).

| Table | Explicit columns, in bind order |
|---|---|
| AIProductionDecision | ObservationID INT; DecisionID INT; Player TEXT; City TEXT; FlavorStateID INT; DecisionType TEXT; DecisionTrigger TEXT; SelectionMode TEXT; WinnerKindName TEXT; WinnerObjectType TEXT; ProductionBeforeObjectType TEXT; ProductionAfterObjectType TEXT; OrderOutcome TEXT; ProposedAction TEXT |
| AIProductionCandidate | DecisionID INT; Player TEXT; City TEXT; BuildableKindName TEXT; ObjectType TEXT; InitialWeight INT; SanityWeight INT; FinalWeight INT; EstimatedTurnsLeft INT; PoolIndex INT; Selected INT; Reason TEXT |
| AIProductionTerm | DecisionID INT; Sequence INT; Player TEXT; City TEXT; BuildableKindName TEXT; ObjectType TEXT; BeforeValue INT; Operand INT; AfterValue INT; Step TEXT; Target TEXT; VariableName TEXT; Operation TEXT; Reason TEXT; ParentObjectType TEXT |
| AIProductionFilter | DecisionID INT; Player TEXT; City TEXT; BuildableKindName TEXT; ObjectType TEXT; Rule TEXT |
| AIPlayerFlavorState | StateID INT; PlayerID INT; EventType TEXT; Subject TEXT; Value INT |
| AICityFlavorState | StateID INT; PlayerID INT; CityID INT; EventType TEXT; Subject TEXT; Value INT |
| AIProductionEvent | ObservationID INT; DecisionID INT; Player TEXT; City TEXT; EventType TEXT; BuildableKindName TEXT; ObjectType TEXT; Currency TEXT; Result TEXT |

The logger registers these as Task2U tables (RegisterTable(..., true)), so their table operations are gated by MOD_AI_UNIT_DECISION_LOGGING. EnsureOpen opens the shared logger if either MOD_SQLITE_LOGGING or MOD_AI_UNIT_DECISION_LOGGING is enabled; the Task2U option alone is sufficient for these tables (SqliteLogger.cpp:67-95, 227-231, 323-379). SqliteLogger::BeginLogRow prepends live GameId and elapsed Turn and requires caller binds in registered order; bind types are checked. A null text pointer becomes the empty string. BeginLogBatch captures GameId/Turn at batch creation, buffers caller values, auto-flushes at the configured row cap, and requires explicit flush before destruction (SqliteLogger.h:216-350; SqliteLogger.cpp:227-379, 397-510, 541-608, 624-761). Current domain code batches terms over the root lifetime and candidates during root finalization; events, filters, summaries and flavor-state rows use immediate single-row inserts.

The source binds the registered columns as follows (AIUnitDecisionTrace.cpp:140, 162-170, 257-262, 341-371, 410-420):

- Decision: next ObservationID; root DecisionID; current player/city display names; the single consumed FlavorStateID or -1 on conflict; root caller; trigger; selection mode; winner kind/type; entry and observed post-queue head; OrderOutcome; ProposedAction.
- Candidate: DecisionID; candidate's player/city display names; buildable kind/object type; retained initial, sanity, and final weights; captured turns; PoolIndex only when callback says included (otherwise -1); selected flag; semantic reason.
- Term: DecisionID and root ordinal; ambient candidate labels; before/operand/after integers; Step, Target, VariableName, Operation and Reason; parent process symbol only for process-proxy arithmetic.
- Filter: DecisionID, ambient candidate labels, and the explicit rejection rule.
- Player/city flavor state: state sequence, numeric player/city identity, event and subject labels, integer value.
- Event: next ObservationID; supplied origin DecisionID (often 0 for unlinked completion); player/city display names; semantic event; order-mapped buildable kind/object type; currency and result.

All columns are non-null by this logger schema. Unknown identities use text UNKNOWN or integer sentinels such as -1; zero can also be a real score/value or an intentionally unlinked DecisionID, depending on column.

Two summary-field limits follow from the writers: DecisionAction is currently called from ChooseHurry, so ChooseProduction generally retains ProposedAction=NONE; and Weighted sets SelectionMode=WEIGHTED on callback entry even when it later receives MODE_UNIFORM/UNIFORM_DRAW. In the uniform case the term row’s Step/Reason identifies the uniform draw more accurately than the summary SelectionMode (AIUnitDecisionTrace.cpp:469-478; CvCityStrategyAI.cpp:1460-1466).

Schema mismatch is not migrated: RegisterTable drops and recreates a table whose existing schema differs (SqliteLogger.cpp:264-283). The logger writes to cache-folder stats.db (SqliteLogger.cpp:67-95).

## Public C++ trace API

Declarations are in AIUnitDecisionTrace.h:7-29. These signatures are the current supported interface; several integer arguments are context inputs and not all become table fields.

Current declarations, with the parameter names from their definitions:

- int CurrentDecision()
- enum PROCESS_UNIT_PROXY = -2
- void DecisionContext(const char* trigger)
- void DecisionAction(const char* action)
- void Duration(int before, int turns, int after)
- void ProductionOrderResult(const CvCity*, int decision, const char* outcome)
- void ProductionEvent(const CvCity*, const char* eventType, int order, int object, int origin = 0, const char* currency = "NONE", const char* result = "APPLIED")
- Action::Begin(const CvCity*, int order, int object, int yield, bool investment = false, int origin = 0); Action::Success(bool investment = false); Action destructor emits if enabled
- bool Configured(); bool Enabled(); bool PlayerEnabled(int player)
- void SetCandidate(int kind, int object = -1); void SetObject(int object)
- void Arithmetic(const char* termID, int player, int city, int unit, int site, const char* target, const char* nativeOperator, int before, int operand, int after)
- void ResetFlavorObservation()
- void PlayerFlavorState(int player, const char* event, const char* subject, int value)
- int CacheFlavorState(const CvCity*)
- void CityFlavorState(const CvCity*, const char* event, const char* subject, int value)
- void Reject(const char* rule, bool scoreCaused, int score = 0)
- void Recommendation(int unit, int role, int before, int turns, int after)
- void ConsumeFlavorState(int state)
- void Event(const char* event, const char* termID, int player, int city, int kind, int object, int before, int after, const char* detail = "")
- void Weighted(const char* callbackEvent, int a, int b, int c)
- Scope::Begin(const char* caller, int player, int city); Scope destructor finalizes/restores

Scope and Action are noncopyable. Configured/Enabled/PlayerEnabled separate the option gate, active-root state and majors-only player check. Event’s player/city integer arguments and Arithmetic’s player/city arguments are not used by their definitions to select the output context; rows use the current ambient scope (AIUnitDecisionTrace.cpp:391-403, 428-468). Do not assume those arguments create a root or provide a candidate-city override.

## Term, site, and reason semantics

AIProductionTerm is an ordered trace of selected observations, not a generic event payload:

- Sequence is the root ordinal assigned when Term is called. Candidate arithmetic is held pending and emitted at finalization; pruning or rejection can leave gaps.
- Step is a family label mapped from t001–t043, or a special label such as DURATION_REWEIGHTING, ROLE_RECOMMENDED, WEIGHTED_SELECTION_DRAW, or UNIFORM_SELECTION_DRAW.
- Target maps iBonus to SANITY_BONUS, iFlavorWeight/sanity to SANITY_SCORE, recommendation to RECOMMENDATION_WEIGHT, competition to COMPETITION_WEIGHT, and selection to SELECTION. VariableName retains iBonus/iFlavorWeight and shared duration variable iTurns where applicable.
- Operation is ADD, SUBTRACT, MULTIPLY, DIVIDE, ASSIGN, DURATION, REJECT, RECOMMENDED, or DRAW in the current paths. Arithmetic records only changed iBonus/iFlavorWeight values. The macros in AIUnitDecisionTrace.h:33-48 pass before, computed operand, and after around native accumulator mutations.
- BeforeValue/Operand/AfterValue are arithmetic operands only for arithmetic rows. Semantic markers use zero placeholders; interpret them through Operation/Step/Reason. Duration uses its turns as Operand. Recommendation terms use Reason=role=<numeric role>; ROLE_RECOMMENDED markers record the role in BeforeValue and recommendation weight in AfterValue.
- The public arithmetic site integer is not persisted: WriteTerm explicitly ignores it. It is used only to identify the nine t042 NEED-strategy cases and put the strategy type in Reason (AIUnitDecisionTrace.cpp:120-140, 391-403). Other branch/source-site identity cannot be recovered from a term row alone.
- Reason carries local semantic text: a t042 strategy name, role text, a rejection rule, RAW_FALLBACK, or selector draw metadata. It is not a standardized universal reason taxonomy. Selection-wide terms have Target=SELECTION and must be interpreted once per root, not as candidate arithmetic.

Hard rejections call Reject(rule, false), clear pending candidate terms, and optionally write AIProductionFilter when FILTERS is enabled. The filter table is opt-in and records only explicit instrumented rules, not every native trainability/admission failure. Score-caused negative rejection is retained as a term and a zero-score candidate. A candidate that is never scored and never reaches the final pool may be pruned altogether (AIUnitDecisionTrace.cpp:410-420).

## Reusable non-unit and application coverage

City production already wraps ChooseProduction and ChooseHurry in the same root scope (CvCityStrategyAI.cpp:708-715, 1195-1203). Shared candidate hooks observe base, duration, POST/fallback stage, selection mode, selected kind/object and candidate city label for ordinary units/buildings/projects/processes. Weighted observes callback-confirmed final-pool membership and draw metadata (AIUnitDecisionTrace.cpp:469-478); root/candidate serialization is in AIUnitDecisionTrace.cpp:341-371. This is reusable for non-unit candidate context and final choice, with class-specific stage limits. There is no non-unit equivalent of the unit scorer’s ordered arithmetic trace: Arithmetic explicitly accepts only iBonus/iFlavorWeight, and Reject is also hooked to unit sanity paths.

ProductionOrderResult and CurrentDecision connect strategy pushOrder call paths to root OrderOutcome and observed queue head (CvCityStrategyAI.cpp:1155-1182; CvCity.cpp:29398-29401, 29459-29462). This is queue application evidence for production decisions, not a separate Event row. For Hurry, DecisionAction is a proposal/nomination label; final applied spending is observed later.

**Queue sampling and no-attempt defaults — VERIFIED_IN_SOURCE at Task2U `f816cee1961bc440d855ec188abad5650c183ba3`:** Scope::Begin captures ProductionBeforeObjectType from the native queue head at root entry and initializes ProductionAfterObjectType=UNKNOWN and OrderOutcome=NONE (AIUnitDecisionTrace.cpp:304-323). ProductionOrderResult updates the latter fields only for an active matching ChooseProduction root, player, city and DecisionID; it reads the native head at the successful pushOrder boundary or immediately before the existing rejection return (AIUnitDecisionTrace.cpp:249-255). STARTED means no previous head at pushOrder entry; RESELECTED means the previous head had the submitted order kind and object; REPLACED means another previous head; REJECTED records failed native admission. These labels are independent of WinnerObjectType. Native queue clearing precedes the rejection check, so rejection can leave an empty head. With no matching observed application, including ChooseHurry, after remains UNKNOWN and outcome NONE; UNKNOWN alone cannot distinguish an observed empty queue from an unobserved application. The previous head used to classify a push is captured at pushOrder entry, separately from the root-entry before field. This is emitter-source evidence; no new DLL compilation or matching runtime recording was performed.

ProductionEvent and stack Action are the reusable semantic outcome path for purchases/investments and successful production completions. Action::Begin establishes item/currency/result context; callers call Success only after actual success; the destructor emits APPLIED/FAILED. Completion sites emit PRODUCTION_COMPLETED with origin 0, so completion is deliberately not linked to a prior decision/queue choice (AIUnitDecisionTrace.cpp:249-279; CvCity.cpp:29890, 30021, 30092, 31042-31043, 31317-31318). These APIs cover generic production outcomes without inventing another logger path.

AIPlayerFlavorState and AICityFlavorState are sparse state-event records: first observation can emit base player flavors and active strategies/grand strategy, city strategies and specialization; later hooks emit deltas/events. A cache rebuild returns a sparse state cutoff, and a decision can carry one FlavorStateID when the consumed cache state is identifiable (AIUnitDecisionTrace.cpp:159-226, 404-409; CvCityStrategyAI.cpp:351-375, 435-535). They are not full signed vector snapshots, per-candidate flavor breakdowns, or producer histories. FlavorState rows have no DecisionID and flavor IDs are not foreign keys enforced by the schema.

## Player-level root and best-city candidate constraints

The existing string columns can carry an explicit pseudo-kind/object contract without adding a schema column. For a per-building-class player root, use BuildableKindName=WONDER_CITY and ObjectType=CITY:<numeric native city id>; DecisionTrigger identifies the building/class for that root. WinnerKindName/WinnerObjectType plus the selected candidate row then identify the chosen city, so a separate WinnerCity field or numeric CityID column is not inherently required. This is bounded to a root that selects one city per class.

The selected implementation still needs small domain changes for that encoding:

- Root admission is hard-coded to ChooseProduction/ChooseHurry, and root entry reads the city queue head (AIUnitDecisionTrace.cpp:304-330). Add an explicit player-root path that skips queue-head capture, for example Scope::BeginPlayer(const char* caller, int player). The summary City can be UNKNOWN; DecisionTrigger can carry the per-root building/class key.
- Add WONDER_CITY to KindName and map its object integer to the canonical text CITY:<id> in Symbol. The candidate key is already (kind, object), so with one root per class and one candidate per city it distinguishes those rows. Keep a nested candidate Scope::Begin("WonderCityCandidate", player, cityID) around each city candidate so the existing ambient city label in Candidate/Term rows resolves to that city name.
- If the same city can occur more than once in one class root, the current key still collapses those duplicates. Establish that it cannot happen or add a stable candidate discriminator to the in-memory key. Do not add a column solely for that case if candidate identity can be encoded unambiguously in the existing text object field.
- ParentObjectType is currently special-cased for a process-unit proxy: the writer resolves its integer as a PROCESS type (AIUnitDecisionTrace.cpp:43-45, 120-140, 374-382). It cannot be passed a building/class ID unchanged. If per-term class labels are required, change only the domain writer's semantic-string handling for this existing TEXT field; otherwise DecisionTrigger already supplies the one-class root identity to every linked term. The schema itself can hold the class string.

Minimal reuse recommendation: retain the seven-table logger and row builders, root summary, selector callback, term batch, pending-term lifecycle and Event/Action outcome paths. Add only player-root admission/queue bypass and the pseudo-kind/object resolver, plus candidate-city context where the summary rows need a readable city label. Keep the existing city-root path unchanged. No building arithmetic is proposed here.

## Exact code anchors used

- Schema and domain writer: CvGameCoreDLL_Expansion2/AIUnitDecisionTrace.cpp:87-150, 257-279, 281-479.
- Public API: CvGameCoreDLL_Expansion2/AIUnitDecisionTrace.h:5-51.
- Generic SQLite schema, binds and batches: CvGameCoreDLL_Expansion2/SqliteLogger.h:213-350; SqliteLogger.cpp:67-95, 227-379, 397-510, 541-608, 624-761.
- Root/candidate and selector call sites: CvCityStrategyAI.cpp:708-715, 738-796, 1016-1140, 1155-1203, 1373-1466, 1821-1833.
- Unit-only scorer/recommendation hooks: CvUnitProductionAI.cpp:103-125, 127-205, 221-251 and the arithmetic call sites throughout CheckUnitBuildSanity.
- Queue/purchase/completion outcomes: CvCity.cpp:29398-29462, 29890, 30021, 30092, 31042-31477.

## Coordinator spot-check: sparse flavor emission gate

At f816cee, `FlavorReady` checks player/options/flavors, positive game database ID and enabled logger, **not active DecisionID** (`AIUnitDecisionTrace.cpp:172–176`). `PlayerFlavorState`, `CityFlavorState`, and `CacheFlavorState` can therefore emit sparse state rows outside a city decision; CacheFlavorState is called at native FlavorUpdate completion (`CvCityStrategyAI.cpp:374`). ObservePlayer emits one baseline flavor vector plus active strategy/GS state per observed player; ObserveCity emits active city strategies/specialization. This is bounded sparse state evidence, not root-only term emission or an exhaustive object/DB operand dump. The Task3B prohibition is on new initialization/detailed streams; new frozen/cumulative vectors must persist only at admitted root consumption. Do not misreport the existing sparse state writers as requiring Enabled().
