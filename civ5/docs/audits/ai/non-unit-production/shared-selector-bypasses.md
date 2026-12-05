# Task 3A — shared selector integration and production bypasses

## Status and authority

- **VERIFIED_IN_SOURCE:** gameplay target is ~/civ5/baseline/vox-populi/5.4.8, HEAD 7307aefdf985a4f401a7996a896283557b896e2b. Telemetry comparison target is separately ~/civ5/scratch/task-2u-vp548, HEAD f816cee1961bc440d855ec188abad5650c183ba3; it establishes instrumentation coverage only.
- **VERIFIED_IN_SOURCE:** this is the shared non-unit selector and bypass boundary. Reuse the current 5.4.8 contracts in docs/audits/ai/city-production.md §§1–5, 7–14 and the unit owner’s current telemetry contract; do not infer anything about unit scorer internals here. Building/project/process helpers own their detailed score terms.
- No DB snapshot, DLL compilation, or runtime result was used. No gameplay/runtime claim is made.

## Entry roots and wrapper bypasses

The six normal triggers converge on CvCityAI::AI_chooseProduction: city initialization (CvCity.cpp:1119-1122), enabling automation (CvCity.cpp:22059-22079), queue completion/removal (CvCity.cpp:29605-29611), production-turn reconsideration (CvCity.cpp:31933-31942), specialization interruption (CvCitySpecializationAI.cpp:356-365), and human-to-AI takeover (CvGame.cpp:5499-5504). These labels and call meanings are already mapped in ai/city-production.md §2. In Task2U the wrapper passes these triggers into the normal strategy root; trigger-specific gate or direct-action exits happen before that root.

CvCityAI::AI_chooseProduction(bool bInterruptWonders, bool bInterruptBuildings) executes these early returns/direct choice before ChooseProduction (CvCityAI.cpp:74-168):

1. Always protect the current spaceship-part unit at queue head (isProductionSpaceshipPart(), CvCityAI.cpp:80-82; predicate is current getProductionUnit() with CvUnitEntry::GetSpaceshipProject()!=NO_PROJECT, CvCity.cpp:11116-11129).
2. Under MOD_BALANCE_CULTURE_VICTORY_CHANGES, protect current PROJECT_UTOPIA_PROJECT (CvCityAI.cpp:84-90).
3. For a current building, CvWonderProductionAI::IsWonder determines the wrapper wonder case. A wonder returns if wonder interruption is forbidden; otherwise any current building returns if building interruption is forbidden (CvCityAI.cpp:94-106). A current wonder therefore needs both permissions to proceed past this gate.
4. If no current wonder, bInterruptWonders is true, a desired wonder exists, this city is its IsBestForWonder city, and the player owns at least one UNITAI_ENGINEER, the wrapper directly pushes it (CvCityAI.cpp:108-160). Possession is only a gate; the Engineer is not spent here. It does not run ordinary candidate admission, scoring, or weighted selection. The push is ORDER_CONSTRUCT with bSave=false,bPop=false,bAppend=false,bRush=false; application rechecks construct legality. It also logs the selected item through LogCityProduction, but never reaches a ChooseProduction root. The direct branch does not clear AI_chooseProductionDirty; the normal delegation branch does so after the selector returns (CvCityAI.cpp:145-166).

Otherwise the wrapper calls CvCityStrategyAI::ChooseProduction(NO_BUILDING,NO_UNIT,bInterruptBuildings,bInterruptWonders) (CvCityAI.cpp:162-166). Inside the shared chooser, a call with building interruption enabled returns early if a combat/ranged unit is already producing (CvCityStrategyAI.cpp:701-710); it also returns for a current world wonder when wonder interruption is false (CvCityStrategyAI.cpp:713-715). The latter is a second, world-wonder-only guard. The wrapper's ordinary building protection usually stops first.

## Normal mixed selector: exact stage order

CvCityStrategyAI::ChooseProduction is one competition for ordinary/special units, buildings/wonders, projects, and processes (CvCityStrategyAI.cpp:698-1147). The ordered contract below is the selector contract for instrumentation, not a new scorer audit.

### PRE admission and sort

The lists are cleared, then candidate enumeration/insertion runs in this order (CvCityStrategyAI.cpp:718-891):

