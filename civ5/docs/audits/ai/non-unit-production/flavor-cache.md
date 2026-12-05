# Task 3A — non-unit flavor/cache audit

## Scope and evidence

- Gameplay authority: clean VP 5.4.8 baseline `7307aefdf985a4f401a7996a896283557b896e2b` (`~/civ5/baseline/vox-populi/5.4.8`).
- Telemetry authority: clean Task 2U tree `f816cee1961bc440d855ec188abad5650c183ba3` (`~/civ5/scratch/task-2u-vp548`).
- **VERIFIED_IN_SOURCE**: city `FlavorUpdate` and all three non-unit cache implementations; player wonder recipient routing, cache update and serialization; object-flavor DB loaders; Task 2U sparse state emitter and cache-state cutoff.
- No effective DB was queried, and no runtime/build claim is made. Exact loaded coefficient rows and numerical candidate products therefore remain unresolved.

## City building / project / process cache

`CvCityStrategyAI::FlavorUpdate` resets building, unit, project and process weights, then loops all flavor IDs and passes `GetLatestFlavorValue(flavor)` to each sub-AI (`CvCityStrategyAI.cpp:349–368`). The default getter maps a negative stored recipient value to **0** without rewriting storage (`CvFlavorManager.cpp:88–99`). The input to every object cache is therefore `F_city[f] = max(0, signed_city_latest[f])` at that callback. It is the city recipient layer: player-only flavors and direct grand-strategy reads are not implicitly added.