1. Operation-demand unit, then army-recommended unit, each as its own buildable kind.
2. Ordinary units in game-unit definition order: ignore argument, native canTrain with same-current-unit continuation flag, automated-human work-rate/noncombat filters, then positive cached unit weight.
3. Buildings in game-building definition order: valid definition; annexable-puppet era/maintenance filters; automated-city deficit and automated-human wonder filters; native canConstruct with total-count/current-building context; positive cached building weight. Wonders use CITY_BUILDABLE_BUILDING.
4. Projects in definition order: native canCreate with current-project context; puppet limited-project exclusion; positive cached project weight.
5. Processes only when raw production is at least 500 hundredths (5 production/turn) or PRE is empty. Native canMaintain is checked first. The cached process weight is then replaced by literal 100 when getDefenseValue()>0; only positive resulting weight is admitted (CvCityStrategyAI.cpp:863-890).

The admitted vector is stable-sorted by its stored weight, then LogPossibleBuilds(...,"PRE") marks raw PRE (CvCityStrategyAI.cpp:893-895). PRE absence can result from native legality, a source-side filter, nonpositive cache weight, or ignored item; it does not prove sanity was called. This distinction is important for building/project/process filter evidence. Keep detailed admission policy in admission-callers.md and the corresponding helper owner.

### Sanity, duration, POST, raw fallback

Sorted PRE entries are dispatched by buildable kind in order. Special operation/army unit entries get their muster-context gate before unit sanity. Ordinary units call unit sanity; buildings, processes, and projects call their respective sanity helper (CvCityStrategyAI.cpp:899-982). Positive helper outputs are inserted into m_Buildables with m_iValue replaced by the returned score; rejected entries are omitted. Non-unit helper arithmetic is out of this role.

Then ReweightByDuration(m_Buildables) runs, the competition list is stable-sorted, and LogPossibleBuilds(...,"POST") runs (CvCityStrategyAI.cpp:984-988). Finite items use the existing getProductionTurnsLeft(object,0) estimate; processes are assigned literal one turn at admission. The native finite-item estimate returns at least one (`CvCity.cpp:11567-11621,11794-11814`); the process selector sets one explicitly. ReweightByTurnsLeft itself is exactly int(double(weight) / pow(double(turns), base + turns * perTurn)) and has no zero guard (CvCityStrategyAI.cpp:1748-1759, 2261-2267). Zero is therefore not a normal candidate value. Instrument actual helper input/output at this existing site; do not compute the power a second time or add a zero clamp.

If POST is empty, the code replaces m_Buildables with the already sorted m_BuildablesPrecheck after POST logging and after the duration call (CvCityStrategyAI.cpp:990-992). This is raw fallback: scores bypass sanity and duration discount. It includes special operation/army candidates even if their second-pass context failed. An empty PRE remains no choice. In baseline source there is no separately named FINAL log stage. In current Task2U, the retained AIProductionCandidate final pool is built from POST when nonempty or explicit POST_FALLBACK events when fallback occurs; it represents the selector input, not an invented second POST. Keep PRE, empty POST, fallback, and final pool distinct.

### Continuation, victory-project scan, defense, weighted choice

For nonempty final input, the code computes rush threshold as AI_ATTEMPT_RUSH_OVER_X_TURNS_TO_BUILD * TrainPercent / 100 with integer arithmetic (CvCityStrategyAI.cpp:996-998). It scans the stable-sorted final list while weight >= topWeight/2 using integer division; it stops after the first continuation/override (CvCityStrategyAI.cpp:1001-1067).

- Same current unit, including operation/army kinds, continues when encountered in-band.
- Same current building continues only with !bInterruptBuildings; ordinary wrapper protection normally returns before this branch is reached.
- A project with non-null info is selected immediately if its GetVictoryPrereq() is not NO_VICTORY and GC.getGame().isVictoryValid(ePrereqVictory) (CvCityStrategyAI.cpp:1036-1056). The test is the project's VictoryPrereq field plus global victory validity; it is not a project-name or active-player-strategy test. Current same-project continuation is tested after this clause in the same loop iteration. Rank order matters: an earlier in-band current unit/project may terminate before a later victory project, while the first in-band valid victory project may win before lower candidates. Because fallback list is scanned too, raw PRE victory projects can still receive this override after all sanity outputs disappeared.
- Current processes are deliberately ignored for continuation (CvCityStrategyAI.cpp:1059-1065).

If no continuation/victory project won, only a top-ranked process with getDefenseValue()>0 gets deterministic selection, and only under MOD_BALANCE_VP (CvCityStrategyAI.cpp:1071-1084). Otherwise the existing cutoff-weighted helper runs with handicap CityProductionChoiceCutoffThreshold and seed CvSeeder::fromRaw(0x0e36d18b).mix(cityID) (CvCityStrategyAI.cpp:1085-1089). The canonical owner covers helper cutoff/draw details; do not add a second RNG call. Selection modes currently represented by Task2U include CURRENT_PRODUCTION_CONTINUED, VICTORY_PROJECT_OVERRIDE, DEFENSE_PROCESS_OVERRIDE, WEIGHTED, and NO_CHOICE.

### Selected intent, push, and native outcome

Rush is true only when selected m_iTurnsToConstruct is strictly greater than the scaled threshold. The chooser logs selected intent before queue application (CvCityStrategyAI.cpp:1092-1095). Its pushes are:

| Selected kind | Order | Exact flags |
|---|---|---|
| Unit, operation unit, army unit | ORDER_TRAIN, default UnitAI | false,true,false,bRush |
| Building/wonder | ORDER_CONSTRUCT | false,true,false,bRush |
| Project | ORDER_CREATE | false,true,false,bRush |
| Process | ORDER_MAINTAIN | false,true,false,false |

These are (bSave,bPop,bAppend,bRush) (CvCityStrategyAI.cpp:1096-1138). bPop=true clears the whole queue before native order legality is checked; pushOrder returns void. It rechecks canTrain, canConstruct, canCreate, or canMaintain and returns on failure; success stores/starts the order and updates making counts as applicable (CvCity.cpp:29317-29445). Thus SELECTED and candidate Selected=1 prove chosen intent; only the downstream push result plus observed queue head proves accepted application. Rejection can leave the queue empty. The selector then updates settler skipped-over counters regardless of push acceptance (CvCityStrategyAI.cpp:1142-1147).

Current Task2U links normal selector push calls to ProductionOrderResult by passing the active DecisionID as an added diagnostic pushOrder argument; that callback records STARTED, RESELECTED, REPLACED, or REJECTED and observed queue head (CvCityStrategyAI.cpp:1155-1182; CvCity.cpp:29400,29461 in telemetry source). The selected-list event's m_iValue is not a reliable final competition score: after normal sanity it retains the pre-duration sanity result, while CvWeightedVector holds the duration-adjusted weight; on fallback it retains raw PRE. Use the candidate's stored FinalWeight for final selector weight.

## Player-level spaceship/Utopia controller

CvPlayer::doTurnPostDiplomacy calls AI_doSpaceshipAndUtopiaProduction() before iterating cities (CvPlayer.cpp:10413-10418). The controller exits for isHuman(ISHUMAN_AI_CITY_PRODUCTION) or minor civ (CvPlayerAI.cpp:2522-2525). Its behavior bypasses the normal city selector and directly changes city queues.

### Gate and choice state