For a valid object entry `x`, the cached seed after one full rebuild is (building entries are the city's `GetPossibleBuildings()` set; projects and processes enumerate their game entries):

```text
W_building[b] = Σ_f BuildingEntry[b].GetFlavorValue(f) × F_city[f]
W_project[p]  = Σ_f ProjectEntry[p].GetFlavorValue(f)  × F_city[f]
W_process[q]  = Σ_f ProcessInfo[q].GetFlavorValue(f)   × F_city[f]
```

There is no normalization, root, clamp, absolute value or positivity rule in these cache loops. Each `AddFlavorWeights` returns early only when its flavor multiplier is zero; otherwise it adds the signed integer product to each non-null object entry using `int` arithmetic (`CvBuildingProductionAI.cpp:84–102`, `CvProjectProductionAI.cpp:71–90`, `CvProcessProductionAI.cpp:76–95`). Thus absent coefficients loaded as zero contribute zero, negative coefficients can lower a cache, and a final cache can be zero or negative. No overflow widening/guard is visible in these operations. `GetWeight` returns that cached value directly (`...ProductionAI.cpp:104–108`, `...:92–96`, `...:97–101`). Generic city admission requires positive building/project/process weight, though the process defense-value override sets its candidate weight to 100 after reading the cache (`CvCityStrategyAI.cpp:863–888`); downstream admission must not be mistaken for cache clamping.

### Data path

- Building entries load `Building_Flavors` by `BuildingType`; projects load `Project_Flavors` by `ProjectType`; processes load `Process_Flavors` by `ProcessType` (`CvBuildingClasses.cpp:969`, `CvProjectClasses.cpp:164`, `CvInfos.cpp:8543`).
- Each call is `CvDatabaseUtility::SetFlavors`, which delegates to `PopulateArrayByValue` keyed through `Flavors.ID` joined to `FlavorType`, filtered by the object's `Type`, and reads `Flavor` into a zero-initialized flavor array (`CvDatabaseUtility.cpp:341–350, 260–303`). The corresponding source SQL surfaces include `(2) Vox Populi/Database Changes/AI/BuildingFlavorSweeps.sql`, `ProjectFlavorChanges.sql`, and `ProcessFlavorSweeps.sql`; they establish provenance/load transformations, not effective final values.
- Building and project getters return 0 if their flavor array is absent; process getter has a `-1` null-array fallback (`CvBuildingClasses.cpp:4469–4474`, `CvProjectClasses.cpp:257–269`, `CvInfos.cpp:8513–8518`). The normal loaded path allocates the array through `SetFlavors`; no malformed/uninitialized-entry behavior was DB-tested.

## Player-level wonder cache

`CvWonderProductionAI` is initialized as a non-city flavor recipient (`CvPlayer.cpp:2071`), registered with the initialized manager using default propagation on a new player (`CvPlayer.cpp:2122`; `AddFlavorRecipient` calls `SetFlavors` if the manager is initialized, `CvFlavorManager.cpp:232–243`). `ChangeActivePersonalityFlavors` sends signed deltas only to non-city recipients, while `ChangeCityFlavors` sends deltas only to city recipients (`CvFlavorManager.cpp:284–318`). The wonder cache therefore consumes the player recipient's personality/active-player layer, not each city's signed vector and not a direct grand-strategy-derived value.

For each wonder building `b`, one callback adds:

```text
W_wonder[b] += Σ_f BuildingEntry[b].GetFlavorValue(f)
                         × max(0, wonder_recipient_latest[f])
```

The coefficient is the same `Building_Flavors` coefficient as city building valuation, limited to entries for which `IsWonder` is true (`CvWonderProductionAI.cpp:96–127`). **Unlike the city caches, `FlavorUpdate` does not call `Reset`.** Search of the selected source finds `Reset` only in `Init` (`CvWonderProductionAI.cpp:34–63`); no other caller exists. Consequently this is not a cache of the current player flavor vector after the first update. `SetFlavors` replaces the recipient vector and calls `FlavorUpdate`; `ChangeFlavors` first adds its delta to signed recipient latest and then calls `FlavorUpdate` (`CvFlavorManager.cpp:49–86`). In either case, wonder `FlavorUpdate` adds the *whole current nonnegative vector* again to existing weights.

If `R_t` is the recipient vector on callback `t`, then since the most recent `Reset` the actual cache is path-dependent:

```text
W_t[b] = W_(t-1)[b] + Σ_f coefficient[b,f] × max(0, R_t[f])
```

Thus each strategy delta adds the post-delta full vector, not just that delta's product. A negative input clamps to zero for this callback; it does not subtract earlier products. A base `SetFlavors` likewise appends the base vector instead of replacing the cached seed. With signed coefficients, updates can add signed products, but the cache itself is not clamped. `GetWeight` returns the accumulated value; `ChooseWonder` uses it, with an additional ×25 for an already-started wonder before duration/sanity (`CvWonderProductionAI.cpp:129–136, 150–183`).

### Wonder save/load boundary

Wonder serialization stores only `m_WonderAIWeights` (`CvWonderProductionAI.cpp:65–83`); the base-class signed `m_piLatestFlavorValues` is not included. Player serialization does persist the wonder AI and the flavor manager (`CvPlayer.cpp:45745–45757`), then re-registers the wonder recipient with `bPropegateFlavorValues=false` while loading (`CvPlayer.cpp:45805–45814`). `CvWonderProductionAI::Init` initializes the base recipient vector and resets weights before read (`CvWonderProductionAI.cpp:34–45`), after which the serialized weights restore the prior accumulated cache; there is no propagated latest-vector restore. The manager's own personality/active vectors are serialized, but this load registration deliberately does not copy them into wonder recipient latest.

Therefore a restored wonder cache retains its prior accumulated weights but does not retain the recipient vector/update history that produced them. Until a future `SetFlavors` or delta callback, the weights are usable but their source history is unavailable. A post-load delta callback starts from the recipient latest vector initialized at `Init` (normally zero) and appends the clamped post-delta vector to the restored weights; negative deltas cannot reverse old weight. This cannot be reconstructed from the sparse player strategy state table as if it were a fresh cache rebuild.

## City cache lifecycle and cache age

- The three city caches reset at every actual `CvCityStrategyAI::FlavorUpdate`, then accumulate the full effective vector. Their latest signed city vector and all three cached vectors serialize together under `CvCityStrategyAI::Serialize` (`CvCityStrategyAI.cpp:317–332`), but no generation/source metadata is serialized by these cache classes (`*ProductionAI.cpp` `Serialize` visits only the weight vector).
- Assignment and update are not identical: `SetSpecialization` mutates latest by subtracting/adding specialization rows and marks production dirty without calling `FlavorUpdate` (`CvCityStrategyAI.cpp:431–491`); `UpdateFlavorsForNewCity` directly replays active player city-strategy rows but does not itself rebuild. Therefore latest and cache can differ until a later callback.
- On load, the native city latest vector and cached weights return independently as serialized values. An actual later `FlavorUpdate` establishes a new rebuild. Before that, the weight is a restored cache, not provable from latest-at-observation alone.

## What current Task 2U sparse telemetry can establish

Current Task 2U uses only `AIPlayerFlavorState` and `AICityFlavorState` for flavor state; it has no non-unit coefficient/product table or full signed flavor-vector snapshot (schema and current limitations: [production telemetry §13](../units/production.md#current-telemetry)). `AIPlayerFlavorState` logs sparse base/strategy/GS events; `AICityFlavorState` logs base-reset, city-strategy, specialization, and new-city player-strategy-replay markers. Both store StateID, but no per-flavor current value for city latest (`AIUnitDecisionTrace.cpp:158–226` in Task 2U tree).

At an actual city rebuild, Task 2U freezes `FlavorStateID = max(latest relevant player event, latest city event)` after the caches have rebuilt. The per-city unit AI retains that marker; current production hooks consume it when building/project/process weights are read (`CvCityStrategyAI.cpp:349–376, 857–904` in Task 2U tree). It excludes direct grand-strategy events by design. The native marker is not serialized: Task 2U resets observations after load and unit-cache `Read` initializes its marker to `-1` (`AIUnitDecisionTrace.cpp:204–226`, `CvGame.cpp:4805–4809`, `CvUnitProductionAI.cpp:53–65`).

**Conditional reconstruction contract for building/project/process:** if the recorder observed a valid starting baseline, all relevant player/city transitions and order, the exact matching effective database coefficient rows are available, and a true post-observation `FlavorUpdate` assigned a nonnegative `FlavorStateID`, a replayer can derive the shared `F_city[f]` and then each of the three sums above. `AIProductionCandidate.InitialWeight` is a direct seed/checksum for retained candidates, joined by `DecisionID` to the decision's `FlavorStateID`; it is not guaranteed for every evaluated/zero/negative candidate. The current schema does not report individual non-unit products or mark a replay COMPLETE/UNAVAILABLE. Process candidates whose defense-value seed is replaced by 100 need that override identified separately if the goal is the underlying cache value.

It is **not** exact replay when observation starts late, the first snapshot is only current strategy status rather than the vector's origin, reset/broadcast order is ambiguous, the cache is restored and consumed before a traced rebuild (`FlavorStateID=-1`), or the required effective DB snapshot is missing. In particular, `FlavorStateID` is a sparse-event cutoff, not a vector dump or hash. These limits match the established unit-cache contract; reuse it rather than inventing different city semantics.

**Wonder cache is unsupported by the current replay contract.** `AIPlayerFlavorState` does not log wonder-cache resets, `FlavorUpdate` callbacks, consumed wonder-cache generation, or actual wonder `GetWeight` values. Even complete player base/strategy rows do not identify the accumulated `Σ current-vector` history, the initial observation point, or a restored cached weight. A future exact telemetry contract needs a player-level wonder cache identity and either direct consumed cache weights/contribution rows plus an explicit history-complete status, or a direct player wonder-cache snapshot at its scoring use. It must identify restored-cache-before-observation as unavailable; current city `FlavorStateID` cannot stand in for it. No behavior fix is proposed here.

## Implementation-ready state contract

1. Reuse per-city `FlavorStateID` for the four caches built by one `CvCityStrategyAI::FlavorUpdate`; record/derive city effective flavor once per `(player,city,state,flavor)` as the final `max(0,signed latest)` value. Keep the signed stored value distinct from the clamped multiplier.
2. For building, project and process reconstruction, join the exact effective coefficient row by `(object type, FlavorType)` and preserve signed product and signed sum. Missing object rows mean zero only after verifying the correct loaded DB profile. Capture an explicit cache-read seed when a decision needs coverage beyond retained candidates; tag process defense-value override separately from its native flavor-cache read.
3. Give the player-level wonder cache a separate player cache-state axis. Record Reset/rebuild/update sequence and player-recipient effective values as consumed, or capture actual per-wonder cached weights at use. Do not derive wonder weights from `AIPlayerFlavorState` alone or attach city state IDs.
4. After save/load, keep restored-cache provenance unavailable until a native rebuild/history is observed. City cache weights may be directly reported as restored values; wonder weights are restored while the recipient latest vector/history is not serialized. Do not backfill either history from later state or label an unverified checksum COMPLETE.

## Task3B bounded getter-timing resolution

The cache builders return immediately when iWeight==0; for each nonzero callback input they already read GetFlavorValue once per reached object. A nonzero/known presence-bit capture at that exact native read avoids all coefficient getter calls at later consumption. The minimum metadata is global static `(kind, object, flavor)` relevance, separate from O(flavors) city/player input vectors, with no coefficient values/products, SQL, or serialized state. Sparse emitted input terms are nonzero actual callback/cumulative inputs whose represented-object coefficient is known nonzero; never-observed masks for zero multipliers are not evidence of coefficient zero. Source anchors: BuildingProductionAI.cpp:85–103; ProjectProductionAI.cpp:72–91; ProcessProductionAI.cpp:77–96; getters BuildingClasses.cpp:4469–4474, ProjectClasses.cpp:257–268, Infos.cpp:8513–8518. The unit cache/read/scorer is not modified.

Task3B implementation conservatively clears relevance bits and input history on load/database identity reset and reports UNAVAILABLE until a real complete native rebuild (city), or observed-from-reset accumulation (wonder). This conservative policy supersedes a follow-up suggestion to retain immutable bits across same-DB load; it makes no claim that restored cached weights can be reconstructed from latest flavors. Source/static only, no new runtime evidence.