- It resolves PROJECT_UTOPIA_PROJECT optionally. bCanBuildUtopia is set only when MOD_BALANCE_CULTURE_VICTORY_CHANGES is on, the project exists, and player-level canCreate accepts it (CvPlayerAI.cpp:2527-2532). If false and GetNumSpaceshipPartsBuildableNow(true)==0, it returns (2534-2535).
- GetNumSpaceshipPartsBuildableNow(true) is zero if VICTORY_SPACE_RACE is invalid or the SPACE_RACE_TRIGGER_PROJECT (Apollo) is absent; otherwise it sums tech-qualified spaceship project MaxTeamInstances - team project count. Passing true intentionally does not subtract already-production cities (CvPlayer.cpp:48477-48520). The helper obtains the six-part residual from 6 - GetSSProjectCount(false) (CvPlayerAI.cpp:2254-2258).
- GetBestCitiesForSpaceshipParts() returns empty without a capital, with zero parts still needed, or zero parts currently buildable (CvPlayerAI.cpp:2246-2258). It scans cities and excludes puppets, siege, resistance, razing, danger-of-falling, cities beyond distance 40 absent mutual airlift, world-wonder production, and production of a project whose GetVictoryPrereq() equals VICTORY_CULTURAL (2273-2311). The Utopia exclusion compares the project field directly; it does not itself call isVictoryValid for that culture victory.
- For each eligible city it temporarily switches citizen focus to production, calls getProductionTurnsLeft for the first unit definition whose GetSpaceshipProject()!=NO_PROJECT, then restores prior focus. It estimates transport as distance/15, +2 if there is no access to the capital landmass, reduced to at most 1 with mutual airlift. Existing progress is the maximum representativeTurns - turnsLeft(partUnit) over progressed spaceship units; it initializes vTotalTurns=-existingProgress. For each still-needed part, it greedily chooses the city minimizing vTotalTurns[i] + representativePartTurns + transportTurns, then adds the representative turns to that city's total. The final city sort weight is vTotalTurns + existingProgress + 2 if already producing a spaceship part. Stable sort output is truncated to min(candidateCities, currentlyBuildableParts); the source comment describes selecting the worst city set so stronger cities remain available for later parts (CvPlayerAI.cpp:2313-2463).
- GetBestCityForUtopiaProject() resolves the same project, requires player canCreate, then excludes puppet, siege, resistance, razing, danger, current spaceship-part production, and city canCreate failures. It temporarily changes/restores production focus around getProductionTurnsLeft(eUtopia,0) and keeps the strictly smallest turn count (ties keep the earlier city) (CvPlayerAI.cpp:2469-2517).

**Option nuance:** MOD_BALANCE_CULTURE_VICTORY_CHANGES gates the wrapper's Utopia protection and the controller's bCanBuildUtopia early-return bypass (CvCityAI.cpp:84-90; CvPlayerAI.cpp:2527-2535). The subsequent GetBestCityForUtopiaProject() call has no explicit option test (CvPlayerAI.cpp:2538-2539,2469-2517); it relies on project presence and native canCreate. Do not report that the helper itself is option-gated. Project victory field is exactly CvProjectEntry::GetVictoryPrereq(); ordinary selector victory continuation additionally requires GC.getGame().isVictoryValid(ePrereqVictory).

### Cancellation, Utopia assignment, spaceship resume/assignment

After calculating the two city selections, the controller visits cities in this exact order (CvPlayerAI.cpp:2541-2660):

1. Any current spaceship-part producer outside the chosen part-city vector has clearOrderQueue(). A current Utopia project outside the chosen Utopia city is also cleared. Only non-best spaceship cancellation has an explicit plan log; Utopia cancellation has none (2544-2561).
2. If a Utopia city exists and is not already producing the project, it pushes ORDER_CREATE with (bSave=false,bPop=true,bAppend=false,bRush=false) (2563-2565).
3. The part-assignment city list excludes the Utopia city. A chosen city already producing a part is retained. Every other chosen city has its queue cleared and becomes available for a part (2567-2585).
4. First pass resumes existing progress: for each available city, scan unit definitions in order and push the first spaceship-part unit that is canTrain and has getUnitProduction()>0; it logs “CONTINUING INTERRUPTED” (2590-2625). “Resume” is item-production progress, not preservation of its old queue entry.
5. Second pass assigns any remaining available city with no current production unit: scan unit definitions and push the first spaceship-part unit that is canTrain; it logs “STARTING” (2628-2659).

All controller pushes use bSave=false,bPop=true,bAppend=false,bRush=false: Utopia is ORDER_CREATE; spaceship parts are ORDER_TRAIN with the part's default UnitAI. They pass no Task2U DecisionID (and baseline has no such argument). Each rechecks native legality after the caller has already explicitly cleared the queue, so failed application leaves no old queue. Assignment is selection/proposal; actual queue head is the postcondition. Space-part legacy plan logging is guarded by GC.getLogging(); direct Utopia assignment/cancellation and several queue clears have no equivalent structured record.

## Current telemetry coverage and smallest hook map

Current Task2U scope admission is hard-coded to ChooseProduction and ChooseHurry (AIUnitDecisionTrace.cpp:297-330). ChooseProduction opens its root before its own military-unit/world-wonder early returns (CvCityStrategyAI.cpp:708-715); non-unit candidates reuse PRE/POST/fallback, selection, and normal queue-result capture. The summary stores WinnerKind/Object and OrderOutcome, but ChooseProduction does not call DecisionAction, so ProposedAction normally remains NONE. Seven-table schema and semantics are in telemetry.md and ai/units/production.md §13. There is no non-unit ordered arithmetic trace yet; scorer helpers own that surface.

The following gaps are outside that existing root and require sparse, root-scoped handling:

| Source boundary | Current gap | Minimum future observation site |
|---|---|---|
| CvCityAI::AI_chooseProduction wrapper guards/direct wonder (CvCityAI.cpp:80-160) | Space/Utopia/building/wonder protections emit no decision root. Direct desired-wonder log invokes LogCityProduction while no decision is active, so the Task2U Event hook is inert; push receives no diagnostic ID. | For protected exits, one semantic Event carrying trigger, protected queue-head kind/object, and reason is enough; it is not a selected alternative. For direct desired-wonder selection, open a city decision root only on the direct branch (DecisionType=AI_chooseProduction, SelectionMode=DIRECT_DESIRED_WONDER), record the selected object/gate context, and pass its ID into the existing ProductionOrderResult path. Do not add a second root around ordinary delegation. |
| CvPlayerAI::AI_doSpaceshipAndUtopiaProduction (CvPlayerAI.cpp:2522-2660) | No root, no structured cancel/resume/assignment observations, and controller pushes carry no origin ID. A list of legacy messages is not a linked application outcome. | One player-level controller Decision when the function actually enters allocation, with city assignment outputs captured at the existing helper computation sites; sparse Events for each not-best cancellation, Utopia proposal, spaceship-progress resume, and new part proposal, then accepted/rejected result tied only to actual controller pushes. Give each event explicit target-city context: current Event ignores its player/city integer arguments and writes ambient context, while ProductionOrderResult rejects a city different from the city-root context (AIUnitDecisionTrace.cpp:250-255,428-468). A small controller-specific outcome hook/Event is therefore needed for cross-city order results. Keep this separate from per-city normal ChooseProduction; these are independent decisions, not competing candidates rescored by it. |
| Existing direct queue mutation inside controller (clearOrderQueue, pushOrder) | Some clears have no legacy log; direct pushes bypass ProductionOrderResult. | Observe exact clear/proposal/result call sites above; do not globally instrument every clearOrderQueue, pushOrder, or project/building mutation path. Do not re-call canCreate, canTrain, GetBestCitiesForSpaceshipParts, or GetBestCityForUtopiaProject for logging. Capture native boolean/turn values already computed and helper outputs at their existing boundaries. |

For the spaceship allocation root, city filters, estimates, greedy per-part city comparisons, final selected city vector/weights, and Utopia best-city estimate are decision provenance; they are not ordinary AIProductionCandidate scores and have lower-is-better allocation semantics. If represented in existing text fields, label the semantic term/site and objective explicitly. Do not encode -turns as a native score or reuse normal weighted-selector PoolIndex semantics. Root/schema identity and multi-city representation remain coordinator-owned.

**Potential measured side effect:** both city-selection helpers temporarily call SetFocusType(CITY_AI_FOCUS_TYPE_PRODUCTION,true) and restore the previous focus (CvPlayerAI.cpp:2328-2334,2503-2509). Telemetry must read those same computed values at their current sites; it must not run helpers again, mutate focus to obtain a second estimate, or reorder the restore.

## Uncertainty / blockers

- **VERIFIED_IN_SOURCE:** selected branch logic, option gates, project/unit fields, direct push flags, and queue-clearing order are established above.
- **INFERRED / not runtime tested:** observed AIProductionEvent text is not sufficient to reconstruct the multi-city spaceship allocation algorithm without the existing helper's intermediate values; legacy spaceship planning messages do log some estimates and selected cities, but are not structured telemetry and their runtime enablement was not tested.
- No unresolved source semantic fact blocks an instrumentation site map. Effective CustomModOptions/GameDB values and behavior in a live loaded mod stack remain outside this source audit.

