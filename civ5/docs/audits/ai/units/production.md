# AI unit production: readable algorithm specification

- **Target:** VP **5.4.8**, `7307aefdf985a4f401a7996a896283557b896e2b`, read-only baseline at `~/civ5/baseline/vox-populi/5.4.8/`.
- **Status:** SOURCE_AUDITED=YES for this bounded algorithm; RUNTIME_OBSERVED=NO new evidence; INSTRUMENTED=PARTIAL; open questions in §16.
- **Evidence:** `VERIFIED_IN_SOURCE` for the formulas and control flow below. Existing Task 1U/1U-B and canonical city/flavor audits were reused; source inspection filled exact arithmetic, predicate, numeric and telemetry gaps. No VP/game source changed; no game run or DLL compilation was performed.
- **Current telemetry:** separately inspected Task2U `f816cee1961bc440d855ec188abad5650c183ba3`, `~/civ5/scratch/task-2u-vp548/`. This is a diagnostic implementation, not the baseline commit or proof of the running DLL. Its **seven-table sparse-state schema supersedes the older six-table telemetry descriptions** retained in the historical appendix and related audits.
- **DB evidence:** read-only `~/.codex/vp_references/Civ5DebugDatabase.db`, SHA-256 `429d65ededbdfac295a67b95a97c255e2d5a5c43177c1d476fad816aeaf8cca4`, 6,770,688 bytes. `VERIFIED_IN_DB` here means this snapshot only; its generating build/mod set is not certified as VP 5.4.8 or the loaded game.
- **Owners:** this is the canonical unit-scoring owner. [City production](../city-production.md) owns shared lifecycle/non-unit competition, [flavors](../../architecture/flavors.md) owns signal routing, [operation demand](operation-demand.md) owns requests/commitment, and [manager producer contracts](../strategies/managers.md#task-1u-b-producer-contracts-on-548) own the bounded immediate runtime inputs. The inherited audit records follow section 16 to preserve historical scope and stable anchors.

## 1. Executive algorithm overview

A city does not choose a unit in isolation. It builds a common list containing units, buildings, projects and processes. Ordinary units first need native permission to train and a **positive cached flavor affinity**. Separate operation and army requests can inject the same unit under different candidate kinds, with different composite seeds.

The ordinary affinity is the sum of **effective city flavor × unit flavor coefficient**, cached at the last actual flavor rebuild. Unit sanity compresses its input with `sqrti(10 × seed)`, checks hard exclusions, and accumulates a separate situational bonus. That bonus contains force deficits, role demand, local danger, resources, traits and other effects. A negative accumulated bonus rejects the candidate; otherwise it is added to the compressed seed, occupation can divide by five, and the result is floored at one.

Positive sanity results enter shared competition. Their scores are divided by a turn-dependent power and truncated to integers. If nobody survives sanity, the city restores the raw list, bypassing sanity and duration. A ranked scan can continue existing production or choose a victory project; a top defense process can also win directly. Otherwise candidates meeting the difficulty cutoff compete in a draw proportional to weight. **The highest score, cutoff-eligible pool and actual winner are different facts.** The winner is subsequently submitted to `pushOrder`, which can reject it after clearing the queue. Selection does not prove queue acceptance, completion or army assignment.

## 2. End-to-end flowcharts

```mermaid
flowchart TD
  A[AI_chooseProduction wrapper] --> B{Protected production or direct controller?}
  B -->|yes| C[Keep current or assign directly; outside shared contest]
  B -->|no| D[ChooseProduction guards and reset lists]
  F[Actual FlavorUpdate: signed city state to cached unit affinity] -.cache read.-> G
  subgraph Generation[Generate raw PRE candidates]
    D --> O[Operation request: role recommendation and composite seed]
    O --> R[Army request: role recommendation and composite seed]
    R --> G[Enumerate ordinary units: canTrain, automation, seed greater than zero]
    G --> N[Add legal positive buildings/projects/processes]
  end
  N --> S[Stable sort raw PRE list by descending seed]
  subgraph Sanity[Evaluate candidates in PRE order]
    S --> K{Candidate kind}
    K -->|ordinary unit| U[Unit sanity: operation false]
    K -->|operation or army unit| M{Valid next operation slot and same muster city?}
    M -->|yes| V[Unit sanity: operation true; positive result times 3 in early expansion]
    M -->|no| X[Exclude from normal POST]
    K -->|other kind| Q[Other category sanity; output only relevant here]
    U --> T{Result greater than zero?}
    V --> T
    Q --> T
    T -->|no| X
    T -->|yes| P[Append to common POST list]
  end
  P --> E[Duration reweight each POST score; stable sort]
  X --> E
  E --> H{POST empty?}
  H -->|yes| I[Restore raw sorted PRE; no duration discount]
  H -->|no| J[Use POST including any duration-zero entries]
  I --> L{Final list empty?}
  J --> L
  L -->|yes| Z[No choice]
  L -->|no| W[Ranked scan while weight at least best integer-divided by 2]
  W --> Y{Current item or victory project wins scan?}
  Y -->|yes| WIN[Deterministic winner]
  Y -->|no| DEF{Top item is VP defense process?}
  DEF -->|yes| WIN
  DEF -->|no| CUT[Clamp cutoff percent; admit qualifying source indices]
  CUT --> DRAW{Highest weight zero?}
  DRAW -->|yes| UNI[Uniform random over final list]
  DRAW -->|no| WEIGHT[Weighted random over eligible weights]
  UNI --> WIN
  WEIGHT --> WIN
  WIN --> APPLY[pushOrder: clear queue, recheck legality, accept or reject]
```

The diagram's merging exclusion edge means “finish evaluating all candidates,” not “duration-transform a rejected candidate.” Threshold zero uses the separate no-cutoff weighted helper; its all-zero case is also uniform. Recommendations are deterministic best-of-role choices before this shared contest.

```mermaid
flowchart TD
  A[Input seed, operation/purchase/free context] --> B{Seed positive and valid unit?}
  B -->|no| R[EARLY REJECT]
  B -->|yes| C[Compress seed; bonus starts at zero]
  C --> D[Purchase/puppet/siege/maturity/upgrade/finance/placement gates]
  D --> E[Count explorers, land, sea; remove current production as coded]
  E --> F[Recommended-force caps; minor force rules; tiny landmass gate]
  F --> G{Nonminor?}
  G -->|yes| H[Resource, special/support/suicide, purchase surplus, explorer/carrier, domain, religion/trade/trait rules]
  G -->|no| I[Settler branch if default role is SETTLE]
  H --> I
  I --> J[Archaeologist for nonminor; workboat/worker branches]
  J --> K[Nonminor war, best-city, promotion, unique, operation/composition bonuses]
  K --> L[Tiny army/navy, siege, barbarian and current-unit modifiers]
  L --> M[Completion yields; free bonus floor; besieged purchase bonus]
  M --> N[Optional AI_UNIT_PRODUCTION role NEED/ENOUGH rules]
  N --> O{Accumulated bonus negative?}
  O -->|yes| R
  O -->|no| P[Add bonus to compressed seed; occupation integer-divides by 5]
  P --> Q[CLAMP result to at least 1; return]
  D -.any failed gate.-> R
  F -.any failed gate.-> R
  H -.any failed gate.-> R
  I -.any failed gate.-> R
  J -.any failed gate.-> R
  N -.ENOUGH branch.-> R
```

## 3. Exact readable pseudocode

### Conventions and numeric rules

`DIV` and `/` between integers mean **INTEGER DIVISION truncated toward zero**, including negative values; Python `//` differs for negatives. Arithmetic follows native expression order. `CLAMP(x,a,b)` includes both endpoints. All unmarked scorer arithmetic is signed native `int`; no overflow guards are introduced by this specification. Out-of-range signed overflow, `abs(INT_MIN)`, non-finite floating-to-int conversion and library boundary behavior are not assigned invented Python semantics.

`F` = native `iFlavorWeight` after compression; `B` = native `iBonus`. `EARLY REJECT SR_*` immediately returns that code. `CONTINUE` skips the indicated loop item. Role names abbreviate native `UNITAI_*`; strategy names carry the native prefix indicated by their owner. Default role tests differ from explicit `hasRole`, which tests membership in `Unit_AITypes`. Native input helpers remain interfaces to identified runtime/cached state, not fixed constants.

### Shared city path and recommendation

```text
choose_city_production(ignoreBuilding, ignoreUnit, interruptBuildings, interruptWonders):
    # Wrapper AI_chooseProduction first protects current space/Protocol production,
    # protected buildings/wonders, or directly assigns its desired-wonder/Engineer case.
    if interruptBuildings and current unit has (Combat>0 or RangedCombat>0):
        RETURN without choosing                    # guard is inside ChooseProduction
    if not interruptWonders and city.IsBuildingWorldWonder(): RETURN
    PRE = []; POST = []

    requested = city.GetUnitForOperation()           # primary role, then secondary only if NO_UNIT
    if requested != NO_UNIT:
        W = OP_BASE + (GS_OFFENSE + skippedOps) * OP_FLAVOR_MULTIPLIER
        W += GetWeight(requested)
        if W>0:
            PRE.append(OPERATION, requested, W, native_turns(requested,0))
            skippedOps += 1                         # later sanity reads the incremented counter

    requested = military.GetUnitTypeForArmy(city)
    if requested != NO_UNIT:
        W = ARMY_BASE + GS_OFFENSE * OP_FLAVOR_MULTIPLIER
        if W>0: PRE.append(ARMY, requested, W, native_turns(requested,0))

    for unit in native unit-ID order:
        continuing = city.isProductionUnit() and unit==city.getProductionUnit()
        if unit==ignoreUnit or not city.canTrain(unit,continuing): CONTINUE
        if city.isHumanAutomated():
            if not MOD_BALANCE_VP or unit.WorkRate==0 or unit.Combat>0 or unit.RangedCombat>0:
                CONTINUE
        W = GetWeight(unit)
        if W>0: PRE.append(UNIT,unit,W,native_turns(unit,0))

    append other categories using their own native admission and positive raw seeds
    # Process enumeration: raw production >=500 hundredths OR PRE empty;
    # legal defense processes use seed 100 and process duration is literal 1.
    stable_sort_descending(PRE)                       # seed order controls sanity traversal
    for candidate in PRE order:
        if kind is OPERATION or ARMY:
            sameMuster = false                      # native out bool bCitySameAsMuster
            slot = player.PeekAtNextUnitToBuildForOperationSlot(city,OUT sameMuster)
            if not slot.IsValid() or not sameMuster: CONTINUE
            S = unit_sanity(unit, operation=true, input=candidate.weight, purchase=false, free=false)
            if S>0 and player.IsEarlyExpansionPhase(): S *= 3
        else if kind is UNIT:
            S = unit_sanity(unit, operation=false, input=candidate.weight, purchase=false, free=false)
        else: S = that category's sanity output
        if S>0: POST.append(candidate with weight=S)   # otherwise excluded; includes rejection code 0

    for candidate in POST: weight = duration(weight, candidate.turns)
    stable_sort_descending(POST)                      # keep zero duration results too
    FINAL = POST if POST is not empty else PRE        # raw fallback AFTER duration
    if FINAL empty:
        reset skippedSettlers                      # native tail sees no founder in FINAL
        RETURN NO_CHOICE
    best = FINAL[0].weight
    winner = NONE
    for candidate in FINAL order:
        if candidate.weight < best DIV 2: BREAK
        # One ordered scan, not a search for each kind in separate passes:
        if candidate is any of UNIT/OPERATION/ARMY and unit==currentProductionUnit:
            winner=candidate; BREAK
        if candidate is BUILDING and not interruptBuildings and building==currentProductionBuilding:
            winner=candidate; BREAK                  # normally wrapper already protected it
        if candidate is PROJECT:
            if project==currentProductionProject or (project.GetVictoryPrereq()!=NO_VICTORY and game.isVictoryValid(project.GetVictoryPrereq())):
                winner=candidate; BREAK
    if winner is NONE:
        if MOD_BALANCE_VP and FINAL[0] is PROCESS and process.DefenseValue>0:
            winner = FINAL[0]
        else:
            winner = cutoff_weighted_draw(FINAL, handicap.CityProductionChoiceCutoffThreshold,
                                           CvSeeder.fromRaw(0x0e36d18b).mix(city.GetID()))
    # Application is later than choice; special-kind selection also updates demand counters.
    founderSubmitted = false
    push winner using bSave=false, bPop=true, bAppend=false
    # bPop clears queue; native legality recheck can reject insertion.
    if winner is any unit kind with valid entry:
        founderSubmitted = winner.unit.IsFound()     # regardless of insertion success
    if winner.kind==OPERATION: reset skippedOps
    if founderSubmitted or FINAL contains no IsFound() unit of any tag:
        reset skippedSettlers
    else: skippedSettlers += 1

recommend_unit(requestedRole, allowResource=true):      # native RecommendUnit
    if requestedRole <= NO_UNITAI: RETURN NO_UNIT
    choices=[]
    for unit in native unit-ID order:
        if no unit entry or not unit.GetUnitAIType(requestedRole): CONTINUE
        if not allowResource and unit.GetResourceType()!=NO_RESOURCE: CONTINUE
        if not city.canTrain(unit,unit==currentProductionUnit): CONTINUE
        W = m_UnitAIWeights.GetWeight(unit)         # direct cache; no barbarian GetWeight override
        if W==0: W = sum(unit.GetFlavorValue(f) for f in native flavor-ID order)
        turns = city.getProductionTurnsLeft(unit,0)
        W = duration(W,turns)
        if W>0: choices.append(unit,W)
    stable_sort_descending(choices)
    RETURN first unit, or NO_UNIT if empty             # deterministic; no sanity or RNG here
```

The compound combat guard above is scoped as `interruptBuildings AND (Combat>0 OR RangedCombat>0)`. Operation and army recommendation details, including request validity, are in section 7. Exact duration and draw pseudocode are in sections 9–10.

### Ordered unit sanity path



`unit`, `city`, `player`, `military`, `economic`, `traits`, `religion`, `diplomacy`, `treasury`, `map` denote the corresponding native objects; names after a dot identify native getters unless an alias is defined below. `role` is the **default** unit AI role except explicit `unit.hasRole(...)`, which calls `GetUnitAIType`. `+B x` means `B ← B + x`; `reject X` means **EARLY REJECT**, immediately return `SR_X`. Every conditional below is evaluated in order, with indentation denoting its guard. Getter arguments are significant; `true` and `false` are preserved. Conditions on strategy names refer to the exact `MILITARYAISTRATEGY_`, `ECONOMICAISTRATEGY_`, or `AICITYSTRATEGY_` names from context. No placeholder stands for an unenumerated scorer mutation.

```text
[t005] B ← 0
if inputWeight < 1: reject IMPOSSIBLE
F ← int(sqrt(float(abs(10 * inputWeight))))
unit ← GC.getUnitInfo(unitType); if null: reject IMPOSSIBLE
domain ← unit.GetDomainType(); role ← unit.GetDefaultUnitAIType()
combat ← unit.GetCombat()>0 OR unit.GetRangedCombat()>0
needsSupply ← combat AND NOT unit.IsNoSupply()
player ← GET_PLAYER(city.owner)
[t006] if NOT free AND purchase AND NOT city.IsCanPurchase(true,true,unitType,NO_BUILDING,NO_PROJECT,YIELD_GOLD): reject IMPOSSIBLE
if NOT free AND NOT purchase AND city.IsPuppet(): reject IMPOSSIBLE
siege ← city.isUnderSiege()
if NOT free AND siege AND NOT combat: reject STRATEGY
[t007] if city.GetNumBuildings()<2 AND NOT siege AND NOT purchase: reject STRATEGY
for each class in player.GetUnitClassTrainingAllowedAnywhere():
  if unit.GetUpgradeUnitClass(class): reject STRATEGY
[t008] if NOT siege AND NOT free AND combat AND NOT unit.IsNoMaintenance() AND NOT unit.IsTrade():
  average ← treasury.GetExpensePerTurnUnitMaintenance() / max(1, player.getNumUnits())
  turns ← player.getTurnsToBankruptcy(average)
  if turns<9: reject MAINTENANCE
  else if turns<17: B ← B - average*25
[t009] if combat AND city.HasGarrison() AND domain != AIR:
  found ← false
  for i from RING0_PLOTS=1 inclusive to RING3_PLOTS=37 exclusive, stopping if found:
    plot ← iterateRingPlots(city.plot(), i)
    if plot exists AND plot.isValidMovePlot(city.owner) AND plot.GetNumCombatUnits()==0:
      if (plot.isWater() AND domain==SEA) OR (NOT plot.isWater() AND domain==LAND): found ← true
  if NOT found: reject IMPOSSIBLE
[t010] explorers ← player.GetNumUnitsWithUnitAI(EXPLORE,true,true)
land ← player.getNumMilitaryLandUnits()+player.GetNumUnitsInProduction(LAND,true)
sea ← player.getNumMilitarySeaUnits()+player.GetNumUnitsInProduction(SEA,true)
current ← city.getProductionUnit()
if current != NO_UNIT AND NOT purchase AND GC.getUnitInfo(current) exists:
  c ← GC.getUnitInfo(current)
  if c.domain==LAND AND c.defaultRole==EXPLORE: explorers ← explorers-1
  else if c.domain==LAND AND (c.combat>0 OR c.ranged>0): land ← land-1
  else if c.domain==SEA AND (c.combat>0 OR c.ranged>0): sea ← sea-1
total ← land+sea; land ← land-explorers
[t011] if needsSupply:
  if domain==LAND AND role!=EXPLORE AND land>=military.GetRecommendLandArmySize(): reject UNITSUPPLY
  else if domain==SEA AND sea>=military.GetRecommendNavySize(): reject UNITSUPPLY
  else if role==EXPLORE AND explorers>=military.GetRecommendedExplorers(): reject UNITSUPPLY
atWar ← military.GetNumberCivsAtWarWith(false)>0
[t012] if NOT free AND player.isMinorCiv() AND needsSupply:
  if total>max(4,(player.GetCurrentEra()+3)*max(1,player.getNumCities())): reject UNITSUPPLY
  if domain==SEA:
    if sea<=2: +B max(0,300-sea*100)
    limit ← military.GetRecommendNavySize()
    if sea<limit:
      +B (limit-sea)*100
      if player.GetMinorCivAI().IsRecentlyBulliedByAnyMajor(): +B 100
    else: reject UNITSUPPLY
  else if domain==LAND:
    if land<=2: +B max(0,800-land*100)
    limit ← military.GetRecommendLandArmySize()
    if land<limit:
      +B (limit-land)*150
      if player.GetMinorCivAI().IsRecentlyBulliedByAnyMajor(): +B 250
    else: reject UNITSUPPLY
[t013] if NOT free AND combat:
  mass ← map.getLandmassById(city.plot().getLandmass())
  if mass exists AND mass.getNumTiles()<=3 AND domain==LAND AND city.HasGarrison() AND NOT operation:
    if city.GetGarrisonedUnit().getDomainType()==LAND: reject USELESS

if NOT player.isMinorCiv():
  [t014] resource ← unit.GetResourceType()
  if resource != NO_RESOURCE:
    available ← player.getNumResourceAvailable(resource,false)
    if available>0: +B 5*available
    else: reject IMPOSSIBLE
  if unit.GetSpaceshipProject()==NO_PROJECT:
    if diplomacy.IsGoingForSpaceshipVictory() OR diplomacy.IsCloseToSpaceshipVictory():
      aluminum ← lookup RESOURCE_ALUMINUM with hide-assert=true
      if unit.GetResourceQuantityRequirement(aluminum)>0 AND
         player.getNumResourceAvailable(aluminum,false)<=player.GetNumAluminumStillNeededForSpaceship()+player.GetNumAluminumStillNeededForCoreCities(): reject STRATEGY
    [t015] if resource != NO_RESOURCE:
      +B max(40,(player.getNumResourceAvailable(resource,false)-unit.GetResourceQuantityRequirement(resource))*40)
  if city.IsUnitInvestment(unit.GetUnitClassType()): +B 500
  [t016] if role==CITY_SPECIAL:
    count ← player.GetNumUnitsWithUnitAI(CITY_SPECIAL,true)
    if current != NO_UNIT AND NOT purchase AND GC.getUnitInfo(current) exists AND current.defaultRole==CITY_SPECIAL: count ← count-1
    armies ← land/6
    if count<armies:
      +B 2000*max(3-count,1)
      if operation: +B 10000
  [t017] if NOT free AND unit.IsCityAttackSupport() AND NOT operation:
    existing ← player.GetNumUnitsWithUnitAI(role,false)
    bombard ← player.GetNumUnitsWithUnitAI(CITY_BOMBARD,true)
    if bombard<existing: reject USELESS
    else: +B 10*(5-existing)
  [t018] if unit.IsSuicide():
    if unit.GetNukeDamageLevel()>0: +B 100
    else if unit.GetRangedCombat()>0 AND player.getNumNukeUnits()>0: B ← B-50
    else: +B 25
  [t019] if unit.GetPolicyType()!=NO_POLICY OR unit.CanMoveAfterPurchase():
    if combat AND atWar: divisor ← 10; cap ← 250
    else if combat: divisor ← 25; cap ← 200
    else: divisor ← 50; cap ← 150
    surplus ← (treasury.GetGold()-city.GetPurchaseCost(unitType))/divisor
    if surplus>0: +B min(cap,surplus)
  [t020] if role==CARRIER_SEA:
    if player.isMinorCiv(): reject USELESS  # unreachable within outer nonminor guard
    if NOT operation AND NOT MilitaryAIHelpers.IsTestStrategy_NeedAirCarriers(player): reject BALANCE
  if domain==LAND AND role==EXPLORE:
    exploreBonus ← military.GetRecommendedExplorers()-explorers
    if exploreBonus>0: +B exploreBonus*500
  [t021–t022] if domain==SEA AND combat AND NOT city.IsConnectedToOcean(): reject USELESS
  if combat AND domain in {SEA,LAND}:
    if SEA: value ← military.GetRecommendNavySize()-sea; gift ← 75; matchWar ← SEA; warExtra ← 10
    else: value ← military.GetRecommendLandArmySize()-land; gift ← 150; matchWar ← LAND; warExtra ← 15
    if value>0 AND traits.GetMinorInfluencePerGiftedUnit()>0: +B gift
    value ← value*max(1,int(player.GetCurrentEra()))
    if value>0 AND NOT player.isBarbarian():
      if domain==SEA:
        if MilitaryAIHelpers.IsTestStrategy_NeedNavalUnitsCritical(player): value ← value*5
        else if MilitaryAIHelpers.IsTestStrategy_NeedNavalUnits(player): value ← value*2
      wars ← player.GetPlayersAtWarWith(); unfriendly ← player.GetUnfriendlyMajors(); warValue ← 0
      for each opponent in wars:
        if opponent.isMinorCiv(): continue
        if military.GetWarType(opponent)==matchWar:
          if opponent in unfriendly: warValue ← warValue+4
          else: warValue ← warValue+2
        else: warValue ← warValue+1
      warValue ← warValue/max(1,size(wars))  # divisor includes skipped minors
      if military.GetWarType()==matchWar: warValue ← warValue+warExtra
      if domain==LAND AND (role==DEFENSE OR role==ATTACK OR (NOT MOD_AI_UNIT_PRODUCTION AND role==COUNTER)):
        for each local unit on city.plot():
          if local.isFound() AND local.getArmyID()==-1: warValue ← warValue+2
          else if local.isFound() AND local.getArmyID()!=-1: warValue ← warValue+1
      if warValue>0: value ← value*warValue
    +B value*30
  [t023] if domain==AIR:
    bombers ← player.GetNumUnitsWithUnitAI(ATTACK_AIR,true)
    fighters ← player.GetNumUnitsWithUnitAI(DEFENSE_AIR,true)
    empty ← city.GetMaxAirUnits()-city.plot().countNumAirUnits(player.team,true)
    if role==ATTACK_AIR:
      if bombers*2>fighters*3: reject BALANCE
      +B 2000+empty*100
    else if role==DEFENSE_AIR:
      if fighters*2>bombers*3: reject BALANCE
      +B 2000+empty*100
    else: +B 1000
  [t024] if (domain==LAND AND unit.GetAirInterceptRange()>0) OR unit.GetBaseLandAirDefense()>20:
    need ← 0; aa ← military.GetNumAAUnits()
    ours ← player.GetNumUnitsWithUnitAI(ATTACK_AIR,false)+player.GetNumUnitsWithUnitAI(DEFENSE_AIR,false)
    for opponentID from 0 inclusive to MAX_MAJOR_CIVS exclusive:
      if opponentID!=player.ID AND diplomacy.IsPlayerValid(opponentID) AND
         (player.GetProximityToPlayer(opponentID)==PLAYER_PROXIMITY_NEIGHBORS OR team.isAtWar(opponent.team)):
        theirs ← opponent.GetNumUnitsWithUnitAI(DEFENSE_AIR,false)+opponent.GetNumUnitsWithUnitAI(ATTACK_AIR,false)
        if theirs==0: continue
        if aa<player.getNumCities(): need ← need+player.getNumCities()
        if theirs>=ours: need ← need+player.getNumCities()
    +B need*50
  [t025] if unit.GetCombat()>0 AND GS_CONQUEST strategy ID != NO_ECONOMICAISTRATEGY AND economic.IsUsingStrategy(GS_CONQUEST): +B 50
  modifier ← player.GetUnitClassProductionModifier(unit.class)
  if modifier>0: +B modifier/5
  [t026] if MOD_BALANCE_VP AND role==MESSENGER:
    if NOT player.HasMetValidMinorCiv(): reject USELESS
    if city.plot().getNumUnitsOfAIType(MESSENGER,city.owner)>0: reject USELESS
    if player.GetNumUnitsWithUnitAI(MESSENGER,true)>3: reject USELESS
    influence ← 0
    for each promotion index:
      if unit.GetFreePromotions(index): influence ← influence+promotion.GetDiploMissionInfluence()
      if player.GetFreePromotionCount(index) != 0: influence ← influence+promotion.GetDiploMissionInfluence()
    for each promotion in city.getFreePromotions(): influence ← influence+promotion.GetDiploMissionInfluence()
    if economic.IsUsingStrategy(NEED_DIPLOMATS): influence ← influence*2
    else if economic.IsUsingStrategy(NEED_DIPLOMATS_CRITICAL): influence ← influence*3
    else: reject USELESS
    paper ← lookup RESOURCE_PAPER with hide-assert=true
    if MOD_BALANCE_VP AND paper!=NO_RESOURCE AND player.getResourceFromCSAlliances(paper)>0: influence ← influence*2
    +B influence
  [t027] if unit.GetSpaceshipProject()!=NO_PROJECT:
    if NOT player.isHuman(ISHUMAN_AI_CITY_PRODUCTION) AND NOT player.isMinorCiv(): reject STRATEGY
    if GS_SPACESHIP ID != NO_ECONOMICAISTRATEGY AND economic.IsUsingStrategy(GS_SPACESHIP): +B 10000
    else: +B 1000
    if diplomacy.IsCloseToSpaceshipVictory(): +B 10000
    else: +B 2500
    if city.getSpaceProductionModifier()>0: +B city.getSpaceProductionModifier()*100
    if B<=0: B ← 1
  [t028] if unit.GetCombat()>0:
    religiousBonus ← 0; religionID ← player.GetReligions().GetStateReligion()
    if religionID != NO_RELIGION:
      religion ← game.GetGameReligions().GetReligion(religionID,city.owner)
      if religion exists:
        attackRoles ← {ATTACK,RANGED,SKIRMISHER,FAST_ATTACK,CITY_BOMBARD}
        defenseRoles ← {DEFENSE,COUNTER}
        for each beliefID in religion.m_Beliefs.GetBeliefList():
          belief ← game.GetGameBeliefs().GetEntry(beliefID)
          if belief exists AND religion.m_Beliefs.HasBelief(beliefID) AND religion.m_Beliefs.IsBeliefValid(beliefID,religionID,city.owner):
            if belief.GetFaithFromKills()>0 AND unit.hasRole(any of {ATTACK,FAST_ATTACK}): religiousBonus ← religiousBonus+belief.GetFaithFromKills()/5
            if belief.GetCombatModifierEnemyCities()>0 AND unit.hasRole(any attackRoles): religiousBonus ← religiousBonus+belief.GetCombatModifierEnemyCities()
            if belief.GetCombatModifierFriendlyCities()>0 AND unit.hasRole(any defenseRoles): religiousBonus ← religiousBonus+belief.GetCombatModifierFriendlyCities()
            ownOther ← belief.GetCombatBonusVersusOtherReligionOwnLands(); own ← belief.GetCombatBonusOwnLands()
            if (ownOther>0 OR own>0) AND unit.hasRole(any defenseRoles): religiousBonus ← religiousBonus+(ownOther+own)*2/3
            theirOther ← belief.GetCombatBonusVersusOtherReligionTheirLands(); their ← belief.GetCombatBonusTheirLands()
            if (theirOther>0 OR their>0) AND unit.hasRole(any attackRoles): religiousBonus ← religiousBonus+(theirOther+their)*2/3
            for y from 0 to NUM_YIELD_TYPES exclusive:
              if belief.GetYieldFromKills(y)>0: religiousBonus ← religiousBonus+belief.GetYieldFromKills(y)/5
    +B religiousBonus
  [t029] if unit.IsTrade():
    if city.getPopulation()<=4: reject USELESS
    if domain==LAND: +B city.GetTradePriorityLand()*10
    else: +B city.GetTradePrioritySea()*10
    if atWar: B ← B-100
    if traits.IsDiplomat(): +B 750
    else: +B 700
  [t030] independently for each pair below, if unit condition holds: +B 100; if paired trait condition also holds: +B 100
    unit.GetGoldenAgeTurns()!=0                 → traits.IsTourism() OR traits.IsExpansionist()
    unit.GetBaseBeakersTurnsToCount()!=0       → traits.IsNerd()
    unit.IsCultureBoost()!=0                  → traits.IsTourism()
    role==MESSENGER                           → traits.IsDiplomat()
    unit.GetBaseGold()!=0                      → traits.IsDiplomat()
    unit.IsCanBuyCityState()!=0               → traits.IsDiplomat()
    unit.GetBaseHurry()!=0                     → traits.IsSmaller() OR traits.IsWarmonger()
    role==GENERAL                             → traits.IsExpansionist() OR traits.IsWarmonger()
    role==ADMIRAL                             → traits.IsDiplomat() OR traits.IsWarmonger()
    unit.IsGreatWorkUnit()                    → traits.IsTourism()
# End nonminor guard. Settler logic applies to minors too.
[t031] if role==SETTLE:
  if city.getFoodTurnsLeft()<=1: reject STRATEGY
  if economic.IsUsingStrategy(ENOUGH_EXPANSION): reject STRATEGY
  if city.strategy.IsUsingCityStrategy(ENOUGH_SETTLERS): reject BALANCE
  if city.plot().getNumUnitsOfAIType(SETTLE,city.owner)>0: reject USELESS
  expansion ← player.GetGrandStrategyAI().GetPersonalityAndGrandStrategy(FLAVOR_EXPANSION)
  quality ← player.GetSettlePlotQualityMeasure(player.GetBestSettlePlot(NULL))
  if quality>0: expansion ← expansion+quality
  if player.IsEarlyExpansionPhase(): expansion ← expansion+100
  if city.strategy.IsUsingCityStrategy(NEW_CONTINENT_FEEDER): expansion ← expansion+50
  if traits.IsExpansionWLTKD(): expansion ← expansion+10
  if player.IsEmpireUnhappy(): expansion ← expansion-10
  if city.isCapital() AND player.getNumCities()>2:
    expansion ← expansion-25
    expansion ← expansion+player.getCapitalSettlerProductionModifier()
  if expansion<=0: reject STRATEGY
  expansion ← expansion+military.GetNumberOfTimesSettlerBuildSkippedOver()*10
  +B expansion*23
[t032] if NOT player.isMinorCiv() AND role==ARCHAEOLOGIST:
  if NOT economic.IsUsingStrategy(NEED_ARCHAEOLOGISTS): reject BALANCE
  if player.GetNumUnitsWithUnitAI(ARCHAEOLOGIST,true)<=0: +B 5000
  if diplomacy.IsGoingForCultureVictory(): +B 5000
  if player.GetArchaeologicalDigTourism()>0: +B 2500
  for y from 0 to NUM_YIELD_TYPES exclusive:
    if y>YIELD_CULTURE_LOCAL AND NOT MOD_BALANCE_CORE_JFD: break
    if traits.GetArtifactYieldChanges(y)>0: +B 500
[t033] if role==WORKER_SEA:
  zone ← tactical.GetTacticalAnalysisMap().GetZoneByCity(city,true)
  if zone exists AND zone.GetOverallDominanceFlag()!=TACTICAL_DOMINANCE_FRIENDLY: reject STRATEGY
  needed ← 0; closest ← MAX_INT
  reachable ← stepFinder.GetPlotsInReach(city.x,city.y, SPathFinderUserData(city.owner,PT_WORKER_SEA_UNIT_SAFE,12))
  for each entry in reachable:
    plot ← map.plotByIndexUnchecked(entry.iPlotIndex)
    for each local unit on plot:
      if local.AI_getUnitAIType()==WORKER_SEA: needed ← needed-1  # no ownership filter
    otherCity ← plot.getPlotCity()
    if otherCity exists AND (otherCity!=city OR purchase) AND otherCity.isProductionUnit():
      produced ← GC.getUnitInfo(otherCity.getProductionUnit())
      if produced exists AND produced.defaultRole==WORKER_SEA: needed ← needed-1
    if plot.getImprovementType()!=NO_IMPROVEMENT OR plot.getOwner()!=city.owner: continue
    ownerCity ← plot.getOwningCity()
    if ownerCity absent OR ownerCity.IsRazing(): continue
    resource ← plot.getResourceType(player.team)
    if resource==NO_RESOURCE OR NOT player.NeedWorkboatToImproveResource(resource): continue
    info ← GC.getResourceInfo(resource)
    if info exists AND info.getResourceUsage()==RESOURCEUSAGE_BONUS AND NOT ownerCity.IsWithinWorkRange(plot):
      ownerCity ← plot.getEffectiveOwningCity()
      if ownerCity absent OR NOT ownerCity.IsWithinWorkRange(plot): continue
    closest ← min(closest,entry.iPathLength); needed ← needed+1
  if needed<=0: reject USELESS
  if NOT purchase: +B 1000*needed*(city.getPopulation()+player.GetCurrentEra())
  else: +B (1000*needed)*(player.getCapitalCity().getPopulation()+player.GetCurrentEra())-closest
[t034] if role==WORKER:
  zone ← tactical.GetTacticalAnalysisMap().GetZoneByCity(city,false)
  if zone exists AND zone.GetOverallDominanceFlag()!=TACTICAL_DOMINANCE_FRIENDLY: reject STRATEGY
  if city.plot().getNumUnitsOfAIType(WORKER,city.owner)>0: reject USELESS
  builders ← player.GetNumUnitsWithUnitAI(WORKER,true)
  missing ← player.getCitiesNeedingTerrainImprovements()+1-builders
  if missing>2: scale ← 3; else: scale ← 1
  if ENOUGH_TILE_IMPROVERS ID!=NO_AICITYSTRATEGY AND city.strategy.IsUsingCityStrategy(ENOUGH_TILE_IMPROVERS): reject USELESS
  if WANT_TILE_IMPROVERS ID!=NO_AICITYSTRATEGY AND city.strategy.IsUsingCityStrategy(WANT_TILE_IMPROVERS): +B 200*missing*scale
  if NEED_TILE_IMPROVERS ID!=NO_AICITYSTRATEGY AND city.strategy.IsUsingCityStrategy(NEED_TILE_IMPROVERS): +B 500*missing*scale
if NOT player.isMinorCiv():
  [t035] if combat:
    enemies ← player.GetPlayersAtWarWith(); booster ← 0
    if military.GetWarType()==WARTYPE_LAND AND domain==LAND: booster ← booster+size(enemies)
    else if military.GetWarType()==WARTYPE_SEA AND domain==SEA: booster ← booster+size(enemies)
    +B booster*100
  if atWar:
    if combat: +B city.getThreatValue()
    else: B ← B-city.getThreatValue()
  if combat AND operation AND military.GetNumberOfTimesOpsBuildSkippedOver()>0: +B military.GetNumberOfTimesOpsBuildSkippedOver()*100
  [t036] if combat AND player.getNumCities()>1:
    if city==player.GetBestMilitaryCity(unit.GetUnitCombatType()): +B 25*player.getNumCities()
    if city==player.GetBestMilitaryCity(NO_UNITCOMBAT,domain): +B 25*player.getNumCities()
  [t037] promotionBonus ← 0
  if combat:
    for each promotion index in increasing order:
      promotion ← GC.getPromotionInfo(index)
      if promotion exists:
        if traits.HasFreePromotionUnitClass(index,unit.class): promotionBonus ← promotionBonus+100
        if traits.HasFreePromotionUnitCombat(index,unit.GetUnitCombatType()): promotionBonus ← promotionBonus+10
        if player.IsFreePromotion(index): promotionBonus ← promotionBonus+10
        if promotionBonus>=100: break
  if promotionBonus!=0: +B promotionBonus
  if player.getCivilizationInfo().isCivilizationUnitOverridden(unit.class): +B 100
  [t038] if combat:
    if operation: +B 500
    if unit.GetRangedCombat()>0: +B unit.GetRangedCombat()
    if player.IsUnderrepresentedUnitType(role): +B 200
    if domain==LAND:
      garrison ← city.GetGarrisonedUnit()
      if garrison absent OR garrison.getDomainType()!=LAND: +B 25
[t039] if land<=player.getNumCities()*2 AND domain==LAND:
  if combat: +B 300; else: B ← B-300
if sea<=player.GetNumEffectiveCoastalCities() AND domain==SEA:
  if combat: +B 300; else: B ← B-300
if siege:
  if combat: +B 500; else: B ← B-500
[t040] if combat:
  if military.IsUsingStrategy(ERADICATE_BARBARIANS): +B 250
  else if military.IsUsingStrategy(ERADICATE_BARBARIANS_CRITICAL): +B 500
if combat AND NOT purchase:
  current ← city.getProductionUnit()
  if current!=NO_UNIT:
    if unitType==current AND atWar: +B 100
    else if unitType==current AND NOT atWar: +B 50
    else if GC.getUnitInfo(current).GetCombat()>0 OR GC.getUnitInfo(current).GetRangedCombat()>0: B ← B-100
[t041] instant ← 0
for y from 0 to NUM_YIELD_TYPES exclusive:
  amount ← GC.getUnitInfo(unitType).GetYieldOnCompletion(y)
  if amount>0: instant ← instant+amount*1
+B instant
if free AND B<=F: B ← F
if purchase AND combat AND siege: +B 250
[t042] if combat AND MOD_AI_UNIT_PRODUCTION:
  # map default role to NEED and ENOUGH military strategy suffix, respectively:
  RANGED→ARCHER; CITY_BOMBARD→SIEGE; SKIRMISHER→SKIRMISHER; FAST_ATTACK→MOBILE;
  ATTACK_SEA→NAVAL_MELEE; ASSAULT_SEA→NAVAL_RANGED; SUBMARINE→SUBMARINE;
  ATTACK_AIR→BOMBER; DEFENSE_AIR→FIGHTER
  if role has a mapping:
    if military.IsUsingStrategy(NEED_<mapped suffix>): +B 100
    else if role!=ATTACK_SEA AND military.IsUsingStrategy(ENOUGH_<mapped suffix>): reject BALANCE
[t043] if B<0: reject UNKNOWN
F ← F+B
if city.IsOccupied() AND NOT city.IsNoOccupiedUnhappiness(): F ← F/5
return max(1,F)
```


## 4. Formula catalog

The stable IDs are Task1U **families**, not individual instruction IDs. Each row enumerates all material mutations in that family; section 3 expands the loops and exact nested guards. Source abbreviations: **U**=`CvUnitProductionAI.cpp::CheckUnitBuildSanity`; **C**=`CvCityStrategyAI.cpp::ChooseProduction`; **D**=`CityStrategyAIHelpers::ReweightByTurnsLeft`; **V**=`CvWeightedVector`. Names in conditions inherit section 3 aliases. `B` and `F` never mean a final selection probability.

Telemetry column: “DIRECT” means the arithmetic boundary is observable **when enabled and retained**, not that its branch inputs are logged. Unchanged mutations are suppressed. Hard rejects generally become optional `AIProductionFilter` rows, discarding candidate/term shells; the final negative-bonus rejection is retained. Internal accumulator arithmetic (e.g. expansion, warValue, influence, religion) is **not** fully logged. See section 13 for precise limits.

| Trace/site ID | Source | Stage | Native variable | Meaning | Condition | Formula | Constants | External inputs | Result | Rejection? | Numeric semantics | Telemetry |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| t001 | CvUnitProductionAI::{Reset,AddFlavorWeights} | Flavor | m_UnitAIWeights | Rebuild unit affinity | Each FlavorUpdate, then each flavor with nonzero effective read, each valid unit | cache[u]=0 at Reset; cache[u]+=UnitFlavor[u,f]*max(0,latest[f]) | 0 | Unit_Flavors; signed city latest at rebuild | cache | No; admission later requires >0 | Signed int product/sum; final read clamp only | Seed observed; products NOT OBSERVED; conditional replay |
| t002 | CvUnitProductionAI::GetWeight | Flavor | GetWeight result | Consume affinity | Ordinary chooser/cache-addend read | barbarian ? 1 : cache[u] | 1 | Owner type, serialized cache | initial W or operation addend | Ordinary W<=0 never enters PRE | Integer; barbarian bypass applies to GetWeight, not direct recommender cache read | InitialWeight DIRECT; cache addend in composite PARTIAL |
| t003 | CvUnitProductionAI::RecommendUnit | Recommendation | eUnitAIType | Role admission | RecommendUnit role<=NO_UNITAI; missing entry; !hasRole; !allowResource && ResourceType!=NO_RESOURCE; !canTrain | RETURN NO_UNIT for invalid role; otherwise CONTINUE failed item | NO_UNITAI | Unit_AITypes, resource flag, native legality/current unit | recommendation list | Yes, before scoring | Enum/bool; native enumeration order | Failed recommendation predicates NOT OBSERVED |
| t004 | CvUnitProductionAI::RecommendUnit + D | Recommendation | iTempWeight, iWeight | Rank within requested role | Legal matching role; cache exactly zero gets fallback | W=cache; if W==0: W=sum_f coefficient; W=duration(W,T); keep W>0; first stable descending item | 0 | Direct cached sum, coefficients, native turns | recommended unit | W<=0 excluded | Duration float/double; no RNG; negative cache does not get fallback | Recommendation duration/best marker DIRECT if terms on |
| t005 | U | Sanity | iBonus, iFlavorWeight | Compress raw seed | Entry; seed<1 or null unit rejects | B=0; F=int(sqrt(float(abs(10*seed)))) | 0,1,10 | Caller seed; unit entry | F | SR_IMPOSSIBLE | Native float root and truncation; no saturation | Seed DIRECT; root RECONSTRUCTIBLE, no compression term at current HEAD |
| t006 | U | Sanity | bDesperate | City/control legality | !free && purchase && !goldPurchaseLegal; !free && !purchase && puppet; !free && siege && !combat | EARLY REJECT in each branch | GOLD | Native purchase query; puppet; siege | none | IMPOSSIBLE; IMPOSSIBLE; STRATEGY respectively | Bool; no B change | Optional Filter; excluded shells/terms dropped |
| t007 | U | Sanity | building count; upgrade set | Maturity/obsolescence | buildings<2 && !siege && !purchase; or any allowed-training class is candidate upgrade | EARLY REJECT STRATEGY | 2 | City buildings; allowed class set; Unit_ClassUpgrades | none | Yes; free is not exemption here | Native membership/ordering | Optional Filter |
| t008 | U | Sanity | iAverageGoldPerUnit, iTurnsLeft, iBonus (B) | Financial risk | !siege && !free && combat && !NoMaintenance && !Trade | A=maintenance/max(1,totalUnits); K=bankruptcyTurns(A); K<9 reject; else K<17: B-=A*25 | 1,9,17,25 | Cached upkeep, gold/rate API | B | SR_MAINTENANCE below 9 | DIV toward zero; < thresholds | Changed B DIRECT; A/K not observed; optional Filter |
| t009 | U | Sanity | bHavePlot | Placement | combat && hasGarrison && domain!=AIR | Scan indices 1..36; require nonnull valid-move empty-combat plot and matching water/SEA or dry/LAND; none => reject | RING0=1, RING3=37, 0 | Native map placement/garrison | none | SR_IMPOSSIBLE | First success; exclusive upper bound | Optional Filter; map witnesses NOT OBSERVED |
| t010 | U | Sanity | iNumExplorers/Land/Sea/TotalUnits | Count normalization | All; current production excluded only if !purchase and valid entry | X=count(EXPLORE,true,true); L=militaryLand+producing(LAND,true); N=militarySea+producing(SEA,true); current LAND EXPLORE: X--; else current combat LAND:L--; else SEA:N--; total=L+N; L-=X | 1 | Native counts/queue | X,L,N,total | No | Ordered else-if; total before explorer subtraction | NOT OBSERVED |
| t011 | U | Sanity | recommended counts | Force caps | needsSupply; LAND non-EXPLORE L>=landTarget; else SEA N>=navyTarget; else role EXPLORE X>=explorerTarget | EARLY REJECT UNITSUPPLY | >= | Cached recommended sizes | none | Yes, also operation/free if guarded role matches | No compensating score can override | Optional Filter; target/counts NOT OBSERVED |
| t012 | U | Sanity | B; iLimit | Minor forces | !free && minor && needsSupply | total>max(4,(era+3)*max(1,cities)) reject; SEA N<=2: B+=max(0,300-N*100); if N<target: B+=(target-N)*100 and bullied +100 else reject; LAND L<=2: B+=max(0,800-L*100); if L<target: B+=(target-L)*150 and bullied +250 else reject | 4,3,1,2,0,300,100,800,150,250 | Era/cities, target counts, bullied state | B | UNITSUPPLY | Total cap strict >; targets strict < | Changed B DIRECT; filters optional; operands/guards PARTIAL |
| t013 | U | Sanity | landmass | Tiny island | !free && combat && valid landmass.tiles<=3 && LAND && land garrison && !operation | EARLY REJECT USELESS | 3 | Map landmass, garrison | none | Yes | Does not exempt placement or other gates | Optional Filter |
| t014 | U | Sanity | B; aluminum availability | Resource admission | Nonminor; ResourceType exists; separate nonspaceship science-pursuit/close aluminum check | available(false)>0: B+=5*available else reject; if aluminumRequirement>0 && aluminumAvailable(false)<=spaceshipReserve+coreReserve: reject | 0,5 | Units.ResourceType, resource accounting, victory/reserves | B | IMPOSSIBLE resource; STRATEGY aluminum | Imports excluded by false argument; <= reservation | Changed B DIRECT; optional Filter; resource facts PARTIAL |
| t015 | U | Sanity | iBonus (B) | Resource surplus/investment | Nonminor; first term nonspaceship && ResourceType exists; investment independent | B+=max(40,(available(false)-requirement)*40); independently investedClass: B+=500 | 40,500 | Unit resource quantity, city investment | B | No direct rejection | max floor 40 on addend, not score; may combine t014 | Changed B DIRECT; same Step can have two sites |
| t016 | U | Sanity | count, iNumArmies, iBonus (B) | Special support | Nonminor && default CITY_SPECIAL; count after removing current matching role if !purchase; count<land/6 | B+=2000*max(3-count,1); within same count<armies branch if operation: B+=10000 | 6,2000,3,1,10000 | Default-role count including production, normalized land | B | No | DIV land/6; no bonus when count>=armies | Final B increments DIRECT; internal count PARTIAL |
| t017 | U | Sanity | iTotalAlready, iBonus (B) | Support/siege ratio | Nonminor && !free && IsCityAttackSupport && !operation | existing=count(defaultRole,false); bombard=count(CITY_BOMBARD,true); bombard<existing reject else B+=10*(5-existing) | 10,5 | Units.CityAttackOnly, counts | B | USELESS | Addend can be negative | Changed B DIRECT; optional Filter |
| t018 | U | Sanity | iBonus (B) | Suicide/nuclear | Nonminor && Suicide | NukeDamageLevel>0: +100; else RangedCombat>0 && nukes>0: -50; else +25 | 100,50,25 | Unit fields, extant nukes | B | Only downstream B<0 | Ordered else-if | Changed B DIRECT |
| t019 | U | Sanity | iSurplus, iBonus (B) | Affordable special units | Nonminor && (PolicyType!=NO_POLICY \|\| MoveAfterPurchase) | (d,cap)=(10,250) combat/war; (25,200) combat/peace; (50,150) civilian; surplus=(gold-price)/d; if >0 B+=min(cap,surplus) | 10,250,25,200,50,150 | Gold/native purchase cost; major-war flag | B | No | DIV before positivity/cap; also runs during training | Changed B DIRECT; price/surplus PARTIAL |
| t020 | U | Sanity | iExploreBonus, iBonus (B) | Carrier/explorer need | Nonminor; carrier !operation && !NeedAirCarriers rejects; LAND EXPLORE positive target-X | B+=(explorerTarget-X)*500 when >0 | 500 | Carrier helper; explorer target/count | B | Carrier BALANCE | Inner minor carrier test unreachable here; no active sea-explorer term | Changed B DIRECT; optional Filter |
| t021 | U | Sanity | iValue, iWarValue, iBonus (B) | Naval deficit | Nonminor SEA combat; ocean connection required | V=navyTarget-N; if V>0 && giftedUnitInfluence>0 B+=75; V*=max(1,era); if V>0 && !barbarian: V*=5 for critical naval else *=2 for need, then V*=warValue if warValue>0; B+=V*30 | 75,1,5,2,4,2,1,10,30 | Targets/counts, era, cached naval defense, war list/types/unfriendly | B | USELESS without ocean | warValue=sum major enemy (matching unfriendly 4/matching other 2/other domain 1) DIV max(1,all enemies), then +10 if overall SEA; preserve order | Only resulting B increments DIRECT; V and warValue NOT OBSERVED |
| t022 | U | Sanity | iValue, iWarValue, iBonus (B) | Land deficit/escort | Nonminor LAND combat | V=landTarget-L; if V>0 && giftInfluence>0 B+=150; V*=max(1,era); if V>0 && !barbarian compute warValue, multiply V if positive; B+=V*30 | 150,1,4,2,1,15,2,1,30 | Land targets/counts, era, wars, local founders/army IDs | B | No direct rejection here | Same war averaging as t021 but +15 for overall LAND; then DEFENSE/ATTACK or COUNTER with option off: +2 unassigned founder/+1 assigned founder to warValue | B increments DIRECT; derived V/warValue NOT OBSERVED |
| t023 | U | Sanity | emptySlots, iBonus (B) | Air balance | Nonminor AIR; default bomber/fighter or other | Bomber: if bombers*2>fighters*3 reject; fighter converse; accepted bomber/fighter B+=2000+(maxAir-teamAirCount(true))*100; other B+=1000 | 2,3,2000,100,1000 | Default-role counts including production; local team slots | B | BALANCE | Strict ratio comparison; slots not locally clamped | Changed B DIRECT; optional Filter |
| t024 | U | Sanity | iNeedAir, iBonus (B) | Anti-air need | Nonminor && ((LAND && interceptRange>0) \|\| BaseLandAirDefense>20) | For each other valid major neighbor or wartime opponent with air!=0: if ourAA<cities need+=cities; if theirAir>=ourAir need+=cities; B+=need*50 | 0,20,50 | AA cache, city count, diplomacy/proximity/team war; air counts(false) | B | No | Two independent additions per opponent; MAX_MAJOR_CIVS loop | Aggregate B DIRECT; opponent contributions NOT OBSERVED |
| t025 | U | Sanity | B; iProductionBonus | Conquest/production fit | Nonminor; conquest needs Combat>0 and valid active GS_CONQUEST; production modifier positive independently | Conquest: B+=50; positive unitClassProductionModifier: B+=modifier/5 | 50,5 | Economic strategy; effective player class modifier | B | No | DIV before adding | Changed B DIRECT |
| t026 | U | Sanity | iInfluence, iBonus (B) | Diplomatic mission | Nonminor && MOD_BALANCE_VP && MESSENGER; valid met minor, no local messenger, count(true)<=3 | I=sum mission influence separately for unit free, player free-count !=0, city free promotions; NEED_DIPLOMATS: I*=2 else CRITICAL:I*=3 else reject; paper from CS alliances>0: I*=2; B+=I | 3,0,2,3,2 | Promotion data/membership; economic strategy; paper | B | USELESS on gates | No dedup across sources; count>3 is rejection despite old comment; normal NEED has priority | Only B+=I DIRECT; multipliers/individual promotions NOT OBSERVED; optional Filter |
| t027 | U | Sanity | iBonus (B) | Spaceship part | Nonminor && SpaceshipProject!=NO_PROJECT; AI city-production control rejects first | GS_SPACESHIP active: +10000 else +1000; close: +10000 else +2500; positive space modifier: B+=modifier*100; if B<=0 B=1 | 10000,1000,2500,100,1 | Human/control mode, strategies, victory, city modifier | B | STRATEGY for normal AI | Separate spaceship controller owns ordinary AI parts | Changed B DIRECT for paths reaching additions; optional Filter |
| t028 | U | Sanity | iReligiousBonus, iBonus (B) | Belief effects | Nonminor Combat>0; valid state religion and each present/valid belief | R=0; faithKills>0 & ATTACK/FAST membership: R+=faithKills/5; positive enemyCity & attack-set: R+=enemyCity; positive friendlyCity & DEFENSE/COUNTER: R+=friendlyCity; own lands positive either component & defense-set: R+=(ownOther+own)*2/3; their lands & attack-set analogous; each positive killYield: R+=yield/5; B+=R | 0,5,2,3 | Beliefs scalar/yield rows and validity; Unit_AITypes | B | No | Membership sets expanded in §3; per-belief/per-yield DIV occurs before sum; no separate clamp of two-component sums | Aggregate B DIRECT; belief subterms NOT OBSERVED |
| t029 | U | Sanity | iBonus (B) | Trade unit | Nonminor Trade; population>4 required | B+=landPriority*10 if LAND else seaPriority*10; war B-=100; Diplomat trait B+=750 else +=700 | 4,10,100,750,700 | Stored city trade ranking, major wars, derived trait flag | B | USELESS if population<=4 | Independent priority/war/trait terms | Changed B DIRECT; optional Filter |
| t030 | U | Sanity | iBonus (B) | Civilian effects/trait fit | Nonminor; each property/trait pair in §3 independently | For each true unit property add 100; for its matching trait condition add another 100 | 100 per occurrence | Unit GA/beaker/culture/messenger/gold/buyCS/hurry/general/admiral/greatwork fields; derived trait flags | B | No | Not else-if; simultaneous properties stack | Changed B DIRECT; multiple indistinguishable same-Step add-100 sites |
| t031 | U | Sanity | iFlavorExpansion, iBonus (B) | Settler urgency | Default SETTLE, outside nonminor guard | Reject foodTurns<=1, ENOUGH_EXPANSION, ENOUGH_SETTLERS or local settler; E=GS_EXPANSION; quality>0:E+=quality; early:+100; feeder:+50; WLTKD:+10; unhappy:-10; capital && cities>2:E-=25 then E+=capitalSettlerModifier; E<=0 reject; E+=skippedSettlers*10; B+=E*23 | 1,100,50,10,10,2,25,10,23 | Settlement quality, direct GS flavor, city/player strategy/traits/count | B | STRATEGY/BALANCE/USELESS as §3 | E positivity checked BEFORE skipped counter; preserve two capital mutations | Only B+=E*23 DIRECT; E components NOT OBSERVED; optional Filter |
| t032 | U | Sanity | iBonus (B) | Archaeology | Nonminor ARCH; NEED_ARCHAEOLOGISTS required | count(true)<=0:+5000; culture pursuit:+5000; digTourism>0:+2500; each considered yield artifactChange>0:+500; stop above CULTURE_LOCAL unless JFD | 5000,5000,2500,500,0 | Role count, strategy, victory/trait effects, JFD gate | B | BALANCE without NEED | Yield-loop bound is branch-dependent | Changed B DIRECT; optional Filter |
| t033 | U | Sanity | iWorkBoatsNeeded, closest, iBonus (B) | Workboat demand | WORKER_SEA; reject existing nonfriendly sea zone | reachable safe range12; needed-- per nearby WORKER_SEA unit and eligible producing city; needed++ each owned unimproved resource needing workboat with nonrazing owning city (bonus resources need work range); closest=min path length; needed<=0 reject; training B+=1000*needed*(localPop+era); purchase B+=(1000*needed)*(capitalPop+era)-closest | 12,0,1000,MAX_INT | Native reachability/plot resource and improvement predicates, counts/population | B | STRATEGY zone; USELESS no demand | Decrements before plot filters; no owner test on nearby units/city; own production omitted only !purchase; exact loop §3 | Aggregate B DIRECT; targets/path lengths NOT OBSERVED; optional Filter |
| t034 | U | Sanity | missing, scale, iBonus (B) | Worker demand | WORKER; friendly/no zone, no local owned worker; valid active ENOUGH rejects | missing=citiesNeedingImprovements+1-count(WORKER,true); scale=3 if missing>2 else1; WANT B+=200*missing*scale; independently NEED B+=500*missing*scale | 1,3,2,1,200,500 | Cached city-improvement count, unit count, city strategies | B | STRATEGY zone; USELESS local/ENOUGH | No max(0,missing); additions may be negative | B increments DIRECT; locals NOT OBSERVED; optional Filter |
| t035 | U | Sanity | iWarBooster, iBonus (B) | War/local/operation pressure | Nonminor; combat matching overall LAND/SEA war; major-war threat; combat operation skip>0 | B+=allEnemyCount*100 if matching war domain; atWar: combat B+=threat else B-=threat; combat && operation && skip>0: B+=skip*100 | 100,0,100 | War types/lists, city threat, skipped operation counter | B | No direct rejection | allEnemyCount includes minors, while atWar excludes minor-only wars; skip may already increment on insertion | Changed B DIRECT |
| t036 | U | Sanity | iBonus (B) | Best training city | Nonminor combat && cities>1 | Best for combat class: B+=25*cities; independently best for domain: B+=25*cities | 1,25 | Cached best-city arrays; count | B | No | Both bonuses stack | Changed B DIRECT; criterion scores NOT OBSERVED |
| t037 | U | Sanity | iPromotionBonus, iBonus (B) | Promotion/unique fit | Nonminor; promotion loop only combat; civilization class override independent | P=0; each valid promotion: trait class +100, trait combat +10, player free +10; after three tests if P>=100 break; if P!=0 B+=P; overridden class B+=100 | 0,100,10,10,100,100 | Trait/player promo membership; civ mapping | B | No | Stop threshold is not clamp; can exceed100 (e.g.120) | Aggregate P/unique B increments DIRECT; promotion loop NOT OBSERVED |
| t038 | U | Sanity | iBonus (B) | Operation/role/garrison | Nonminor combat | operation:+500; ranged>0:+rangedStrength; underrepresented default role:+200; LAND with no LAND garrison:+25 | 500,200,25 | Unit ranged stat; cached diversity set; garrison | B | No | All independent additions | Changed B DIRECT |
| t039 | U | Sanity | iBonus (B) | Emergency force urgency | LAND L<=cities*2; independently SEA N<=effectiveCoastalCities; independently siege | Each tiny-force branch: combat +300 else -300; siege: combat +500 else -500 | 2,300,500 | Normalized counts, city counts, siege | B | Only later negative B rejection | Outside minor guard; no operation exemption | Changed B DIRECT |
| t040 | U | Sanity | iBonus (B) | Barbarians/current unit | combat; current-unit branch additionally !purchase | ERADICATE_BARBARIANS +250 else CRITICAL +500; current==candidate: war+100 else+50; else current combat:-100 | 250,500,100,50,100 | Military strategies, current unit, major-war flag | B | Only later negative B rejection | Ordinary strategy branch wins over critical if both true; current branch else-if | Changed B DIRECT |
| t041 | U | Sanity | iInstantYieldBonus, iBonus (B) | Completion/free/purchase | All yields positive only; free and B<=F; purchase combat siege | I=sum_y positiveYield[y]*1; B+=I; if free && B<=F: B=F; if purchase && combat && siege: B+=250 | 0,1,250 | Unit_YieldOnCompletion, free/purchase/siege context | B | No direct rejection | Free floor changes BONUS, so pre-occupation score at least2F unless later role rejection | Aggregate I/floor/purchase increments DIRECT |
| t042 | U | Sanity | iBonus (B) | Optional role balance | combat && MOD_AI_UNIT_PRODUCTION && mapped default role | NEED role:+100; else matching ENOUGH: reject BALANCE except ATTACK_SEA; exact nine-role map §3 | 100 | Cached military role strategies; option | B | BALANCE | NEED takes priority; no operation/free exemption; ATTACK_SEA enough code inactive | Changed B DIRECT with NEED strategy Reason; optional Filter for ENOUGH |
| t043 | U | Sanity | iBonus (B), iFlavorWeight (F) | Finalize sanity | B<0; then occupation; all survivors | B<0: return SR_UNKNOWN=0; else F+=B; occupied && !NoOccupiedUnhappiness:F/=5; return max(1,F) | 0,5,1 | Accumulated bonus, city occupation | sanity result | UNKNOWN even if F+B would be positive | DIV before final floor; other rejects -1..-6 | Negative B reject retained; F addition/division DIRECT when changed; final floor RECONSTRUCTIBLE |
| c-op | C | Admission | iTempWeight | Operation seed | GetUnitForOperation()!=NO_UNIT | OP_BASE+(GS_OFFENSE+skippedOps)*MULT+GetWeight(requested); append if >0; then skippedOps++ | 5000/250 defaults; +1 | Defines, GS flavor, request, GetWeight (barbarian1 else cache) | PRE | Nonpositive seed excluded | Seed before bump; sanity later reads bumped count | InitialWeight DIRECT; components PARTIAL |
| c-army | C | Admission | iTempWeight | Army seed | GetUnitTypeForArmy()!=NO_UNIT | ARMY_BASE+GS_OFFENSE*MULT; append if >0 | 750/250 defaults | Defines, GS flavor, request | PRE | Nonpositive excluded | No cache addend | InitialWeight DIRECT |
| c-special | C | Sanity | iNewWeight | Special shared gate/early urgency | OPERATION or ARMY, valid next op slot + same muster | S=U(operation=true); if S>0 && earlyExpansion:S*=3; admit if S>0 | 3 | Operation request, phase | POST | Failed muster/result excluded | Multiply after unit scorer return | SanityWeight stores multiplied pre-duration value; post-U ×3 RECONSTRUCTIBLE/PARTIAL |
| d-duration | C::ReweightByDuration + D | Duration | iTurns, iNewWeight | Time discount | Each POST item, including units | e=float(base+T*perTurn); W=int(double(S)/pow(double(T),double(e))) | 0.15f,0.015f defaults | Defines, native turns | FinalWeight | No removal of resulting zero | Float expression then double pow/division; int truncate | Normal Sanity/Final/turns DIRECT; no normal duration Term; Hurry changed boundary Term |
| c-fallback | C | Competition | m_Buildables | Emergency raw fallback | POST.size()==0 after duration | FINAL=sorted PRE, unchanged raw weights | 0 | PRE | Final list | Restores prior sanity exclusions | Not triggered merely by all-zero weights | RAW_FALLBACK, SanityWeight=-1, FinalWeight raw |
| s-half | C | Selection | bContinueWithCurrentBuild | Inertia/victory band | Rank scan until weight<best/2 | First current unit(any tag)/eligible building/current or valid-victory project wins | 2 | Current production, victory settings | winner | No weighted cutoff runs | Integer best/2; inclusive boundary; stable scan | SelectionMode and winner DIRECT |
| s-defense | C | Selection | bTopChoiceIsDefenseProcess | Defense override | No scan winner && VP && top process.DefenseValue>0 | winner=FINAL[0] | 0 | Process DB DefenseValue, option | winner | Bypasses draw | Deterministic | SelectionMode/winner DIRECT |
| s-cutoff | V::ChooseAbovePercentThreshold | Selection | iCutoff | Eligible weighted pool | Highest!=0 and clamped p>0 | p=CLAMP(p,0,100); cutoff=highest*p/100; retain weight>=cutoff | 0,100 | Handicap cutoff, final list | eligible source indices | Below cutoff excluded | Integer multiply then divide; p=0 all weighted, highest=0 uniform first | PoolIndex DIRECT; threshold RECONSTRUCTIBLE with loaded handicap |
| s-draw | V::{ChooseByWeight,ChooseAtRandom} | Selection | iTotalWeight, iChoice, uChoice | Actual winner | No deterministic bypass | sum eligible W; draw r in [0,sum); subtract W in order until r<0; zero total uniform index [0,size) | 0; seed0x0e36d18b | Seed cityID/map seed/game turn, list/order | winner | No | Exclusive integer bounds; still draws for one item | Draw reason DIRECT if terms; RNG seed inputs NOT fully logged |
| a-rush | C | Application hint | iRushIfMoreThanXTurns,bRush | Builder chop urgency | Selected finite duration>scaled threshold | limit=RUSH_DEFINE; limit*=TrainPercent; limit/=100; bRush=T>limit; process forces false | 15 default,100 | Define/game speed/turns | pushOrder rush flag | Not gold Hurry | Integer multiplication then division; strict > | Not final candidate score; proposed/order outcome only |

## 5. Constant and configuration catalog

### Literal source constants

These are source literals, not difficulty multipliers or universally configurable weights. Section 4 supplies their exact guards; repeated values at different sites have different meanings.

| Sites | Literal values and purpose |
|---|---|
| t001–005 | Cache reset `0`; barbarian affinity `1`; positive admission `>0`; compression multiplier `10`, minimum input `1`. |
| t007–009 | Maturity `<2` buildings; bankruptcy `<9` reject / `<17` penalty; upkeep multiplier `25`; placement indices `RING0_PLOTS=1` through `<RING3_PLOTS=37` (36 surrounding indices, center index 0 omitted). |
| t010–013 | Current counts decrement `1`; minor total floor `4`, era offset `3`, city floor `1`; initial small-force check `<=2`; naval `300-100*N`, land `800-100*L`; deficits `100` sea / `150` land; bullied `100` sea / `250` land; tiny landmass `<=3`. |
| t014–020 | Required resource `5*available`; surplus floor/multiplier `40`; investment `500`; special-unit army divisor `6`, bonus `2000*max(3-count,1)`, operation `10000`; support `10*(5-existing)`; suicide `+100/-50/+25`; surplus divisors/caps `(10,250)/(25,200)/(50,150)`; explorer deficit `*500`. |
| t021–025 | Gift pressure `75` sea / `150` land; era floor `1`; naval critical `*5`, need `*2`; enemy weights `4/2/1`, domain additions `10` sea / `15` land, escort `2/1`, final deficit `*30`; air balance `2/3`, air slots `2000+100*empty`, other air `1000`; AA threshold `>20`, per-need `*50`; conquest `50`; production-modifier divisor `5`. |
| t026–030 | Messenger reject count `>3`; normal/critical need `*2/*3`, paper `*2`; spaceship `10000/1000`, close `10000/2500`, production modifier `*100`, bonus floor `1`; religious `DIV 5` and `*2 DIV 3`; trade population `<=4`, priority `*10`, war `-100`, diplomat `750` else `700`; each civilian-property and trait match independently `+100`. |
| t031–034 | Settler growth `<=1`; quality positive only; expansion `+100/+50/+10/-10`, capital after `>2` cities `-25 + modifier`, skipped `*10`, final `*23`; archaeologist `5000/5000/2500/500`; workboat reach `12`, scoring `1000`, distance initialized `MAX_INT`; worker road allowance `+1`, shortage `>2` escalates `*3` else `*1`, WANT `200`, NEED `500`. |
| t035–043 | Matching war enemy `100`, operation skip `100`, best-city each `25*cities`; promotion additions `100/10/10`, break `>=100`, unique `100`; operation `500`, diversity `200`, missing land garrison `25`; tiny land threshold `cities*2`, force bonus/penalty `±300`, siege `±500`; barbarians `250` else critical `500`; current `100/50/-100`; completion yield scale `1`, purchase siege `250`; optional role need `100`; negative bonus `<0` rejects; occupation `DIV 5`; result `max(1,F)`. |
| RNG | `hash32` multipliers/addend `747796405`, `2891336453`, `277803737`; shifts `28,4,22`; mixer `0x9e3779b9`, shifts `6,2`; unsigned modulo2^32 and final `%limit`. |
| Shared chooser | Special early-expansion sanity `*3`; process enumeration production minimum `500` hundredths; defense-process seed `100`; process turns `1`; continuation divisor `2`; cutoff percent range `0..100`; selection seed `0x0e36d18b`; rush game-speed divisor `100`. |
| Return sentinels | `SR_UNKNOWN=0`, `SR_IMPOSSIBLE=-1`, `SR_UNITSUPPLY=-2`, `SR_MAINTENANCE=-3`, `SR_STRATEGY=-4`, `SR_USELESS=-5`, `SR_BALANCE=-6`. Despite the source comment “all negative,” UNKNOWN is zero. All fail the chooser's strict `>0` test. |

`MAX_MAJOR_CIVS`, `NUM_YIELD_TYPES` and native ID bounds are compile/schema enumeration limits, not desirability weights. The inland-sea tiles-per-ship block, sea-explorer bonus and supply-proximity bonus block are commented out and do not execute.

### Defines / CustomModOptions

**No inspected DB is certified as the effective loaded VP 5.4.8 ruleset.** “Snapshot” below is the identified reference DB, not a claim about a current game. Source defaults/SQL intentions and effective runtime values are separate evidence.

| Name | Source default/intention | Reference snapshot | Source and consumption |
|---|---:|---:|---|
| `AI_CITYSTRATEGY_OPERATION_UNIT_BASE_WEIGHT` | 5000 | 5000 | `CvGlobals.cpp` `GD_INT_INIT/CACHE`; CP `Defines/CoreDefineChanges.sql` explicitly inserts 5000; operation seed. |
| `AI_CITYSTRATEGY_ARMY_UNIT_BASE_WEIGHT` | 750 | 750 | `CvGlobals.cpp`; army seed. |
| `AI_CITYSTRATEGY_OPERATION_UNIT_FLAVOR_MULTIPLIER` | 250 | 250 | `CvGlobals.cpp`; both operation and army offense composites. |
| `AI_PRODUCTION_WEIGHT_BASE_MOD` | `0.15f` | 0.15 | `CvGlobals.cpp` `GD_FLOAT_INIT/CACHE`; duration exponent. |
| `AI_PRODUCTION_WEIGHT_MOD_PER_TURN_LEFT` | `0.015f` | 0.015 | Same; duration exponent per turn. |
| `AI_ATTEMPT_RUSH_OVER_X_TURNS_TO_BUILD` | 15 | 15 | `CvGlobals.cpp`; speed-scaled chop-rush hint after selection, not score. |
| `DEFAULT_FLAVOR_VALUE` | Configured personality default | 5 | `CvFlavorManager` initialization; already part of consumed personality, not another unit multiplier. |
| `FLAVOR_RANDOMIZATION_RANGE` | Configurable initialization range | 2 | `RandomizeWeights`; runtime personality RNG range. |
| `PERSONALITY_FLAVOR_MIN_VALUE`, `PERSONALITY_FLAVOR_MAX_VALUE` | Initialization clamps | 1, 10 | Flavor manager initialization/randomization/map adjustments, not clamping final city strategy flavor. |
| `FLAVOR_EXPANDGROW_COEFFICIENT`, `FLAVOR_STANDARD_LOG10_TILES_PER_PLAYER` | Map-size adjustment parameters | 8, 2.1 | `CvFlavorManager::AdjustWeightsForMap`; Expansion/Growth personality inputs. |
| `CITY_MIN_SIZE_FOR_SETTLERS` | Native training threshold | 4 | `CvCity::canTrain`; legality before ordinary unit scoring. |
| `VERY_UNHAPPY_CANT_TRAIN_SETTLERS` | Native rule gate | 0 | `CvPlayer::canTrainUnit`; source/effective settings can differ. |
| `DEFAULT_MAX_NUM_BUILDERS` | Native builder cap | -1 | Player training legality; negative disables ordinary cap. |
| `MAX_UNIT_SUPPLY_PRODMOD`, `PRODUCTION_PENALTY_PER_UNIT_OVER_SUPPLY` | Native supply legality | 70, 5 | `CvCity::canTrain`; distinct from sanity's recommended-force cap. |
| `AI_UNIT_PRODUCTION` | CP option row 0 | 0 | `CustomMods` cached option; t022 COUNTER escort difference, t042 role balance and upstream role strategies. Requires relevant role data for useful enabled behavior. |
| `BALANCE_VP` | CP row 0; VP SQL sets 1 | 1 | Human automation, diplomatic-unit scoring, defense-process override and native rules. |
| `BALANCE_CORE_JFD` | CP row 0 | 0 | t032 extends yield loop beyond CULTURE_LOCAL; affects independent accounting paths as documented by their owners. |
| `BALANCE_UNIT_INVESTMENTS` | CP row 0 | 0 | Native cost/investment state; t015 reads actual invested-class state. |
| `CORE_PUPPET_BUILDING_LIMITATIONS` | CP row 1 | 1 | Shared PRE competitor admission/native puppet legality. |
| `UNITS_RESOURCE_QUANTITY_TOTALS` | CP row 0 | 0 | Native resource legality, not the t014/t015 surplus formula. |
| `AI_UNIT_DECISION_LOGGING` | Task2U row 0 | Absent | Current diagnostic master; not in gameplay baseline. Logger must also be enabled. |
| `AI_UNIT_DECISION_LOGGING_MAJORS_ONLY` | Task2U 1 | Absent | Diagnostic player filtering. |
| `AI_UNIT_DECISION_LOGGING_FILTERS` | Task2U 0 | Absent | Optional filter rows. |
| `AI_UNIT_DECISION_LOGGING_TERMS` | Task2U 1 | Absent | Optional arithmetic/recommendation/selection terms. |
| `AI_UNIT_DECISION_LOGGING_FLAVORS` | Task2U 1 | Absent | Optional sparse state stream. |

Cached CustomMod macros require the native accessor to be loaded, not merely a table row or a log line; see [the existing option contract](../../architecture/database-loading.md#vp-548-cached-custommod-option-contract). This report does not infer a running option from either source or reference DB.

`HandicapInfos.CityProductionChoiceCutoffThreshold` is a **DB column**, not a Define: CP `Difficulty/DifficultyTableChanges.sql` adds it with default **90**. All nine rows in the reference snapshot read 90. `ChooseProduction` reads **game handicap**, `GC.getGame().getHandicapInfo()`, rather than a per-player production-quality constant. Loaded mods can override the column.

### Database values

Keys here are symbolic loaded types, resolved to actual IDs at cache load; never assume all units/civilizations share one coefficient or role.

| Table | Columns/key | Meaning and variation |
|---|---|---|
| `Unit_Flavors` | `(UnitType,FlavorType) → Flavor` | Unit-specific affinity coefficient; missing reads 0. VP `AI/UnitFlavorSweeps.sql` is source provenance; mods can replace rows. |
| `Flavors` | `ID,Type` | Index mapping/order for coefficient vectors. Relevant to cache arithmetic and sparse-state names. |
| `Units` | `Type → Combat,RangedCombat,Domain,DefaultUnitAI,Class,CombatClass` | Combat flag/strength, domain, default role, class identities; varies by unit. |
| `Units` | `NoSupply,NoMaintenance,Trade,CityAttackOnly,Suicide,NukeDamageLevel` | Direct rule classifications; `CityAttackOnly` supplies `IsCityAttackSupport()`. |
| `Units` | `ResourceType,SpaceshipProject,PolicyType,MoveAfterPurchase,AirInterceptRange,BaseLandAirDefense` | Resource special unit, part/project identity, special affordability and air-defense tests. |
| `Units` | `GoldenAgeTurns,BaseBeakersTurnsToCount,CultureBoost,BaseGold,CanBuyCityState,BaseHurry,WorkRate` | Civilian-property bonuses and automated-human admission; nonzero test as coded. |
| `Unit_AITypes` | `(UnitType,UnitAIType)` | Multi-role eligibility; not identical to Units.DefaultUnitAI. |
| `Unit_ClassUpgrades` | `(UnitType,UnitClassType)` | Upgrade membership used with runtime allowed-training classes. |
| `Unit_ResourceQuantityRequirements` | `(UnitType,ResourceType) → Cost` | Resource quantity; native legality and resource scoring/reservation. `GetResourceQuantityRequirement` null-array sentinel is -1; do not substitute a universal positive cost. |
| `Unit_YieldOnCompletion` | `(UnitType,YieldType) → Yield` | Positive entries add score, not necessarily final game-speed-adjusted yield awards. |
| `Unit_FreePromotions`, `UnitPromotions` | `(UnitType,PromotionType)`; promotion `Type → DiploMissionInfluence` | Diplomat mission influence; unit/player/city membership are added separately. |
| `Unit_UniqueNames` | UnitType, UniqueName, GreatWorkType, EraType | `IsGreatWorkUnit()` scans great-work entries; no invented single `Units.IsGreatWorkUnit` column. |
| `Civilization_UnitClassOverrides` | `(CivilizationType,UnitClassType) → UnitType` | Native civilization replacement/unique classification; effective civ mapping matters. |
| `Policy_UnitClassProductionModifiers` | `(PolicyType,UnitClassType) → ProductionModifier` | Supplies active player class-modifier state; t025 uses positive aggregate `DIV 5`, not raw row alone. |
| `Beliefs` | Belief `Type` scalar faith/combat fields named in t028 | Must belong to valid effective state religion. Own/their-land fields are summed before `*2 DIV 3`. |
| `Belief_YieldFromKills` | `(BeliefType,YieldType) → Yield` | Positive yield coefficients, each `DIV 5` before accumulating. |
| `Trait_FreePromotionUnitClass`, `Trait_FreePromotionUnitCombats` | Trait/promotion/class or combat keys | Membership underlying t037; active/effective trait aggregation is runtime state. |
| `Leader_Flavors`, `MinorCivilization_Flavors` | Leader/minor type, FlavorType, Flavor | Personality origin; not directly the unit cache. Randomization/map adjustments can intervene. |
| `AIEconomicStrategy_City_Flavors`, `AIMilitaryStrategy_City_Flavors` | StrategyType,FlavorType,Flavor | City-directed deltas. Corresponding **Player_Flavors** rows feed non-city recipients, not an extra city multiplier. |
| `AICityStrategy_Flavors`, `CitySpecialization_Flavors` | Strategy/specialization,FlavorType,Flavor | Local signed deltas; specialization changes do not by themselves rebuild cache. |
| `AIGrandStrategy_FlavorMods` | `(AIGrandStrategyType,FlavorType) → Flavor` | Direct personality-plus-GS reads for OFFENSE/EXPANSION; main `AIGrandStrategy_Flavors` blending is not requested by these callers. |
| `MultiUnitFormation_SlotEntries` | MultiUnitFormationType/slot, RequiredSlot, PrimaryUnitType, SecondaryUnitType | Operation/army recommendation request roles, required/open-slot classification. |
| `HandicapInfos`, `GameSpeeds` | Handicap cutoff; `TrainPercent` | Draw threshold and rush hint; costs/rates also consume native game-speed/difficulty data. |
| `Resources`, improvement/build data; prerequisite/class-limit/unit data | Resource usage; workboat improvement and training restrictions | Native helper inputs. Runtime revealed resources, ownership, reachable plots and Lua vetoes cannot be inferred from static rows. |

The reference snapshot has 519 Unit_Flavors rows, 448 Unit_AITypes, 81 quantity requirements, 1 completion-yield row, 735 free-promotion memberships and 170 upgrade rows. These identify snapshot scope, not live content completeness. Static rows determine effects only after runtime membership/strategy/religion and native getter aggregation are applied.

## 6. Variable dictionary

Classification uses the requested vocabulary. “Cached” includes serialized native state whose producer can run earlier than this city decision. Derived getter outputs remain named interfaces; this task does not reproduce independent diplomacy, settlement, trade or tactical optimizers.

| Variable (native where useful) | Meaning | Units/scale | Origin | Static/runtime classification | Used by |
|---|---|---|---|---|---|
| Literal values in §5 | Branch-specific score/threshold/scale constants | Mixed; each site defined | C++ expressions | LITERAL CONSTANT | §4 sites |
| OP_BASE/ARMY_BASE/MULT, base/perTurn, rush threshold | Tunable chooser parameters | Score / dimensionless exponent / turns | Loaded GD accessors | DEFINE | Seeds/duration/application |
| Cutoff percent | Minimum fraction of best | Integer percent | Loaded game handicap row | DATABASE VALUE | Final selector |
| `m_piLatestFlavorValues[f]` | Signed recipient vector | Flavor units; no universal normalization | Base broadcasts + city-directed/local/specialization deltas | CACHED STATE | Actual FlavorUpdate |
| `F_city[f]` (`GetLatestFlavorValue(f,false)`) | Effective rebuild multiplier | `max(0,signed latest)` | Getter at rebuild | DERIVED VALUE | t001 |
| `unit.GetFlavorValue(f)` | Unit flavor coefficient | Integer coefficient | Unit_Flavors cache | DATABASE VALUE | t001/t004 |
| `m_UnitAIWeights[u]` | Last rebuilt unit sum | Raw affinity, not probability | Sum of coefficient products; serialized | CACHED STATE | t002–004 |
| `W/inputWeight` (`iTempWeight/iFlavorWeight` entry) | Candidate initial seed | Raw affinity/composite/fixed score | Ordinary cache or special wrapper | DERIVED VALUE | t005; admission |
| `F` (`iFlavorWeight`) | Compressed seed, later full sanity score | Score points | `sqrti(10*W)`, then B/occupation | DERIVED VALUE | t005/t043 |
| `B` (`iBonus`) | Ordered bonus accumulator | Signed score points | Starts 0; ordered mutations | DERIVED VALUE | t008–043 |
| `unit` / unit entry fields | Strength, domain, default role, flags/effects | Strength/int/bool/enums | CvUnitEntry::CacheResults | DATABASE VALUE | Unit branches |
| `hasRole(UnitAI)` | Multi-role membership | Bool | Unit_AITypes | DATABASE VALUE | Recommender/religion |
| `combat`, `needsSupply` | Scorer classification | Bool | Combat/ranged>0; NoSupply flag | DERIVED VALUE | Shared combat/cap branches |
| `operation/purchase/free` (`bFor*`,`bFree`) | Calling context | Bool | Caller parameters, not unit property | RUNTIME STATE | Gates/bonuses; normal false except special operation |
| `current` (`eCurrentlyProducing`) | Current unit head | Unit ID or NO_UNIT | Actual city queue | RUNTIME STATE | Counts/inertia/continuation |
| `siege` (`bDesperate`) | Under-siege boolean | Bool | `damageTakenLastTurn>5 && AnyPlotBlockaded` | DERIVED VALUE | t006–008/039/041 |
| Buildings, population, city count, effective coastal count, era | Development/empire scale | Counts; era index | Native city/player getters | RUNTIME STATE | Maturity/minor/force/civilian branches |
| Puppet, human automation, human city-production mode, occupation/no-occupation-unhappiness | Control and city status | Bool | Native state/effective rules | RUNTIME STATE | Admission, t006/027/043 |
| Garrison, valid placement, landmass tiles, ocean connection | Location feasibility | Unit/domain/bool/tile count | Native map/city queries | RUNTIME STATE | t009/013/021/038 |
| `iNumExplorers`, `iNumLandUnits`, `iNumSeaUnits`, `iNumTotalUnits` | Normalized counts at this scoring call | Units including specific production populations | Native role/domain APIs, ordered exclusions | DERIVED VALUE | t010–013/016/020–022/039 |
| `GetRecommendLandArmySize`, `GetRecommendNavySize`, `GetRecommendedExplorers` | Recommended target counts | Units; can be negative after allocation | Military size allocation/soft supply/exploration producer | CACHED STATE | t011/012/020–022 |
| Actual supply supplied/to-supply/free | Native training capacity | Units | Player supply accounting/cache | CACHED STATE | canTrain; distinct from recommended caps |
| Active military/economic/city strategies | Strategic pressure/admission flags | Bool per strategy | Manager predicate/timing/veto updates | CACHED STATE | Many direct terms and flavor deltas |
| Naval defense/need; carrier need | Force category pressure | Enum/bool | Cached defense state; HasAirforce and freeCarrierCount | DERIVED VALUE | t020/021 |
| `skippedOps`, `skippedSettlers` | Demand pressure counters | Number of skips, not turns | Military AI serialized counters, chooser bump/reset | CACHED STATE | Seed, t031/035 |
| Operation slot, muster city/plot, primary/secondary role | Outstanding request | IDs/enums | Operation needed-slot list and army formation | CACHED STATE | Special admission/recommendation |
| Army open slots | Outstanding recruitment count | Slots | `GetOpenSlots(true)` per army | RUNTIME STATE | Army request preference |
| `GS_OFFENSE`, `GS_EXPANSION` | Personality with active GS mod | Flavor units | `GetPersonalityAndGrandStrategy(f,false)` | DERIVED VALUE | Composite seeds/t031 |
| Gold, actual unit maintenance, total unit count | Financial input | Gold / gold per turn / units | Treasury/player current and cached values | RUNTIME STATE / CACHED STATE | t008/019 |
| Average maintenance; bankruptcy turns | Hypothetical incremental risk | Gold per unit per turn; turns | `maintenance DIV max(1,units)`; bankruptcy API | DERIVED VALUE | t008 |
| Native purchase price; `iSurplus` | Gold margin preference | Gold then score addend | Actual city/unit purchase-cost calculation; quotient/cap | DERIVED VALUE | t019 even when training |
| `available(resource,false)`, resource requirement | Non-import availability/quantity | Resource units | Runtime accounting / unit requirements DB | DERIVED VALUE / DATABASE VALUE | t014/015 |
| Spaceship/core aluminum reserve; science/culture pursuit/close | Victory plan pressure | Resource units / bool | Native victory planner and diplomacy outputs | CACHED STATE / DERIVED VALUE | t014/027/032 |
| Unit investment | Existing class investment | Bool | City state/native investment option | RUNTIME STATE | t015 and cost estimate |
| `iNum`, `iNumArmies`, `iTotalAlready` | Special/support counts | Units or land DIV 6 | Exact role count APIs and current exclusion | DERIVED VALUE | t016/017 |
| `iValue`, `iWarValue` | Force deficit and war multiplier | Units×era, integer multiplier | Ordered t021/022 formulas | DERIVED VALUE | Land/naval B addend |
| War opponents, unfriendly majors, per-enemy/overall war type; `bAtWar` | Enemy/domain pressure | List/enums/bool | Runtime diplomacy/military state | CACHED STATE / RUNTIME STATE | t021/022/035/040 |
| Bombers/fighters, AA count, `emptySlots`, `iNeedAir` | Air composition/capacity/urgency | Unit/slot/city-count multiples | Role counts, military AA cache, city air count | DERIVED VALUE | t023/024 |
| Promotion influence; `iInfluence` | Diplomatic mission score | Influence units then multipliers | Promotion DB + effective unit/player/city memberships | DATABASE VALUE / DERIVED VALUE | t026 |
| Effective unit-class/space modifiers | Existing production advantages | Integer percentage points | Active rules effects; not a score percentage here | CACHED STATE | t025/027 |
| Valid religion/beliefs; `iReligiousBonus` | State-religion direct benefit | Effect coefficients/score | Belief validity/membership and keyed effects | RUNTIME STATE / DERIVED VALUE | t028 |
| Trade priority | Stored rank percentile of origin routes | Integer roughly 0..100 | Last trade prioritization `(N-rank)*100 DIV N` | CACHED STATE | t029, then ×10 |
| Trait flags and effects | Strategic trait classification/effective effects | Bool/int | Trait aggregation/classifiers, not raw boolean columns | CACHED STATE | Gift/special civilian/worker/settler/promotion branches |
| Settlement quality, expansion score `iFlavorExpansion` | Expansion preference | Quality -50..50 interface; accumulated E then ×23 | Cached settlement plan/GS/strategies/traits/skip counter | DERIVED VALUE | t031 |
| Reachable workboat plots/path distance; `needed`,`closest` | Local improvable-resource net demand | Plots minus units/orders; path length | Native safe reachability and ownership/improvement tests | DERIVED VALUE | t033 |
| Cities needing improvements, builder count, missing/scale | Empire worker pressure | Cities/workers; scale1/3 | Cached improvement-need count and exact role count | CACHED STATE / DERIVED VALUE | t034 |
| Best city for combat class/domain | Training concentration | City IDs | `UpdateBestMilitaryCities` cache | CACHED STATE | t036 |
| Promotion bonus, class override, underrepresented role | Unit fit | Score/bool | Active promotion traits/civ mapping/diversity cache | DERIVED VALUE / CACHED STATE | t037/038 |
| Completion yield / `iInstantYieldBonus` | Static positive completion benefit | Yield coefficients, summed as score | Unit_YieldOnCompletion positive values ×1 | DATABASE VALUE / DERIVED VALUE | t041 |
| `N,S,R,O` | Needed, counted stored, per-turn rate, included overflow | Production hundredths | Native unit cost/progress/modifiers/food/overflow | RUNTIME STATE / DERIVED VALUE | Native turn estimate |
| `T` (`m_iTurnsToConstruct`,`iTurns`) | Estimated completion duration | Native turns, minimum1 on unit calls | Native estimator, captured during enumeration | DERIVED VALUE | Recommendation/duration/rush |
| Exponent/divisor/post-duration score | Time discount | Dimensionless / score | float expression → double power/division → int | DERIVED VALUE | Shared final weights |
| PRE/POST/FINAL order, best/cutoff/eligible sum | Competition representation | List/index/score | Stable ordering, fallback, cutoff | DERIVED VALUE | Continuation/draw |
| `iChoice` / `uChoice` | Actual seeded draw | Integer `[0,total)` or `[0,size)` | Native randCore context | RANDOM RESULT | Final weighted/uniform winner |
| `PoolIndex`,`Selected`,`FlavorStateID` | Diagnostics, not gameplay inputs | Source index/bool/event cutoff | Current Task2U observers | DERIVED VALUE | Explanation only |

Exact count contracts matter: `GetNumUnitsWithUnitAI(role,includeBeingTrained,bDefaultAI=false)` counts extant **current assigned** roles by default; its third argument true switches extant units to entry default role. Included city production always counts head entries by default role. t010 explorers explicitly pass `(EXPLORE,true,true)`; two-argument special/air/worker counts do not silently acquire that third true. `GetNumUnitsInProduction(domain,true)` counts only current heads whose entry **Combat>0**, while other scorer combat tests allow RangedCombat>0. Current-production exclusions therefore can use a different population from the original count; retain exact argument values and ordered subtraction, without inventing a nonnegative clamp.

Immediate producer contracts reused from the maintained manager audit include:

- Bankruptcy: cached average rate is current calculated rate plus recent average gold change `DIV 100`; subtract assumed incremental maintenance. Nonmajor returns INT_MAX; positive resulting average returns INT_MAX; otherwise `gold DIV max(1,-average)`.
- Resource availability: `total(includeImport)-used`. The scorer's `false` excludes import contributions; legality can use `true`. Aluminum reserve is `6-completedParts-currentlyProducingParts`, plus core-city `2*coreCities` minus existing/queued aluminum-building requirements; no invented final clamp.
- Settlement quality: null plot `-50`; reference `<1` gives `50`; otherwise `CLAMP(100*cachedFoundValue DIV reference,50,150)-100`. Only positive quality enters E.
- Naval need helpers use cached defense state; carrier need is `HasAirforce && freeCarrierCount==0`. Diversity and best-city decisions are cached before city choices, not recomputed from a candidate's score.

These bounded producer interfaces are sufficient to identify scorer inputs. Their independent optimizers and complete supply/maintenance accounting remain with the linked owners; reproducing those systems is beyond this scorer specification.

## 7. Branch / special-case map

| Candidate or role | Established difference |
|---|---|
| Ordinary military | Positive cached admission, operation=false; subject to native supply and sanity recommended-force caps; direct deficits/war/garrison/diversity/strength/traits then duration. No operation request required. |
| Operation request | `GetUnitForOperation` requires valid next slot, queried muster city, valid operation/army and access to muster landmass/ocean. Formation primary role is tried first; secondary only if no primary recommendation. Both calls pass `RecommendUnit(role,true)`, allowing resource-coded entries through that optional filter while native canTrain still applies. Composite seed includes cache and skipped pressure. Positive insertion increments skippedOps **before** sanity; operation bonuses can read the new value. |
| Army request | Scan required open slots with `GetOpenSlots(true)`, primary then secondary role, preferring strictly fewer open slots, retaining first tie. Both role attempts pass `RecommendUnit(role,true)`. Seed lacks cache/skipped addends. Later normal sanity still requires an operation slot/muster city and uses operation=true. This verified behavior's intent is unresolved. |
| Duplicate unit contexts | Ordinary, operation and army entries can coexist for one UnitType. They compete separately, have different seeds/contexts and remain distinct in telemetry. There is no ordinary-loop deduplication. |
| Special candidate postprocessing | Both special kinds get ×3 after positive sanity during early expansion. Selecting operation kind resets operation skipped counter; selecting army kind does not inherit that reset. A later ordinary entry of the same type can instead be chosen/continued. |
| Founders/settlers | Branch uses **default SETTLE role**; native `Found` flag and minimum-city-size legality are separate. E bypasses city flavors with direct GS EXPANSION, settlement quality, strategy/trait/capital/skip modifiers. E<=0 rejects before skips; surviving E×23 enters B. After the selection/application block (including continuation), skipped-settler pressure resets if the submitted unit has IsFound() or FINAL has no IsFound() unit of any tag; otherwise it increments. This tests the selected entry/FINAL list, not successful queue acceptance. Early returns before this tail bypass it. |
| Workers/workboats | Default WORKER/WORKER_SEA branches; nonfriendly existing tactical zone rejects (null zone passes). Worker WANT and NEED additions are independent. Workboat demand is a safe-reachable net count and can subtract other owners' nearby workers because no ownership guard is written there. |
| Naval combat | Requires ocean connection in sanity; naval target/era/need/war formula; tiny-navy term uses effective coastal cities. No active sea-explorer-specific sanity bonus; ordinary role flavor/strategy pressure can still exist upstream. |
| Air | Independent bomber/fighter 2:3 balance caps and local empty-slot score, plus generic military rules; native `canTrain` also checks city/team air capacity. AA branch includes any domain with BaseLandAirDefense>20 due to the exact OR predicate. |
| Melee/ranged/siege | General combat means either strength>0. Several conquest/religion gates specifically require **Combat>0**. RangedCombat adds its literal value in t038. CITY_BOMBARD is a role for support ratios/religion/optional siege strategy; no universal melee/ranged percentage exists. |
| Recon | LAND default EXPLORE counts/target and positive deficit×500; explorers are removed from normalized land count after total is saved. Runtime roles/default roles and production populations differ. |
| CITY_SPECIAL/support | CITY_SPECIAL count vs land DIV6 gives large support bonuses; city-attack support has a distinct bombard-count ratio and operation exemption. These are different tests. |
| Carrier/missile/nuke | Nonoperation carriers require native carrier need; suicide/nuke/cruise preferences use literal +100/-50/+25; other AIR roles get +1000. Native nuclear legality remains separate. |
| Diplomats/trade/archaeologists | Direct need, population, capacity and property branches; large bonuses are explicit in §4. Messenger property +100 can stack with mission influence. Ordinary diplomat NEED is tested before CRITICAL. |
| Spaceship/project-related unit | Nonhuman AI city-production mode rejects spaceship parts in sanity because a player-level controller assigns them. The wrapper protects assigned parts. Raw fallback can restore an otherwise admitted part after sanity fails; ordinary sanity rejection is not a universal impossibility. Projects compete separately and can trigger victory overrides. |
| Recommended role | Recommendation selects the best duration-adjusted legal member of requested role; it is not an additive “recommended” bonus. Secondary role is not retried merely because the recommended primary later fails sanity. Actual queued UnitAI is the entry's default role. |
| Current production | Current item affects native legality/turns/counts and unit sanity bonuses. A separate top-half scan may continue **any unit candidate tag** matching the current type. This scan does not skip queue reinsertion. |
| Human automation, minor, barbarian, free/purchase | Human automation allows VP noncombat WorkRate!=0 ordinary units; minors skip guarded major-style blocks; barbarian GetWeight=1 but recommendation reads cache directly. Normal chooser free=false/purchase=false; free/purchase formulas are documented because the same scorer is shared, not because normal AI purchases the winner. |
| Direct/deterministic controllers | Wrapper protections, desired wonder/Engineer assignment and player space/Protocol assignment can avoid the common contest. Inside it, current/victory scan then top defense-process override precede weighted selection. |

Native ordinary admission uses `canTrain(unit,continueCurrent)` as one authoritative boolean. The existing [structured legality contract](#structured-native-legality-contract-548) records the full bounded gate surface: entry/civilization/class/cost/trait restrictions; technology and allowed-training overrides/upgrades; resource accounting; native supply/class-making limits; founder happiness/minimum city size and builder caps; city prerequisite buildings; air capacity; plot domain/coast/min-area/resource rules; victory/project/nuclear/religion/trade restrictions and Lua player/city vetoes. It is not safe to derive that live boolean from static prerequisites alone. This report preserves the native query boundary rather than substituting an approximate legality formula.

## 8. Initial flavor weight reconstruction

At an actual `CvCityStrategyAI::FlavorUpdate` callback, the four production caches are reset. Unit accumulation is:

```text
for f in native flavor-ID order:
    effective[f] = max(0, stored_signed_city_latest[f])
    if effective[f]==0: CONTINUE
    for each valid unit u:
        contribution[u,f] = unit_coefficient[u,f] * effective[f]
        cached_weight[u] += contribution[u,f]       # starts at 0 each rebuild
```

There is **no averaging, square root, percent divisor or normalization** here. Square-root compression happens later in sanity. Effective city inputs are nonnegative, but modded coefficients can be signed; the engine does not invent positivity for the total. Generic enumeration requires total>0. A zero cache can get an unweighted coefficient-sum fallback **only in RecommendUnit**, not ordinary admission; a negative cache gets no such fallback. Barbarian `GetWeight` returns 1; RecommendUnit directly accesses the native cache instead.

City flavor storage is signed and deltas must be reversible. Clamp only the final getter, not each producer contribution. Economic/military **city** flavor rows, city strategies and specialization influence city latest. Active **player** strategy rows are routed to non-city recipients and cannot simply be added again. Single-argument GS OFFENSE/EXPANSION reads separately return personality if no active GS, otherwise `max(0,personality+GS_flavorMod)`; the optional main-GS blending mode is false for these calls.

A specialization change and `UpdateFlavorsForNewCity` can change latest without rebuilding. The native cache and latest serialize separately. Therefore current active strategies or latest vectors do not prove the state that produced the consumed cache.

With current Task2U, reconstructing from `AIPlayerFlavorState`, `AICityFlavorState` and matching GameDB is **conditionally possible, not guaranteed**. These tables log sparse base/strategy/specialization state and transitions, not actual coefficient products or signed city vector. Replay must establish a valid initial baseline, native broadcast direction, actual per-city order, reset semantics, inherited active strategies and the cache's frozen cutoff. A player strategy can be marked active **before its city broadcast**; an event snapshot at that point is not proof that the new delta has already entered that particular cache. Late first observation, restored cache, or ambiguous reset/broadcast ordering can leave the exact vector unavailable.

`FlavorStateID` is the maximum relevant sparse event StateID frozen at actual rebuild completion, excluding direct GRAND_STRATEGY events from the player cutoff. It is not a content hash, full vector snapshot, turn number or proof of complete origins. Restored native cache has diagnostic state -1 until an observed rebuild; conflicting consumed states also produce -1. Compare a reconstructed ordinary sum to observed InitialWeight as a **checksum**, not proof of uniquely correct per-flavor decomposition. Current HEAD has no contribution table or COMPLETE/UNAVAILABLE reconstruction certification. Composite special seeds also need direct GS/skip/GetWeight addends and are not pure flavor sums. Compare the checksum only for source-established ordinary cache-derived seeds; the transient hasBase flag and seed origin are not persisted. GRAND_STRATEGY events are excluded from the cache cutoff and use a separate StateID axis from Decision/Event ObservationID. Thus that cutoff does not establish which direct GS was active at the exact scoring read, especially for multiple changes in one turn.

## 9. Duration reweighting

Native helper: `CityStrategyAIHelpers::ReweightByTurnsLeft(int iOriginalWeight,int iTurnsLeft)`. `CvCityStrategyAI::ReweightByDuration` applies it to each surviving candidate. RecommendUnit uses the same helper on role affinity before choosing its best unit.

```text
duration(W,T):
    # Both Define getters return float, not double:
    exponent_expression = base_float + T * per_turn_float
    exponent_double = double(exponent_expression)
    divisor_double = pow(double(T), exponent_double)
    return int(double(W) / divisor_double)           # truncate toward zero
```

With source defaults, idealized notation is `int(W / T^(0.15 + 0.015*T))`; exact source semantics retain the **float expression before double widening**. Python double constants alone can differ near integer boundaries. `T=1` gives divisor1; `W=0` remains0 on valid positive T. A positive sanity score can truncate to0; it stays in the final list. The helper does not clamp T or result and does not reject zero-weight entries.

The helper itself has **no zero/negative-turn guard**. T=0 at the usual positive exponent leads to a zero divisor/non-finite quotient and invalid/out-of-range conversion, not a documented “instant” score. Normal unit calls avoid this: the native estimator returns at least1, and processes use literal1. Do not silently coerce invalid telemetry to1 when checking a trace; mark the invalid input.

The unit estimate `CvCity::getProductionTurnsLeft(unit,0)` uses:

```text
N = getProductionNeeded(unit) * 100
S = getUnitProductionTimes100(unit) if first matching queued order is absent or index0 else0
R = getProductionPerTurnForUnitTimes100(unit)
O = getTotalOverflowProductionTimes100()              # because requested queue index iNum==0
L = max(0,N-S-R-O)
if R==0: return L+1
q = L DIV R
if q*R < L: q += 1
q += 1
return max(1,q)
```

All N/S/R/O are production hundredths. For positive R, this is `max(1,ceil(L/R)+1)`; it subtracts one turn's R **before** the division. R includes hypothetical unit-specific production modifiers and food-production rules. N includes native cost modifiers and any applicable investment. O includes native overflow/feature production through the total-overflow getter. A queued matching item behind the head does not contribute stored progress to this estimate. Zero rate returns the native `L+1`, not infinity. The explicit q algorithm above remains authoritative for any unusual rate; positive-rate ceil shorthand is not silently extended to negative R.

**Normal production:** raw seed → unit sanity → special early-expansion ×3 if applicable → duration → final competition. **Hurry:** raw seed → duration → purchase-context sanity → competition. Thus identical seed and turn count do not imply identical result across paths. Ordinary purchase/free helpers outside these city roots can use still other fixed inputs. Raw fallback uses original PRE weights, so its `FinalWeight` is not the duration image of a valid sanity result.

## 10. Final pool, cutoff and selection

The raw list is stable-sorted descending **before** sanity. Positive sanity survivors are appended in that order. Duration modifies scores in place, then a second stable sort preserves the earlier PRE order on ties. Consequently final ties need not follow original unit ID alone; earlier seeds/context insertion and category order matter. If POST is empty, restore sorted PRE after duration processing; if it contains zero entries, its nonempty size prevents fallback.

A sanity rejection is a return `<=0`, excluded before duration. A post-duration zero is a surviving candidate with zero draw weight. A PRE nonpositive cache candidate was never admitted. These are three different situations.

The top-half scan uses `cutoffHalf=best DIV 2`; `weight<cutoffHalf` stops it. First qualifying current unit of any tag, protected-continuable building, current project, or valid-victory project wins by native rank order. Projects require `GetVictoryPrereq()!=NO_VICTORY` **and** `game.isVictoryValid(prereq)`. Processes receive no inertia. With no scan winner, a top positive-DefenseValue process under VP wins deterministically. The usual wrapper protects buildings before this scan; do not infer ordinary buildings rely on unit-style half-score inertia.

If none of those decides:

```text
cutoff_weighted_draw(sorted FINAL, percent, seed):
    p = CLAMP(percent,0,100)
    if FINAL[0].weight==0:
        return FINAL[uniform_integer(0,size(FINAL),seed)]   # upper bound exclusive
    if p==0:
        return choose_by_weight(FINAL,seed)
    cutoff = FINAL[0].weight * p DIV 100
    eligible = [c for c in FINAL order if c.weight>=cutoff]
    return choose_by_weight(eligible,seed)

choose_by_weight(list,seed):
    total = sum(c.weight in source order)
    if total==0: return list[uniform_integer(0,size(list),seed)]
    r = native_integer_draw(0,total,seed)                    # WEIGHTED RANDOM DRAW
    for candidate in list order:
        r -= candidate.weight
        if r<0: return candidate
```

Given a uniform bounded integer draw, the intended proportional rule is `P(candidate)=weight / sum(eligible weights)`. Native range reduction is modulo a deterministic 32-bit value, specified below; this idealized probability does not assert perfect statistical uniformity for every modulus. The cutoff is inclusive. `p=100` includes all tied best candidates, not necessarily only one; `p=0` gives weighted-all, not uniform unless total0. Highest0 uses uniform before testing p==0. A one-candidate pool still goes through the seeded RNG path; it does not consume a second diagnostic draw.

`ChooseProduction` passes `CvSeeder::fromRaw(0x0e36d18b).mix(cityID)`. `CvGame::randCore` further mixes map random seed and game turn. The result is deterministic given the exact native seed context/list/weights, but it is a randomized weighted selection rule. This is not “always choose maximum,” nor an unseeded probability draw. RNG reproduction also needs native hash/mix/range arithmetic and exact ordering; current terms can report the actual draw without providing all replay context.

The complete bounded RNG arithmetic (source `CvRandom.h`, `CvGame::randCore`) is:

```text
# Every operation in hash32/mix_raw is UNSIGNED 32-BIT; wrap modulo 2^32.
# Shifts are logical, XOR is bitwise, inputs are converted to uint first.
hash32(x):
    state = x*747796405 + 2891336453
    word = ((state >> ((state >> 28)+4)) XOR state) * 277803737
    return (word >> 22) XOR word
mix_raw(v,w):
    return v XOR (w + 0x9e3779b9 + (v << 6) + (v >> 2))
extra = mix_raw(0x0e36d18b, hash32(cityID))
random32 = mix_raw(mix_raw(mapRandomSeed, hash32(gameTurn)), extra)
bounded_draw = random32 % limit                    # limit is totalWeight or list size
```

Seeder-to-seeder mixing uses the contained value directly, avoiding a second hash. This path derives a value from game state; it does **not** advance a mutable RNG stream. Repeated calls with identical map seed/turn/city/list have the same result. “WEIGHTED RANDOM DRAW” denotes this native pseudo-random selection, not an additional source of entropy. Unsigned wrapping here is defined and differs from the unguarded signed score overflow cases.

Current telemetry **PoolIndex** is the zero-based index in sorted FINAL, persisted only for a native draw-admitted candidate. It is not renumbered within eligible items, so indices can have gaps. Below-cutoff candidates and every candidate when no draw ran have -1. Uniform/highest0 and no-cutoff paths mark every source item admitted. **Selected=1** means the actual pre-application winner, including deterministic continuations/overrides. It can coexist with PoolIndex=-1 and can subsequently fail `pushOrder`.

Normal strategy winners call TRAIN/CONSTRUCT/CREATE/MAINTAIN with `bSave=false,bPop=true,bAppend=false`. `bPop` clears the entire queue and application rechecks legality without the ordinary enumeration's current-unit continuation context. The decision summary's `OrderOutcome` and observed queue head record queue application; selected winner identity alone does not. Exact sampling boundaries and the no-attempt `UNKNOWN`/`NONE` defaults are in the [current telemetry contract](../non-unit-production/telemetry.md#reusable-non-unit-and-application-coverage). Later completion and operation recruitment/assignment are separate facts.

## 11. Worked symbolic example

**ILLUSTRATIVE INPUT — not a VP default or a recorded decision.** Consider a legal ordinary nonunique LAND melee unit with positive supply need. All gates pass; it is not a settler/support/carrier/policy/move-after-purchase/civilian-effect unit. Assume:

- Flavor products `8*20 + 4*20 = 240`; all other products0. These flavor/coefficient values are invented.
- Two cities, normalized land count6, target8, era index1, no war, gift trait0, no current unit, no siege/occupation. Tiny-army condition `6<=2*2` is false.
- No special resource, investment, religious or promotion bonuses. Positive class production modifier10. This is best city for combat class, not domain; role is underrepresented; no land garrison. Completion-yield coefficient5. Optional role-balance option off.
- T=10 native turns. For this arithmetic demonstration use the established source-default duration coefficients; they are not invented runtime values.

Sanity has two tracks; adding directly to 240 would be wrong:

| Native order | Compressed F | Bonus B | Explanation |
|---|---:|---:|---|
| t005 | `int(sqrt(float(2400)))=48` | 0 | Flavor compression. |
| t022 | 48 | 60 | `(8-6)*max(1,1)*30=60`; no positive warValue multiplier. |
| t025 | 48 | 62 | `10 DIV 5=2` production-modifier bonus. |
| t036 | 48 | 112 | One best-city match `25*2=50`. |
| t038 | 48 | 312 | Underrepresented role `+200`. |
| t038 | 48 | 337 | No LAND garrison `+25`. |
| t041 | 48 | 342 | Positive completion-yield `5*1`. |
| t043 | 390 | — | B>=0; `48+342=390`; no occupation division; floor1 unchanged. |
| Duration | 195 | — | `int(390 / 10^(float(0.15f+10*0.015f)))=195`. |

Assume the final sorted competitors are building200, this unit195, process100; all invented final competitor scores. No current-item/victory/defense override applies. With cutoff90, threshold is `200*90 DIV100=180`. Building and unit enter; process does not. Eligible sum395, unit probability195/395. An **illustrative native draw** r=210 subtracts building200 to10, then unit195 to-185: the unit wins even though the building has the highest score. Its PoolIndex is1, Selected1. Queue acceptance still requires the later native application result.

This example enumerates every nonzero modifier for its stipulated inputs; all other branches are false/no-op. It makes no claim that 240 or any chosen runtime count is a VP default.

## 12. Worked real-source formula examples

These short native expressions are from the selected baseline; input numbers below are symbolic unless stated.

| Site | Native C++ expression | Mathematical form | Plain-English interpretation |
|---|---|---|---|
| t038 additive | `iBonus += 200;` | `B'=B+200` | Nonminor combat unit whose default role is in the underrepresented set gets exactly200, independently of flavor affinity. |
| t022 multiplier | `iValue *= iWarValue;` | `V'=V*H`, only if deficit after era>0, nonbarbarian, H>0 | War-domain pressure multiplies the already era-scaled force deficit, then its contribution is V×30. It does not multiply the whole seed or B. |
| t028 divisive | `(ownOther + own) * 2 / 3` (getter names abbreviated) | `R'=R+trunc0((ownOther+own)*2/3)` | A valid belief and DEFENSE/COUNTER membership add two-thirds of the combined own-land combat effects, truncating after multiplication. |
| t011 reject | `iNumLandUnits >= ...GetRecommendLandArmySize()` | `needsSupply ∧ LAND ∧ defaultRole≠EXPLORE ∧ L≥target ⇒ SR_UNITSUPPLY` | Reaching the recommended land count rejects the candidate regardless of how much flavor or war bonus it could receive. |
| t042 role | `iBonus += iBonusValueFromStrategy;` | `B'=B+100` | With AI_UNIT_PRODUCTION on, a mapped default role whose NEED strategy is active gets100. NEED precedes ENOUGH; ATTACK_SEA has no active enough rejection. |
| t043 final reject | `if (iBonus < 0) return SR_UNKNOWN;` | `B<0 ⇒ return0` | The compressed flavor seed cannot rescue a negative bonus accumulator. |
| Duration | `int(double(iOriginalWeight) / fWeightDivisor)` | `trunc0(W / pow(T,float(base+T*perTurn)))` | Time discounts the pre-duration score with a turn-dependent exponent, then discards the fractional score. |

The abbreviated t028 expression is mathematical naming of the exact getter sum shown in section 3, not a purported verbatim full native line. Recommendation itself has no “recommended +N” award: it duration-ranks legal role members and passes a unit type back to the request producer.

<a id="current-telemetry"></a>

## 13. Telemetry mapping — current Task2U

### Current schema and evidence boundaries

Authority is **Task2U HEAD `f816cee1961bc440d855ec188abad5650c183ba3`**, inspected in `AIUnitDecisionTrace.cpp/.h` and participating callers. The older six-table descriptions in historical audit material are superseded for this HEAD. There is **no current AIUnitFlavorContribution, AICityFlavorComponent, InitialWeightBreakdownStatus or EffectiveCityFlavorBreakdownStatus**. No fresh matching `stats.db` recording was supplied or run here; this section verifies emitter/schema source only.

All tables receive implicit `GameId,Turn` from the native logger. Current explicit columns are:

| Table | Explicit columns | What it proves / coverage |
|---|---|---|
| `AIProductionDecision` | ObservationID,DecisionID,Player,City,FlavorStateID,DecisionType,DecisionTrigger,SelectionMode,WinnerKindName,WinnerObjectType,ProductionBeforeObjectType,ProductionAfterObjectType,OrderOutcome,ProposedAction | DIRECTLY OBSERVED finalized root, mode, winner and submitted/application outcome. ChooseHurry is nomination. IDs are game/run scoped. |
| `AIProductionCandidate` | DecisionID,Player,City,BuildableKindName,ObjectType,InitialWeight,SanityWeight,FinalWeight,EstimatedTurnsLeft,PoolIndex,Selected,Reason | DIRECTLY OBSERVED retained candidate stage boundaries and final list representation; exclusions and fallback require interpretation below. Player/City are names, not stable numeric IDs here. |
| `AIProductionTerm` | DecisionID,Sequence,Player,City,BuildableKindName,ObjectType,BeforeValue,Operand,AfterValue,Step,Target,VariableName,Operation,Reason,ParentObjectType | DIRECTLY OBSERVED selected changed accumulator arithmetic and recommendation/selection evidence; PARTIALLY RECONSTRUCTIBLE deeper formulas/predicates. No persisted numeric site ID. |
| `AIProductionFilter` | DecisionID,Player,City,BuildableKindName,ObjectType,Rule | DIRECTLY OBSERVED only when FILTERS option enabled; records instrumented hard filter, not all failed canTrain/zero-cache admission cases. |
| `AIPlayerFlavorState` | StateID,PlayerID,EventType,Subject,Value | DIRECTLY OBSERVED sparse base/strategy/GS events; PARTIALLY RECONSTRUCTIBLE exact city-vector origin. |
| `AICityFlavorState` | StateID,PlayerID,CityID,EventType,Subject,Value | DIRECTLY OBSERVED sparse city strategy/specialization events; not a direct signed-vector dump. |
| `AIProductionEvent` | ObservationID,DecisionID,Player,City,EventType,BuildableKindName,ObjectType,Currency,Result | DIRECTLY OBSERVED semantic production/purchase/investment/completion outcomes, within instrumented action paths. No durable queue lineage. |

The master diagnostic option defaults0; subordinate defaults majors-only1, filters0, terms1, flavors1. Native logger enablement is separately necessary. Scope roots are ChooseProduction/ChooseHurry; unscoped helper calls do not become autonomous detailed decisions. Optionality, sparse retention and old-schema databases must be checked before explaining missing rows.

### Retention and stage semantics

A normal survivor's `SanityWeight` is the actual **pre-duration input** captured by Duration, and `FinalWeight` is the final competition score; for special early-expansion candidates SanityWeight therefore includes the wrapper's post-sanity ×3. InitialWeight preserves raw cache/composite seed. EstimatedTurnsLeft is captured native turns, not detailed N/S/R/O. Normal duration changes are represented by these columns, **not a separate normal duration Term** at this HEAD.

Hard rejection hooks call `Reject(rule,false)`: pending arithmetic is discarded, the shell has no score, and it is pruned unless later pooled/selected. Optional Filter retains the rule. The `B<0` final rejection calls `Reject(...,true,B)` and is retained with SanityWeight=SR_UNKNOWN=0, FinalWeight0 and a rejection term. Thus current telemetry deliberately does **not** retain every unit's pre-filter arithmetic merely because it was evaluated. Input<1/null entry returns have no corresponding detailed filter hook; ordinary positive/native admission normally avoids them.

When raw fallback restores PRE, the POST_FALLBACK observer records FinalWeight=raw, **SanityWeight=-1**, Reason=`RAW_FALLBACK`, final-list index and original turns. That -1 is a diagnostic sentinel; do not read it as a measured SR_IMPOSSIBLE result. Earlier rejected arithmetic may already have been discarded. Positive FinalWeight alone cannot prove normal sanity survival, especially across Hurry/fallback paths.

Hurry applies Duration before sanity; its changed duration boundary can be a Term, and later POST sets stage summaries. Interpret DecisionType before replaying stage columns. A league-process unit proxy uses fixed1500 and capital sanity to inform its **parent process**; its causal terms have ParentObjectType and do not create a competing unit Candidate. Recommendation records have BuildableKindName=`ROLE_RECOMMENDATION`, not ordinary candidate identity.

ObservationID orders immediate Event emission and finalized Decision emission, not selector entry. A linked push result can appear before its summary; DecisionID is correlation, not chronology. Filter/term/state rows have their own semantics, not ObservationID. No-game-change periods, disabled logging or suppressed empty roots can omit rows. Completion events intentionally use DecisionID0 and do not link back across turns to an originating queue choice.

### Task1U IDs to current `Step`

The formula catalog IDs survive in diagnostic call labels but `WriteTerm(int /*site*/)` **discards numeric site IDs**. `Sequence` orders retained executed terms (gaps are possible); Step maps to a family. Multiple different +100 sites in the same family can be indistinguishable from numeric rows alone. t042 NEED arithmetic adds the exact strategy name in Reason; most other branches lack that identifying predicate.

| IDs | Current Step labels | Observable arithmetic scope |
|---|---|---|
| t001–004 | FLAVOR_CACHE, CACHED_WEIGHT, ROLE_RECOMMENDATION, RECOMMEND_DURATION | Names exist in mapping; this does not assert rows for all four. InitialWeight observes seed; t004 recommendation duration/best marker is emitted, best marker Step=`ROLE_RECOMMENDED`. Cache products are absent. |
| t005 | Empty mapping / no current root term | Compression RECONSTRUCTIBLE from positive input with native numeric semantics; not directly emitted. |
| t006–010 | PURCHASE_AND_CITY, CITY_MATURITY, MAINTENANCE, PLACEMENT, COUNTS | Changed B maintenance only; hard gates optional Filter, counts not logged as terms. |
| t011–015 | FORCE_LIMIT, MINOR_FORCE, LANDMASS, RESOURCE_REQUIRED, RESOURCE_SURPLUS | Changed B additions retained when candidate retained; cap/resource gates via optional Filter; exact live inputs generally absent. |
| t016–020 | SPECIAL_ROLE, CITY_SUPPORT, SUICIDE_NUKE, PURCHASE_SURPLUS, EXPLORATION_CARRIER | Changed B only; role counts, affordability/need input calculations not fully observed. |
| t021–025 | NAVAL_DEFICIT, LAND_FORCE_DEFICIT, AIR_BALANCE, ANTI_AIR, CONQUEST | Final B addends observable; V, warValue, air-need producer arithmetic not independently logged. |
| t026–030 | DIPLOMAT, SPACESHIP, RELIGION, TRADE, TRAIT | B mutations observable; inner influence/religion calculations and exact repeated trait sites only partial. |
| t031–034 | SETTLER, ARCHAEOLOGIST, WORKBOAT, WORKER | E×23 or workboat aggregate observed; expansion/path/count producers not observed; repeated archaeologist additions ambiguous without runtime inputs. |
| t035–038 | WAR_PRESSURE, BEST_CITY, PROMOTION, OPERATION_ROLE | Changed B observable; internal promotion loop/producer criteria absent. |
| t039–043 | DOMAIN_COUNTS, CONTINUATION, COMPLETION_FREE, ROLE_BALANCE, FINAL | Changed B/F observable; t042 exact NEED in Reason; negative-B rejection retained; final floor not separately emitted. |
| Shared stages | DURATION_REWEIGHTING (changed Hurry boundary), WEIGHTED_SELECTION_DRAW, UNIFORM_SELECTION_DRAW; continuation/override labels | Actual draw encoded in Reason (`draw`, `total_weight` or `pool_size`); non-arithmetic numeric placeholders0 are not arithmetic operands. PoolIndex gives current eligible source indices. |

`Arithmetic` accepts changed mutations only for native **iBonus/iFlavorWeight**. It does not directly emit changes to expansion, influence, religiousBonus, deficit, warValue, AA need, counts or promotionBonus. A recorded `Operand` often is an **already computed aggregate addend**. Showing that ADD exactly is valid; claiming to derive its input from logged game state is generally not.

### What a stats.db explainer can reconstruct

| Stage | Classification | Exact scope |
|---|---|---|
| Invocation/root/winner/queue result | DIRECTLY OBSERVED | Logged trigger/mode/order outcome and event chronology within source coverage. Wrapper direct bypasses may lack roots. |
| Ordinary initial scalar | DIRECTLY OBSERVED | Candidate InitialWeight. Origin products only PARTIALLY RECONSTRUCTIBLE by sparse replay + matching DB. |
| Request/recommendation | PARTIALLY RECONSTRUCTIBLE | Role-duration records/best marker where enabled; full failed role membership/native legality and all demand state absent. |
| Compression | RECONSTRUCTIBLE when actual scorer input is known | Normal production uses InitialWeight. Hurry uses the already duration-discounted seed; changed Hurry Duration term (if enabled), or exact duration inputs, is required. Proxy uses fixed1500. Flag invalid overflow/toolchain cases. |
| Surviving B/F arithmetic | DIRECTLY OBSERVED with TERMS enabled | Retained changed operations, including below-cutoff scored candidates; validate before/after per candidate/target. Hard-reject chains can be erased even if fallback later retains that candidate. No-op absence is not false-branch proof. |
| Branch predicates and internal addend producers | PARTIALLY RECONSTRUCTIBLE / NOT OBSERVED | Some Reason/Step/Filter rules; no complete read-time input snapshot. |
| Hard exclusions | DIRECTLY OBSERVED when optional Filter exists | Not every admission failure; discarded pending terms cannot be recovered. |
| Normal duration | RECONSTRUCTIBLE with DIRECT boundaries | SanityWeight, FinalWeight and T; raw fallback and special wrapper multiplier need separate interpretation. |
| Final list/cutoff/pool | DIRECTLY OBSERVED / RECONSTRUCTIBLE | Final rows/order via PoolIndex for eligible items; below-cutoff full ordering/ties not fully persisted. Recompute cutoff requires effective handicap; eligible flags alone may not uniquely determine p. |
| Actual weighted/uniform result | DIRECTLY OBSERVED | Selected, mode and optional draw Reason; full independent RNG replay NOT OBSERVED. |
| Completion/army fulfillment | NOT OBSERVED as causal linkage | Completion event may exist, but no persisted completion-to-original-decision join or army-slot assignment proof. |

## 14. Python reproduction assessment

### A. Trace-based decision explainer

`explain_decision(stats_db,decision_id)` is feasible now **as an explanation of the retained evidence**, provided it detects current schema/options and uses `(GameId,DecisionID)` plus recording identity. It can show raw/Sanity/Final scalars, turns, selected kind/type, eligible indices, mode, filter reasons when enabled, exact retained ADD/SUBTRACT/DIVIDE/ASSIGN chains when TERMS is enabled, sparse strategy context and queue outcome/events. It can verify recorded arithmetic without rerunning branch tests, derive the compressed seed when the actual scorer input is known (Hurry requires its pre-sanity duration boundary), and check duration using the correct floating semantics/loaded coefficients when available.

It must label missing inputs and ambiguity. For example, “LAND_FORCE_DEFICIT adds600” is directly supported; “because target exceeded actual land count by2 during a specific war multiplier” needs unlogged inputs. The site integer is absent, family Steps can collide, no-op terms are suppressed, hard-rejected chains may be discarded, and filter logging defaults off. Trace terms are not an independently reproducible input state. Sparse flavor replay can be attempted with explicit confidence and checksum limits, not displayed as guaranteed decomposition. Raw fallback and all-zero uniform behavior require explicit handling. A winner is not an application result.

No fresh final-schema DB was examined here, so practical parser acceptance and an end-to-end explainer test remain future work. No Python implementation is included in this task.

### B. Independent scorer

`score_unit(game_state,city,unit)` is symbolically specified here at the scorer boundary. Exact independent reproduction additionally needs every consumed value **at the same native read time**, cache generation, gates and numeric behavior. Reproducing the entire city winner also needs other-category final scores, ordering, current-production/override state and RNG context.

| Input family | Static GameDB | Runtime / existing civ5-live | Task2U | Remaining requirement |
|---|---|---|---|---|
| Coefficients, unit fields, role membership, promotions/beliefs/strategies | Matching loaded DB supplies rows | Native GameInfo can identify loaded rows; no helper contract assumed beyond established tools | Object names and sparse strategy state | Exact DB/mod/load identity; effective active aggregation |
| City signed latest/cache generation | No | Native internal cache/vector reads would be needed; existing public/native Lua helpers are not established here as exposing all internals | Initial scalar + cutoff; sparse events | Full faithful replay or exact native cache inputs, especially load/late observation |
| Trainability/purchase legality | Prerequisites only | Reliable native queries answer live legality; use established live helpers where present | Optional selected hard-filter rules only | Read-time native results/Lua vetoes; static prerequisite reconstruction insufficient |
| Counts/recommended targets/war/finance/resources | Rules/config only | Basic city/unit/resource facts may be queried live; this audit establishes no comprehensive Lua/export for all cached AI getters | Most consumed values not logged | Exact include-production/default-role arguments, cached target/count ages and bankruptcy inputs |
| Settlement/trade/tactical/reachability | Rules/static map references only | Independent cached planners/pathfinder interfaces required; unverified deep helper access | Aggregate addends/sparse context at most | Exact settlement best plot/reference, last trade ranking, native safe paths/zones |
| Trait/policy/religion and best-city/diversity | Effect rows | Active effective aggregation and cache IDs needed | Some resulting B addends | Runtime validity/classification and producer cache states |
| Turns/cost/rate/progress/overflow | Cost/config rows | Native turns query preferred; N/S/R/O and unit modifiers for independent estimate | T directly; no N/S/R/O | Native cost/food/overflow/investment specifics and read time |
| Rejection/addend arithmetic | This specification | Input contract above | Terms give observed aggregate result, not independent inputs | Native int/truncation/float32→double behavior and overflow boundaries |
| Shared final competition/draw | Handicap cutoff | Native list/order/current/override and RNG context needed | Final scores, eligible indices, winner, optional draw | Non-unit exact scorer inputs and full stable order/seed replay |

There is **no currently established single exported game-state object** containing these inputs. Some native AI/cache APIs have no established civ5-live/Lua exposure in the consulted knowledge; “could be queried with custom code” is not an available helper. This task performed no live tool discovery or experimental bridge calls, so it does not claim those APIs are impossible to expose. The blockers are absent/ambiguous exact inputs and replay context, not missing algebra. An observed term-replay explainer is feasible; an exact general independent scorer from current stats.db plus static DB alone is not.

## 15. Source map

Paths below are relative to `baseline/vox-populi/5.4.8/`, commit `7307aef…`, unless explicitly marked Task2U. Symbols are the authority; old line numbers/appendix claims are navigation history.

| Evidence | File / symbols | Scope |
|---|---|---|
| VERIFIED_IN_SOURCE | `CvGameCoreDLL_Expansion2/CvCityAI.cpp::AI_chooseProduction` | Wrapper protection and direct wonder assignment. |
| VERIFIED_IN_SOURCE | `CvCityStrategyAI.cpp::{ChooseProduction,ChooseHurry,FlavorUpdate,ReweightByDuration}`; `CityStrategyAIHelpers::ReweightByTurnsLeft` | Candidate/order/seed/sanity interface/duration/fallback/continuation/selection. |
| VERIFIED_IN_SOURCE | `CvUnitProductionAI.cpp::{Reset,AddFlavorWeights,GetWeight,RecommendUnit,CheckUnitBuildSanity,Serialize}` | Unit formulas t001–t043, recommendation, direct cache read and state. |
| VERIFIED_IN_SOURCE | `CvGameCoreUtils.h::sqrti`, `CvDefines.h` ring macros, `CvCityStrategyAI.h::ProductionSkipReason` | Float root, placement limits, rejection sentinel0 vs negatives. |
| VERIFIED_IN_SOURCE | `CvCity.cpp::{GetUnitForOperation,canTrain,getProductionTurnsLeft,getProductionPerTurnForUnitTimes100,pushOrder}` | Requests/native legality/estimates and application boundary. |
| VERIFIED_IN_SOURCE | `CvMilitaryAI.cpp::{GetUnitTypeForArmy,SetRecommendedArmyNavySize}`; immediate getters; `CvPlayerAI::PeekAtNextUnitToBuildForOperationSlot` | Bounded request/target interfaces; larger lifecycle reused from canonical operation audit. |
| VERIFIED_IN_SOURCE | `CvGameCoreDLLUtil/include/CvWeightedVector.h::{StableSortItems,ChooseAbovePercentThreshold,ChooseByWeight,ChooseAtRandom}`; `CvGame::{randCore,randRangeExclusive}` and `CvRandom.h::{hash32,CvSeeder}` | Stable order, cutoff, weighted/uniform native seeded choice. |
| VERIFIED_IN_SOURCE | `CvFlavorManager.cpp` recipient/manager methods; `CvGrandStrategyAI::GetPersonalityAndGrandStrategy` | City/player routing and direct GS reads; maintained flavor contracts reused. |
| VERIFIED_IN_SOURCE | `CvUnitClasses.cpp::CvUnitEntry::CacheResults`; promotion/belief/strategy loaders | Actual DB column/table origins, not guessed names. |
| VERIFIED_IN_SOURCE (reused bounded producer contracts) | `CvPlayer` best-city/diversity/resources/settlement/supply/bankruptcy; Treasury, TradeAI, TacticalAnalysisMap; [manager owner](../strategies/managers.md#task-1u-b-producer-contracts-on-548) | Origin/lifetime of immediate consumed values; no re-audit of entire independent optimizers. |
| VERIFIED_IN_SOURCE | `CvGlobals.cpp` GD initialization/cache; CP Defines/Difficulty/NewCustomModOptions and VP CustomModOptionChanges/AI SQL | Defaults/intended configuration and row provenance. |
| VERIFIED_IN_SOURCE — Task2U only | `scratch/task-2u-vp548/CvGameCoreDLL_Expansion2/AIUnitDecisionTrace.cpp/.h`; traced CityStrategy/UnitProduction/FlavorManager/strategy callers and `CvWeightedVector.h`, HEAD `f816cee…` | Current seven schemas, term retention, state cutoffs, filters, selection/action observations. Not baseline gameplay source. |
| VERIFIED_IN_DB | Identified read-only reference gameplay snapshot, hash in status | Queried Defines/options/cutoff/schema/counts only; not loaded-profile certification. |
| INFERRED / illustrative | §11 invented runtime values; §14 future tool feasibility | Arithmetic demonstration and engineering assessment, not runtime findings. |

## 16. Uncertainties

1. **Effective loaded profile:** no certified 5.4.8 GameDB/mod manifest/options/handicap/build identity or matching final-schema stats.db was supplied. Source defaults and the separately identified reference DB cannot fill that gap. Recovered UPAI enabled-profile/package validity is not established.
2. **Runtime evidence:** this task is source/DB/documentation only. No actual game, DLL build, AI/autoplay run or final telemetry recording was tested. Previous historical runtime statements retain their original schema/build limits.
3. **Numeric boundaries:** the root converts through float; duration evaluates a float expression then double pow/division. Exact last-bit library/compiler behavior near truncation thresholds needs a matching native reference if bit-for-bit Python reproduction is required. Signed overflow and invalid duration inputs have no safe invented mathematical continuation.
4. **Sparse flavor provenance:** exact per-city vector reconstruction is conditional on a complete ordered baseline/transition/rebuild story and matching DB. Late observation, strategy-before-broadcast timing, save/load and missing component/product rows prevent universal guarantees. InitialWeight checksum equality is not proof of unique origin.
5. **Branch observability:** current Steps are grouped and numeric site IDs are dropped; intermediate producer arithmetic/predicates are mostly absent. Rejected pending chains are discarded, filters optional. Exact logged arithmetic does not establish why an unlogged branch was false.
6. **Army special gate intent:** source clearly subjects army candidates to the operation-slot/muster gate and operation sanity context. Why this was intended, and its live incidence, remain unresolved; no fix is proposed here.
7. **Independent runtime inputs:** settlement/trade/tactical/pathfinding, treasury/supply/effective rules and other AI caches are identified producer interfaces, not fully reproduced optimizers or a proven complete live export. Current civ5-live access to every internal getter was not established in this audit.
8. **Selection versus application/fulfillment:** winner telemetry cannot certify queue insertion, later completion or a promised operation slot. Complete historical queue/assignment lineage is absent; no unsupported causal join is proposed.
9. **Non-unit arithmetic:** only admission/output/override interfaces needed for shared competition are covered. A unit scorer/explainer can use observed competitor final scores; independently reproducing all city alternatives would require their own detailed scoring specifications.

The inherited material below preserves prior source scope, stable term anchors and historical investigation context. Its old telemetry “current/final” wording refers to its recorded earlier Task2U snapshots; **sections 8 and 13 above govern current telemetry**.

---

## Historical appendix — inherited unit audit and Task1U provenance


### Inherited introduction: Unit production and recommendation

Current end-to-end owner: [City Production AI](../city-production.md). This specialist owner retains the detailed Task 1U/1U-B term, producer-interface and legality contracts. Its historical logging-gap/proposed-Task-2U descriptions do not describe final instrumentation; use [the canonical telemetry contract](../city-production.md#14-instrumentation-semantics).

Knowledge status: Maintained reference

Original audit baseline: `legacy-vp526` — VP 5.2.6 release family; release anchor `54dee87c630406f9c36f25bbb03d7562351ede51`; per-audit checkout/worktree and later revision limits remain qualified below.

Last source verification: `audit-20261029-task1u-b` / `src-20261029-vp-548` for the added Task 1U-B sections and explicitly revalidated unit records; earlier recovered and c285a18 sections retain their stated historical scope.

Applicability / known version limits: VP 5.4.8 for the bounded Task 1U-B contracts; earlier sections retain original recovered/c285a18 scope unless explicitly revalidated. UPAI and effective data separately qualified. See [source identities](../source-snapshots.md).

### Decision or contract question

Why is a particular unit recommended, scored and ultimately trained?

The recovered reference distinguishes cached unit weights, role recommendations and sanity scoring from the final shared city selector. Operation demand, flavor propagation and queue application have linked owners; this document owns unit-specific candidate and score behavior.

### Reference synthesis

The unit base weight is described as an accumulation of object flavor coefficients multiplied by effective city/latest flavor reads. This cache is a preference input, not the final choice. `RecommendUnit` filters for a requested UnitAI, can fall back to an unweighted flavor sum when the cached weight is zero, applies its own turns-left weighting and returns the top recommendation. Generic city candidates instead enter shared competition after trainability/automation checks and positive cached weight.

`CheckUnitBuildSanity` is a separate shared path: the recovered descriptions include the integer-root conversion `sqrti(10 * iFlavorWeight)`, hard rejection codes and direct situational valuation. Operation, purchase and free-unit parameters materially change its context. These reports do not enumerate every term. Preserve that limitation when filling the normalized score schema.

A recommendation is not a queue decision. City sanity, duration, continuation, fallback and thresholded selection can still change the outcome. Completion and operation assignment must be traced separately from selection.

Canonical related owners: [Operation and army demand reaching unit production](operation-demand.md), [City production selection](../production/city-selection.md), [Flavor production, propagation and consumption](../infrastructure/flavors.md), [Production queues and creation](../../mechanics/production/queue-and-creation.md), [Role strategies and the VP+UPAI profile](role-strategies.md).

Mechanical findings below retain the recovered audit baseline, not verification against an unselected current target. Original source-verification labels are inherited at this document level; `INFERRED`, `GUIDE_PATTERN`, `REPORTED_DB_SNAPSHOT`, risks and unresolved questions retain their narrower evidence strength. Reported fixes describe recovered local revisions, not work performed by this migration.

### Trigger and ownership

- City founding/init path: `CvCity::init(...)` calls `AI_chooseProduction(false, false)` for non-human AI city production after `AI_init()` (`CvGameCoreDLL_Expansion2/CvCity.cpp`).
- Normal production-turn path: `CvCity::doProduction(bool bAllowNoProduction)` calls `AI_chooseProduction(false, false)` when city production is AI-controlled or automated and the city has no production, is maintaining a process, or `AI_isChooseProductionDirty()` is true (`CvGameCoreDLL_Expansion2/CvCity.cpp`).
- Queue cleanup/finish path: `CvCity::doCheckProduction(...)` can call `chooseProduction()` for human-controlled cities that need a choice, updates obsolete queued units to available upgrades, and returns into the `CvCity::doProduction(...)` path where AI-controlled cities may call `AI_chooseProduction(...)` if needed (`CvGameCoreDLL_Expansion2/CvCity.cpp`).
- Automation path: `CvCity::setProductionAutomated(...)` calls `AI_chooseProduction(...)` if automation leaves the city without production (`CvGameCoreDLL_Expansion2/CvCity.cpp`).
- Specialization path: `CvCityStrategyAI::SetSpecialization(...)` marks production dirty; `CvCitySpecializationAI::DoTurn()` can mark cities dirty under siege and can interrupt building production with `AI_chooseProduction(m_bInterruptWonders, m_bInterruptBuildings)` (`CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`, `CvGameCoreDLL_Expansion2/CvCitySpecializationAI.cpp`).

`CvCityAI::AI_chooseProduction(bool bInterruptWonders, bool bInterruptBuildings)` first preserves spaceship-part production, avoids interrupting buildings/wonders unless allowed, optionally starts the desired wonder when an engineer is available, and otherwise calls `m_pCityStrategyAI->ChooseProduction(NO_BUILDING, NO_UNIT, bInterruptBuildings, bInterruptWonders)` (`CvGameCoreDLL_Expansion2/CvCityAI.cpp`).

Decision role: `CvUnitProductionAI` scores trainable unit types and recommends a highest-weight unit for requested `UnitAITypes`. Normal city production selection is still owned by `CvCityStrategyAI::ChooseProduction`, where unit candidates compete with buildings, projects, and processes.

- AI unit production is one branch of the shared city production selector, not a standalone final queue decision. `CvCityStrategyAI::ChooseProduction(BuildingTypes, UnitTypes, bool, bool)` in `CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp` mixes unit candidates with buildings, projects, and processes in `CvWeightedVector<CvCityBuildable>`. Unit candidates enter as three `CityBuildableType` values from `CvGameCoreDLL_Expansion2/CvCityStrategyAI.h`: `CITY_BUILDABLE_UNIT`, `CITY_BUILDABLE_UNIT_FOR_OPERATION`, and `CITY_BUILDABLE_UNIT_FOR_ARMY`.

- final normal queue ownership is `CvCityStrategyAI::ChooseProduction(...)`; immediate city entry is `CvCityAI::AI_chooseProduction(bool bInterruptWonders, bool bInterruptBuildings)` in `CvGameCoreDLL_Expansion2/CvCityAI.cpp`; unit base-weight and sanity helper ownership is `CvUnitProductionAI` in `CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`; operation-slot demand is exposed through `CvCity::GetUnitForOperation()` in `CvGameCoreDLL_Expansion2/CvCity.cpp` and `CvPlayerAI::PeekAtNextUnitToBuildForOperationSlot(CvCity*, bool&)` in `CvGameCoreDLL_Expansion2/CvPlayerAI.cpp`; army-fill demand is exposed through `CvMilitaryAI::GetUnitTypeForArmy(CvCity*)` in `CvGameCoreDLL_Expansion2/CvMilitaryAI.cpp`.

- `CvCity::doProduction(bool bAllowNoProduction)` in `CvGameCoreDLL_Expansion2/CvCity.cpp` calls `AI_chooseProduction(false, false)` for AI-controlled or automated production when the city has no production, is maintaining a process, or `CvCityAI::AI_isChooseProductionDirty()` is true. `CvCityAI::AI_chooseProduction(...)` normally delegates to `CvCityStrategyAI::ChooseProduction(NO_BUILDING, NO_UNIT, bInterruptBuildings, bInterruptWonders)` after preserving spaceship parts/current buildings/wonders and checking its narrow desired-wonder engineer path. `docs-ai/atlas/01-turn-lifecycle.md` is consistent with audited source: `CvEconomicAI::DoTurn()`, `CvMilitaryAI::DoTurn()`, `CvReligionAI::DoTurn()`, `CvCitySpecializationAI::DoTurn()`, threat/danger updates, and city-local `CvCityStrategyAI::DoTurn()` run before normal city production.

### Candidates and gates

`CvCityStrategyAI::ChooseProduction(...)` resets `m_Buildables` and `m_BuildablesPrecheck`, then adds unit candidates before buildings/projects/processes (`CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`).

Operation unit candidates:
- `CvCity::GetUnitForOperation()` peeks at `CvPlayerAI::PeekAtNextUnitToBuildForOperationSlot(...)`, verifies the operation and army, checks city access to the operation muster landmass/ocean, reads the formation slot's primary and secondary `UnitAITypes`, and calls `CvUnitProductionAI::RecommendUnit(...)` (`CvGameCoreDLL_Expansion2/CvCity.cpp`).
- If a unit is found, `ChooseProduction(...)` adds `CITY_BUILDABLE_UNIT_FOR_OPERATION` with base `AI_CITYSTRATEGY_OPERATION_UNIT_BASE_WEIGHT`, offense flavor from `CvGrandStrategyAI::GetPersonalityAndGrandStrategy(FLAVOR_OFFENSE)`, skipped-operation count from `CvMilitaryAI`, and the unit's flavor weight (`CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`).

Army-fill candidates:
- `CvMilitaryAI::GetUnitTypeForArmy(CvCity* pCity)` scans army open slots, tries primary then secondary slot `UnitAITypes` through `CvUnitProductionAI::RecommendUnit(...)`, and prefers an army with fewer open slots (`CvGameCoreDLL_Expansion2/CvMilitaryAI.cpp`).
- `ChooseProduction(...)` adds this as `CITY_BUILDABLE_UNIT_FOR_ARMY` with `AI_CITYSTRATEGY_ARMY_UNIT_BASE_WEIGHT` plus offense flavor multiplier (`CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`).

Generic unit candidates:
- `ChooseProduction(...)` loops `GC.GetGameUnits()->GetNumUnits()`.
- It requires `m_pCity->canTrain(unit, continue-current-production)`.
- Human automated cities skip most units; under `MOD_BALANCE_VP`, they may build noncombat units with a work rate.
- The candidate type is `CITY_BUILDABLE_UNIT`, with turns from `getProductionTurnsLeft(unit, 0)` and initial weight from `CvUnitProductionAI::GetWeight(unit)`.
- Only positive-weight candidates enter `m_BuildablesPrecheck`.

`CvUnitProductionAI::RecommendUnit(UnitAITypes eUnitAIType, bool bAllowStrategicResource)` is a helper for operation/army and other purchase/religion/policy callers. It loops all units, requires `CvUnitEntry::GetUnitAIType(eUnitAIType)`, optionally rejects units with a strategic resource type, requires `CvCity::canTrain(...)`, falls back to sum of unit flavors if the cached unit weight is zero, reweights by turns left, stable-sorts, logs, and returns the top unit only (`CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`).

The production code uses both combat/domain fields and `UnitAITypes`:
- Combat classification: `GetCombat() > 0 || GetRangedCombat() > 0`.
- Supply need: combat or ranged combat and not `IsNoSupply()`.
- Domain classification: `GetDomainType()` branches for `DOMAIN_LAND`, `DOMAIN_SEA`, and `DOMAIN_AIR`.
- Default role: `CvUnitEntry::GetDefaultUnitAIType()` is passed to `pushOrder(ORDER_TRAIN, eUnitType, eUnitAI, ...)`.
- Multi-role eligibility: `CvUnitEntry::GetUnitAIType(eUnitAIType)` is used by `RecommendUnit(...)` and religion combat-bonus checks.

Important default `UnitAITypes` observed directly in production scoring include `UNITAI_EXPLORE`, `UNITAI_CITY_SPECIAL`, `UNITAI_CITY_BOMBARD`, `UNITAI_CARRIER_SEA`, `UNITAI_ATTACK_AIR`, `UNITAI_DEFENSE_AIR`, `UNITAI_MESSENGER`, `UNITAI_SETTLE`, `UNITAI_ARCHAEOLOGIST`, `UNITAI_WORKER_SEA`, `UNITAI_WORKER`, `UNITAI_GENERAL`, `UNITAI_ADMIRAL`, `UNITAI_ATTACK`, `UNITAI_DEFENSE`, `UNITAI_COUNTER`, `UNITAI_RANGED`, `UNITAI_SKIRMISHER`, `UNITAI_FAST_ATTACK`, `UNITAI_ATTACK_SEA`, `UNITAI_ASSAULT_SEA`, and `UNITAI_SUBMARINE` (`CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`).

- `CvPlayerAI::PeekAtNextUnitToBuildForOperationSlot` finds the next needed operation slot for a city; `CvCity::GetUnitForOperation` reads primary/secondary `UnitAITypes` from `CvArmyAI::GetSlotInfo` and calls `CvUnitProductionAI::RecommendUnit`.

- Operation units: `CvCityStrategyAI::ChooseProduction(...)` calls `CvCity::GetUnitForOperation()` first. `CvCity::GetUnitForOperation()` calls `CvPlayerAI::PeekAtNextUnitToBuildForOperationSlot(...)`, requires a valid operation slot and same muster city, checks `CvAIOperation::GetMusterPlot()` landmass/ocean access with `CvCity::HasAccessToLandmassOrOcean(...)`, reads `CvArmyAI::GetSlotInfo(...)`, and calls `CvUnitProductionAI::RecommendUnit(...)` for the slot's primary `UnitAITypes` and then secondary `UnitAITypes`. If a unit is found, `ChooseProduction(...)` pushes `CITY_BUILDABLE_UNIT_FOR_OPERATION` with `AI_CITYSTRATEGY_OPERATION_UNIT_BASE_WEIGHT`, `CvGrandStrategyAI::GetPersonalityAndGrandStrategy(FLAVOR_OFFENSE)`, `CvMilitaryAI::GetNumberOfTimesOpsBuildSkippedOver()`, `AI_CITYSTRATEGY_OPERATION_UNIT_FLAVOR_MULTIPLIER`, and `CvUnitProductionAI::GetWeight(UnitTypes)`. It then bumps skipped-operation pressure with `CvMilitaryAI::BumpNumberOfTimesOpsBuildSkippedOver()`.

- Army-fill units: `CvCityStrategyAI::ChooseProduction(...)` next calls `CvMilitaryAI::GetUnitTypeForArmy(CvCity*)`. That function scans player `CvArmyAI` objects, reads required open slots with `CvArmyAI::GetOpenSlots(true)`, reads `CvFormationSlotEntry` role fields through `CvArmyAI::GetSlotInfo(...)`, asks `CvUnitProductionAI::RecommendUnit(...)` for primary then secondary `UnitAITypes`, and prefers a unit from the army with the fewest open slots. If found, `ChooseProduction(...)` pushes `CITY_BUILDABLE_UNIT_FOR_ARMY` with `AI_CITYSTRATEGY_ARMY_UNIT_BASE_WEIGHT` plus `FLAVOR_OFFENSE * AI_CITYSTRATEGY_OPERATION_UNIT_FLAVOR_MULTIPLIER`.

- Generic unit candidates: `CvCityStrategyAI::ChooseProduction(...)` loops `GC.GetGameUnits()->GetNumUnits()`, skips `eIgnoreUnit`, requires `CvCity::canTrain(UnitTypes, bContinueCurrentProduction)`, applies automated-human filters, and pushes `CITY_BUILDABLE_UNIT` only when `CvUnitProductionAI::GetWeight(UnitTypes)` is positive. Generic units do not require an operation slot or army slot.

- Helper recommendations: `CvUnitProductionAI::RecommendUnit(UnitAITypes eUnitAIType, bool bAllowStrategicResource)` is not the final normal selector. It is a helper used by operation, army, emergency purchase, and other paths. It loops all units, requires `CvUnitEntry::GetUnitAIType(eUnitAIType)`, optionally rejects strategic-resource units when `bAllowStrategicResource` is false, requires `CvCity::canTrain(...)`, falls back to the unweighted sum of all `CvUnitEntry::GetFlavorValue(...)` rows if the city cached weight is zero, reweights by turns left with `CityStrategyAIHelpers::ReweightByTurnsLeft(...)`, stable-sorts, logs through `CvUnitProductionAI::LogPossibleBuilds(...)`, and returns the top unit.

### Scoring and inputs

Base flavor scoring:
- `CvUnitProductionAI::Reset()` initializes one `m_UnitAIWeights` entry per unit with zero weight.
- `CvUnitProductionAI::AddFlavorWeights(FlavorTypes eFlavor, int iWeight)` adds `unit.GetFlavorValue(eFlavor) * iWeight`.
- `CvUnitProductionAI::GetWeight(UnitTypes eUnit)` returns cached weight, except barbarian cities return `1`.

Sanity scoring in `CvUnitProductionAI::CheckUnitBuildSanity(...)`:
- Rejects nonpositive input weight as `SR_IMPOSSIBLE`.
- Converts base weight to `sqrti(10 * iFlavorWeight)`.
- Rejects null unit entries.
- Rejects non-free purchases that cannot be gold-purchased, and non-free non-purchase puppet city training.
- Under siege, rejects noncombat units.
- Rejects units in underdeveloped cities with fewer than two buildings unless desperate or purchasing.
- Rejects units when an upgraded class can be trained somewhere.
- Penalizes or rejects combat units near bankruptcy.
- Rejects land/sea combat units if city garrison plus nearby placement search finds no valid plot.
- Counts explorers, land units, and sea units including units in production; adjusts current production out of counts when not purchasing.
- Rejects supplied land/naval/explorer units once recommended army/navy/explorer counts are reached.
- For minor civs, applies separate era/city-count caps and recently-bullied bonuses.
- Handles resource availability, spaceship aluminum reservation, unit investments, city-special/support/suicide units, policy-unlocked or move-after-purchase units, carriers, explorers, naval/land/air/AA demand, conquest strategy, production modifiers, diplomatic units, spaceship parts, religious combat beliefs, civilian great-person-like effects, settlers, archaeologists, work boats, workers, war boosters, best military city bonuses, promotion/unique unit bonuses, operation bonuses, underrepresented unit types, tiny army/navy pressure, siege desperation, barbarian strategy, current-production inertia, instant yield-on-completion, free-unit floor, purchase-in-siege bonus, occupied-city penalty, and final `max(1, score)`.

Negative return codes are `ProductionSkipReason` in `CvGameCoreDLL_Expansion2/CvCityStrategyAI.h`: `SR_IMPOSSIBLE`, `SR_UNITSUPPLY`, `SR_MAINTENANCE`, `SR_STRATEGY`, `SR_USELESS`, and `SR_BALANCE`. `CvCityStrategyAI::LogInvalidItem(...)` maps these to log strings.

Duration scoring:
- `CvCityStrategyAI::ReweightByDuration(...)` calls `CityStrategyAIHelpers::ReweightByTurnsLeft(weight, turns)` on final buildables.
- `CvUnitProductionAI::RecommendUnit(...)` also reweights candidate unit weights by turns before selecting a top recommendation.

Flavor sources entering unit weights:
- City strategy flavor state enters through `CvCityStrategyAI::FlavorUpdate()` and `CvUnitProductionAI::AddFlavorWeights(...)`.
- Economic and military strategies propagate city flavor deltas via `CvFlavorManager::ChangeCityFlavors(...)` when strategies start/end (`CvGameCoreDLL_Expansion2/CvEconomicAI.cpp`, `CvGameCoreDLL_Expansion2/CvMilitaryAI.cpp`, `CvGameCoreDLL_Expansion2/CvFlavorManager.cpp`).
- Existing active economic/military strategies are applied to new cities by `CvCityStrategyAI::UpdateFlavorsForNewCity()`.
- City strategies apply local flavor deltas and call `FlavorUpdate()` in `CvCityStrategyAI::DoTurn()`.
- City specializations apply local flavor deltas in `CvCityStrategyAI::SpecializationFlavorChange(...)`.

Tactical/homeland/military/economic inputs directly used by production scoring:
- `CvTacticalAI` dominance zone: workers/work boats are rejected unless the city zone is friendly (`GetTacticalAnalysisMap()->GetZoneByCity(...)` in `CheckUnitBuildSanity(...)`).
- `CvMilitaryAI`: recommended land army/navy/explorer counts, number of civs at war, war type, need naval/air-carrier strategies, barbarian strategies, operation skipped counts, settler skipped counts, underrepresented unit types, AA count, and players at war feed scoring or constraints.
- `CvEconomicAI`: `ECONOMICAISTRATEGY_GS_CONQUEST`, `ECONOMICAISTRATEGY_ENOUGH_EXPANSION`, `ECONOMICAISTRATEGY_NEED_ARCHAEOLOGISTS`, `ECONOMICAISTRATEGY_NEED_DIPLOMATS`, `ECONOMICAISTRATEGY_NEED_DIPLOMATS_CRITICAL`, and spaceship strategy checks directly affect unit scoring.

Victory and grand-strategy inputs:
- `CvGrandStrategyAI::GetPersonalityAndGrandStrategy(FLAVOR_OFFENSE)` boosts operation/army candidates in `ChooseProduction(...)`.
- `CvGrandStrategyAI::GetPersonalityAndGrandStrategy(FLAVOR_EXPANSION)` drives settler scoring.
- `CvDiplomacyAI::IsGoingForSpaceshipVictory()`, `IsCloseToSpaceshipVictory()`, and `IsGoingForCultureVictory()` affect aluminum reservation, spaceship-part scoring, and archaeologist scoring.

Policy/ideology/belief/religion inputs directly entering unit production:
- `CvUnitEntry::GetPolicyType()` and `CvUnitEntry::CanMoveAfterPurchase()` add gold-surplus purchase-oriented bonuses for units unlocked by policy or able to move after purchase.
- `CvPlayerAI::GetUnitClassProductionModifier(...)` adds a small production-modifier bonus.
- State religion beliefs are read through `CvPlayerReligions::GetStateReligion()`, `CvGameReligions::GetReligion(...)`, `CvReligion::m_Beliefs`, and `CvBeliefEntry` fields such as `GetFaithFromKills()`, `GetCombatModifierEnemyCities()`, `GetCombatModifierFriendlyCities()`, `GetCombatVersusOtherReligionOwnLands()`, `GetCombatVersusOtherReligionTheirLands()`, and `GetYieldFromKills(...)`.

Civilization, leader trait, unique unit/building, and personality inputs:
- Unit flavors in `CvUnitEntry` combine with city flavor/personality state.
- `CvPlayerTraits` methods directly used include `GetMinorInfluencePerGiftedUnit()`, `IsDiplomat()`, `IsTourism()`, `IsExpansionist()`, `IsNerd()`, `IsSmaller()`, `IsWarmonger()`, `IsExpansionWLTKD()`, `HasFreePromotionUnitClass(...)`, and `HasFreePromotionUnitCombat(...)`.
- Unique units are detected by `CvCivilizationInfo::isCivilizationUnitOverridden(unitClass)` and get a bonus.
- City/building-derived free promotions and best military city selection influence combat-unit scoring.

Diplomacy and other-player behavior:
- War state: `GetPlayersAtWarWith()`, `GetNumberCivsAtWarWith(false)`, and `GetWarType(...)` affect land/naval/war boosts.
- Friendliness: `GetUnfriendlyMajors()` increases war-type weighting when the war opponent is unfriendly.
- Proximity and enemy air: `CvDiplomacyAI::IsPlayerValid(...)`, `CvPlayerAI::GetProximityToPlayer(...)`, and opponent air-unit counts drive AA scoring.
- Minor-civ pressure: `CvMinorCivAI::IsRecentlyBulliedByAnyMajor()` boosts minor military demand.
- City-state diplomacy: `HasMetValidMinorCiv()`, paper from CS alliances, and diplomatic unit influence values affect messenger scoring.

City/local constraints:
- `CvCity::canTrain(...)` is the first generic unit gate.
- `CvCity::IsCanPurchase(...)` gates purchase scoring.
- Population, under siege, garrison, local valid plots, city building count, ocean connection, air slots, local units on the city plot, food turns, capital status, occupation, city threat, trade priorities, city investments, and reachable water resources are direct scoring inputs.

Strategic resource constraints:
- Generic training relies on `CvCity::canTrain(...)`; `CheckUnitBuildSanity(...)` separately rejects units whose `GetResourceType()` has no available resource and rewards surplus.
- Aluminum is reserved when spaceship victory is active/near and the unit is not itself a spaceship project.
- `RecommendUnit(..., bAllowStrategicResource=false)` rejects units with any resource type before `canTrain(...)`.

- `CvCityStrategyAI::FlavorUpdate` sends latest city flavors to `CvBuildingProductionAI`, `CvUnitProductionAI`, `CvProjectProductionAI`, and `CvProcessProductionAI`.

Scoring shape: `GetWeight` returns cached unit flavor weight, except barbarian cities return `1`. `CheckUnitBuildSanity` rejects nonpositive input and hard skip conditions using `ProductionSkipReason` (`SR_IMPOSSIBLE`, `SR_UNITSUPPLY`, `SR_MAINTENANCE`, `SR_STRATEGY`, `SR_USELESS`, `SR_BALANCE` in `CvGameCoreDLL_Expansion2/CvCityStrategyAI.h`), converts flavor weight with `sqrti(10 * iFlavorWeight)`, then adds local, strategic, role, resource, war, religion, trait, operation, and current-production bonuses.

- Base unit weights: `CvCityStrategyAI::FlavorUpdate()` resets `CvUnitProductionAI` and calls `CvUnitProductionAI::AddFlavorWeights(FlavorTypes, int)` for every latest city flavor. `CvUnitProductionAI::AddFlavorWeights(...)` multiplies each `CvUnitEntry::GetFlavorValue(eFlavor)` by the city flavor value and accumulates it in `m_UnitAIWeights`; `CvUnitProductionAI::GetWeight(UnitTypes)` returns that cached value, except barbarian cities return `1`.

- Operation/army wrapper scores: operation and army candidates add direct `FLAVOR_OFFENSE` from `CvGrandStrategyAI::GetPersonalityAndGrandStrategy(...)` before sanity scoring. Operation candidates also add skipped-operation pressure and the recommended unit's cached weight; army candidates do not add the unit cached weight in the inspected wrapper.

- Sanity scoring: after `m_BuildablesPrecheck.StableSortItems()`, unit candidates are re-scored by `CvUnitProductionAI::CheckUnitBuildSanity(UnitTypes eUnit, bool bForOperation, int iFlavorWeight, bool bForPurchase, bool bFree)`. It rejects nonpositive weight, converts base weight with `sqrti(10 * iFlavorWeight)`, null-checks `CvUnitEntry`, then applies hard filters and bonuses for purchase legality, puppet training, siege/desperation, underdeveloped cities, obsolete upgrade classes, maintenance/bankruptcy, valid placement plots, supply/recommended army/navy/explorer counts, resources, war state, tactical zone, unit role, domain, city state, strategies, traits, beliefs, policies, diplomacy, current production, and production modifiers.

- Skip codes: negative sanity returns are `ProductionSkipReason` values in `CvGameCoreDLL_Expansion2/CvCityStrategyAI.h`: `SR_IMPOSSIBLE`, `SR_UNITSUPPLY`, `SR_MAINTENANCE`, `SR_STRATEGY`, `SR_USELESS`, and `SR_BALANCE`. `CvCityStrategyAI::LogInvalidItem(...)` maps these codes for production logs.

- Duration scoring: `CvCityStrategyAI::ReweightByDuration(CvWeightedVector<CvCityBuildable>&)` reweights surviving unit/building/project/process candidates by turns left before final sorting. `CvUnitProductionAI::RecommendUnit(...)` separately applies turn-left reweighting inside the helper recommendation list.

- Flavor inputs: unit object flavor values come from `CvUnitEntry::GetFlavorValue(...)`, loaded by `CvUnitEntry::CacheResults(...)` from `Unit_Flavors` in `CvGameCoreDLL_Expansion2/CvUnitClasses.cpp`. Runtime city flavor values are latest `CvCityStrategyAI` recipient values, modified by economic, military, city-strategy, and city-specialization flavor deltas through `CvFlavorManager::ChangeCityFlavors(...)`, `CvFlavorRecipient::ChangeFlavors(...)`, `CvCityStrategyAI::DoTurn()`, and `CvCityStrategyAI::SpecializationFlavorChange(...)`. Relevant source-data map: `(2) Vox Populi/Database Changes/AI/UnitFlavorSweeps.sql`, strategy flavor files under `(1) Community Patch/Database Changes/AI/` and `(2) Vox Populi/Database Changes/AI/`, and `CitySpecialization_Flavors`.

- Direct non-flavor inputs: unit production directly reads city legality/state (`CvCity::canTrain`, current queue, turns left, puppet/automation, siege, buildings, garrison, local plots, air slots), player military/economic state (`CvMilitaryAI` recommended land/navy/explorer sizes, strategies, army slots, operation skipped count; `CvEconomicAI` strategies and purchase state), grand strategy (`CvGrandStrategyAI::GetPersonalityAndGrandStrategy`), diplomacy/victory state (`CvDiplomacyAI` spaceship/culture/war/proximity helpers), resources, traits (`CvPlayerTraits`), religion beliefs (`CvReligion`, `CvBeliefEntry` combat/yield fields), policies, unit classes, domains, and default/multiple `UnitAITypes`.

- Data tables / entries / enums: important source classes and entries include `CvCityStrategyAI`, `CvCityAI`, `CvCity`, `CvCityBuildable`, `CvUnitProductionAI`, `CvUnitEntry`, `CvUnitXMLEntries`, `CvPlayerAI`, `CvMilitaryAI`, `CvAIOperation`, `CvArmyAI`, `CvFormationSlotEntry`, `CvGrandStrategyAI`, `CvFlavorManager`, and `CvWeightedVector<CvCityBuildable>`. enum/order-sensitive types include `CityBuildableType`, `ProductionSkipReason`, `UnitTypes`, `UnitClassTypes`, `UnitAITypes`, `DomainTypes`, `ResourceTypes`, `FlavorTypes`, and `OrderTypes` (`ORDER_TRAIN`) in `CvGameCoreDLLUtil/include/CvEnums.h` and `CvGameCoreDLL_Expansion2/CvCityStrategyAI.h`.

- MOD option note: `CvGameCoreDLL_Expansion2/CustomMods.h` defines `MOD_AI_UNIT_PRODUCTION` as `gCustomMods.isAI_UNIT_PRODUCTION()`, but `(1) Community Patch/Database Changes/NewCustomModOptions.xml` sets `AI_UNIT_PRODUCTION` to `0`. STALE_OR_MISMATCH / RISK: source comments and enum annotations for role-split unit AI/flavors remain, but default repository behavior does not enable the gated production strategy blocks unless the custom mod option is changed.

### Data and configuration

- Macro definition: `CvGameCoreDLL_Expansion2/CustomMods.h` defines `MOD_AI_UNIT_PRODUCTION` as `gCustomMods.isAI_UNIT_PRODUCTION()`.
- Option declaration/cache: `MOD_OPT_DECL(AI_UNIT_PRODUCTION)` in `CustomMods.h`; `MOD_OPT_CACHE(AI_UNIT_PRODUCTION)` in `CvGameCoreDLL_Expansion2/CustomMods.cpp`.
- Default database value: `(1) Community Patch/Database Changes/NewCustomModOptions.xml` sets `AI_UNIT_PRODUCTION` to `0`.
- Classification: constraint/filter and flavor/strategy input switch, disabled by default.
- Internal coherence: disabled default means MOD-gated blocks are not part of default production behavior unless a mod option changes the database value.

| Folder / data area | Relevant tables and rows | Current-source consumer |
|---|---|---|
| `(2) Vox Populi/Database Changes/Units/` | modifies `Units`, `UnitClasses`, `UnitClass_AITypes`, `Unit_AITypes`, formations (`NewUnitFormations.xml`), missions, unit costs/stats, default AI roles, prerequisite techs/resources, and policy/city-state/barbarian unit variants. | `CvUnitEntry::CacheResults` (`CvGameCoreDLL_Expansion2/CvUnitClasses.cpp`), city legality `CvCity::canTrain`, production scoring `CvUnitProductionAI::CheckUnitBuildSanity`, role recommendation `CvUnitProductionAI::RecommendUnit`, and operation formation consumers `CvAIOperation` / `CvArmyAI`. |

Unit data path is `Units` / `Unit_Flavors` / `UnitClass_AITypes` / `Unit_AITypes` / prereq-resource-tech fields -> `CvUnitEntry::CacheResults` -> city flavor cache in `CvUnitProductionAI::AddFlavorWeights` -> candidate generation in `CvCityStrategyAI::ChooseProduction` using `CvCity::canTrain` -> scoring in `CvUnitProductionAI::CheckUnitBuildSanity` -> queue application through `CvCity::pushOrder(ORDER_TRAIN, ...)`.

Operation/army demand adds formation data to the path: `NewUnitFormations.xml`, `MultiUnitFormations`, and `MultiUnitFormation_SlotEntries` feed `CvArmyAI::SetFormation`; unfilled slots are queued in `CvAIOperation::m_viListOfUnitsWeStillNeedToBuild`; cities query via `CvPlayerAI::PeekAtNextUnitToBuildForOperationSlot` and convert roles through `CvCity::GetUnitForOperation` / `CvUnitProductionAI::RecommendUnit`.

| Option / macro | Default in repo | Verified AI relevance |
|---|---:|---|
| `AI_UNIT_PRODUCTION` / `MOD_AI_UNIT_PRODUCTION` | `0` in `(1) Community Patch/Database Changes/NewCustomModOptions.xml` | Changes unit-production role semantics and military strategy tests in `CvUnitProductionAI::CheckUnitBuildSanity` and `CvMilitaryAI`. |

### Observability and validation obligations

- `CvCityStrategyAI::LogPossibleBuilds(...)` logs `PRE` and `POST` buildable vectors to `CityStrategyAIProductionLog...csv`.
- `CvCityStrategyAI::LogCityProduction(...)` logs chosen type, description, rush/no-rush, era, turns, GPT, and current random seed.
- `CvCityStrategyAI::LogInvalidItem(...)` logs skipped buildables and maps negative sanity return codes.
- `CvUnitProductionAI::LogPossibleBuilds(UnitAITypes eUnitAIType)` logs `RecommendUnit(...)` special-request candidate lists to the city strategy log.
- `CvCityStrategyAI::LogFlavorChange(...)` logs flavor deltas from strategies/specializations that later affect unit weights.

- `CvUnitProductionAI::LogPossibleBuilds`, `CvCityStrategyAI::LogPossibleBuilds`, `LogCityProduction`, and `LogInvalidItem`.

Logging: `CvUnitProductionAI::LogPossibleBuilds(UnitAITypes)` logs `RecommendUnit` candidates and special requests. Normal production logging uses `CvCityStrategyAI::LogPossibleBuilds`, `LogInvalidItem`, and `LogCityProduction`.

- `CvCityStrategyAI::LogPossibleBuilds(...)` logs `PRE` and `POST` city buildable vectors, including unit candidates, to `CityStrategyAIProductionLog...csv`.

- `CvCityStrategyAI::LogInvalidItem(...)` logs candidates rejected by unit sanity checks and records mapped `ProductionSkipReason` text.

- `CvCityStrategyAI::LogCityProduction(...)` logs the final selected buildable type, description, rush flag, era, turns, GPT, and current random seed.

- `CvUnitProductionAI::LogPossibleBuilds(UnitAITypes)` logs the helper `RecommendUnit(...)` candidate list for special role requests.

- `CvCityStrategyAI::LogFlavorChange(...)` logs city flavor deltas that later feed `CvUnitProductionAI::AddFlavorWeights(...)`.

### Version differences, risks and unresolved questions

Patch-risk note: `UnitAITypes` is an enum in `CvGameCoreDLLUtil/include/CvEnums.h`; `UNITAI_SKIRMISHER` and `UNITAI_SUBMARINE` are marked as new for `MOD_AI_UNIT_PRODUCTION`. Enum ordering is savegame/sync-sensitive.

INFERRED:
- `CvCity::canTrain(...)` likely carries many database, tech, resource, civilization replacement, Lua/event, and city-state constraints. This pass treats it as a source-verified gate but does not expand its internals because that dependency path is broad.
- Unit creation side effects after `ORDER_TRAIN` are not fully documented here. A separate pass should trace `CvCity::produce(...)`, `CvCity::CreateUnit(...)`, free promotions, supply counters, operation assignment, and Lua/game events.
- Database definitions for all `AIMilitaryStrategy_City_Flavors`, `AIEconomicStrategy_City_Flavors`, `AICityStrategy_Flavors`, and unit `Flavors` were not enumerated. The code path that consumes them is verified.
- Operation slot generation and army formation composition were only traced from the production-facing methods. Formation planning itself is outside this document unless it becomes necessary for operation-unit candidate generation.

- Savegame-sensitive: `CvUnitProductionAI::Serialize(...)` stores `m_UnitAIWeights`; `CvCityStrategyAI::Serialize(...)` serializes the production AI subobjects.
- Enum-sensitive: `CityBuildableType`, `ProductionSkipReason`, `UnitAITypes`, `DomainTypes`, `FlavorTypes`, and unit/building/project/process enums should not be reordered casually.
- Determinism-sensitive: final city production uses `CvWeightedVector::ChooseAbovePercentThreshold(...)` with seed `0x0e36d18b` mixed with city ID. `RecommendUnit(...)` uses stable sort and top pick, not threshold randomness.
- XML/schema-sensitive: unit production depends on unit flavor rows, default/multiple `UnitAITypes`, unit classes, traits, strategies, city specializations, resources, promotions, beliefs, and custom-mod options.
- Behavioral coupling: unit candidates compete with buildings, projects, and processes. Changing unit scoring can change non-unit production frequency.
- `MOD_AI_UNIT_PRODUCTION` is marked "SLATED FOR DELETION" in `CustomMods.h`, disabled by default in XML, yet its enum additions and some comments remain in always-compiled source.

- Source functions: `CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`, `CvCityStrategyAI::ChooseProduction(...)` injects `CITY_BUILDABLE_UNIT_FOR_ARMY` from `CvMilitaryAI::GetUnitTypeForArmy(CvCity*)`. In the later sanity switch, `CITY_BUILDABLE_UNIT_FOR_OPERATION` and `CITY_BUILDABLE_UNIT_FOR_ARMY` share a branch that calls `CvPlayerAI::PeekAtNextUnitToBuildForOperationSlot(...)` and requires `thisOperationSlot.IsValid() && bCitySameAsMuster` before `CvUnitProductionAI::CheckUnitBuildSanity(..., bForOperation=true, ...)`. Purchase/hurry sanity in the same file treats `CITY_BUILDABLE_UNIT_FOR_ARMY` separately with `bForOperation=false`.

- Smallest possible patch point: The `CvCityStrategyAI::ChooseProduction(...)` sanity switch for `CITY_BUILDABLE_UNIT_FOR_ARMY`; separate it from `CITY_BUILDABLE_UNIT_FOR_OPERATION` and mirror the purchase path's `CheckUnitBuildSanity(eUnitType, false, weight, false, false)` if source owners confirm design intent.

- Smallest possible patch point: Data-only if the feature is meant to be enabled: add `Flavors` and object/strategy rows. DLL patch points only after data is verified are `CvMilitaryAI` role strategy helpers and `CvUnitProductionAI::CheckUnitBuildSanity(...)`.

- Runtime/logging test: With `AI_UNIT_PRODUCTION` enabled in a controlled database, log `GC.getInfoTypeForString(...)` results for each role flavor and observe `MILITARYAISTRATEGY_NEED_*` / `ENOUGH_*` strategy activation and `CvUnitProductionAI` `SR_BALANCE` returns.

- Source functions: `CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`, `CvCityStrategyAI::LogPossibleBuilds(...)` logs `PRE` and `POST` buildable weights and `LogInvalidItem(...)` logs negative skip reasons. `CvCityStrategyAI::LogFlavorChange(...)` logs city flavor deltas. Scoring transformations occur across `CvUnitProductionAI::GetWeight(...)`, `CvBuildingProductionAI::GetWeight(...)`, `CheckUnitBuildSanity(...)`, `CheckBuildingBuildSanity(...)`, and `CvCityStrategyAI::ReweightByDuration(...)`.

- Risk of double-counting or unintended downstream effects: RISK a scoring boost in `CheckUnitBuildSanity(...)` can affect normal unit production, operation units, army units, gold hurry, tactical purchase, and faith purchase. A purchase can also consume resources/treasury before later city production or movement decisions.

Patch-risk notes: RISK: Unit scoring competes with all other city production. `CvUnitProductionAI::Serialize` stores `m_UnitAIWeights`; `UnitAITypes` is an enum in `CvGameCoreDLLUtil/include/CvEnums.h`; unit database rows include `Unit_Flavors`, role flags, default AI, resources, promotions, and policy gates. `MOD_AI_UNIT_PRODUCTION` is disabled by default in `(1) Community Patch/Database Changes/NewCustomModOptions.xml`, but always-compiled enum/support code and some gated branches remain.

- OPEN_QUESTION: `CITY_BUILDABLE_UNIT_FOR_ARMY` is injected separately, but the normal post-precheck branch in `CvCityStrategyAI::ChooseProduction(...)` handles `CITY_BUILDABLE_UNIT_FOR_OPERATION` and `CITY_BUILDABLE_UNIT_FOR_ARMY` together and requires `CvPlayerAI::PeekAtNextUnitToBuildForOperationSlot(...)` plus same muster city before calling `CheckUnitBuildSanity(..., bForOperation=true, ...)`. This may mean army-fill candidates without a current operation slot are filtered in normal queue selection. The source behavior is verified; design intent is not.

- RISK unit production competes with all city buildable classes. Changing unit candidate weights or sanity filters changes the frequency of buildings, wonders, projects, and processes as well as unit mix.

- RISK deterministic behavior depends on seeded city production selection `0x0e36d18b` mixed with city ID, stable sort order, and database-backed unit/flavor ordering.

- RISK savegame-sensitive state includes `CvCityStrategyAI::Serialize(...)`, `CvUnitProductionAI::Serialize(...)`, city order queues, unit-class making counts, and operation/army state. Enum ordering for `UnitAITypes`, `CityBuildableType`, `ProductionSkipReason`, and database-backed `UnitTypes`/`FlavorTypes` is sensitive.

- RISK `CvUnitProductionAI::CheckUnitBuildSanity(...)` is shared by normal generic units, operation/army candidates, purchase helpers, and faith/economic/military emergency paths. A change intended for normal queue production can affect purchases.

- OPEN_QUESTION trace full `CvCity::canTrain(...)` if a later record needs complete legality, Lua/game-event, resource, civilization replacement, and schema gates.

- DESIGN_HYPOTHESIS a future score-component appendix should break `CvUnitProductionAI::CheckUnitBuildSanity(...)` into hard filters, local city constraints, strategic pressure, role-composition pressure, flavor-derived base score, and application-only effects.

### Source and dependency lookup

Unresolved questions for focused pass:
- Trace `CvCity::GetUnitForOperation()` and `CvMilitaryAI::GetUnitTypeForArmy(...)` to distinguish requested unit roles from generic production.
- Break down `CvUnitProductionAI::CheckUnitBuildSanity(...)` into supply, maintenance, war state, domain, exploration, settler, and military strategy gates.
- Map `UnitAITypes` assumptions and any savegame-sensitive enum usage.
- Trace unit creation side effects after `ORDER_TRAIN` completion.

The main unit scoring gate is `CvUnitProductionAI::CheckUnitBuildSanity(UnitTypes eUnit, bool bForOperation, int iFlavorWeight, bool bForPurchase, bool bFree)`. It converts the raw flavor weight with `sqrti(10 * iFlavorWeight)`, applies hard negative skip reasons from `ProductionSkipReason`, then adds local, strategic, diplomatic, religious, trait, supply, resource, domain, and war bonuses before returning `max(1, iFlavorWeight)`.

`MOD_AI_UNIT_PRODUCTION` is disabled in the shipped custom-mod option XML: `(1) Community Patch/Database Changes/NewCustomModOptions.xml` has `<Row Class="6" Name="AI_UNIT_PRODUCTION" Value="0"/>`. Therefore this document treats MOD-gated behavior as an appendix, not as default behavior.

`CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`, `CvUnitProductionAI::CheckUnitBuildSanity(...)`, land war settler escort boost.
- Surrounding default logic: land combat demand computes `iWarValue`; default adds extra weight for city-plot settlers when candidate default AI is `UNITAI_DEFENSE`, `UNITAI_COUNTER`, or `UNITAI_ATTACK`.
- MOD change: when enabled, `UNITAI_COUNTER` is excluded from that settler escort boost.
- Classification: scoring change.
- Coherence: INFERRED coherent if MOD reinterprets `UNITAI_COUNTER` as anti-air/specialized rather than generic escort; potentially harms default-style counter-unit escorting if database still uses `UNITAI_COUNTER` for normal defensive units.

`CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`, `CvUnitProductionAI::CheckUnitBuildSanity(...)`, "NEW STRATEGIES" block.
- Surrounding default logic: after standard war/current-production/instant-yield/free/purchase bonuses, combat units receive role-specific bonuses or `SR_BALANCE` rejections only when MOD is enabled.
- MOD change: reads need/enough military strategies for `UNITAI_RANGED`, `UNITAI_CITY_BOMBARD`, `UNITAI_SKIRMISHER`, `UNITAI_FAST_ATTACK`, `UNITAI_ATTACK_SEA`, `UNITAI_ASSAULT_SEA`, `UNITAI_SUBMARINE`, `UNITAI_ATTACK_AIR`, and `UNITAI_DEFENSE_AIR`; adds `100` for need strategies or returns `SR_BALANCE` for enough strategies, except naval melee "enough" is commented out.
- Classification: scoring change and constraint/filter change.
- Coherence: comments say it considers "too much or too few of a unit." INFERRED likely improves role balance when corresponding strategy counts/flavors are maintained; it can hard-filter units even if other scoring inputs strongly prefer them.

`CvGameCoreDLL_Expansion2/CvMilitaryAI.cpp`, strategy activation dispatch in `CvMilitaryAI::DoTurn()`-area loop.
- Surrounding default logic: default ranged need/enough strategies are only evaluated when `!MOD_AI_UNIT_PRODUCTION`; mobile/air/anti-air/nuke/carrier strategies remain default.
- MOD change: enables separate archer, siege, skirmisher, naval melee, naval ranged, submarine, bomber, and fighter need/enough strategies.
- Classification: flavor/strategy input change.
- Coherence: INFERRED coherent with the scoring block above; default `MILITARYAISTRATEGY_NEED_RANGED`/`ENOUGH_RANGED` is replaced by finer categories, but only if XML strategies exist and unit counts are maintained.

`CvGameCoreDLL_Expansion2/CvMilitaryAI.cpp`, `MilitaryAIHelpers::IsTestStrategy_EnoughMobileUnits(...)` and `IsTestStrategy_NeedMobileUnits(...)`.
- Surrounding default logic: default ratio is mobile / (melee + mobile).
- MOD change: ratio becomes mobile / melee.
- Classification: flavor/strategy input change.
- Coherence: INFERRED coherent as a stricter composition check against melee baseline; can produce stronger need/enough flips for small melee counts.

`CvGameCoreDLL_Expansion2/CvMilitaryAI.cpp` and `CvGameCoreDLL_Expansion2/CvMilitaryAI.h`, helper declarations/definitions for new need/enough strategies.
- Surrounding default logic: existing helper functions use `CvGrandStrategyAI::GetPersonalityAndGrandStrategy(...)` flavors and current unit counts.
- MOD change: adds helpers for `FLAVOR_ARCHER`, `FLAVOR_SIEGE`, `FLAVOR_SKIRMISHER`, `FLAVOR_NAVAL_MELEE`, `FLAVOR_NAVAL_RANGED`, `FLAVOR_SUBMARINE`, `FLAVOR_BOMBER`, and `FLAVOR_FIGHTER`.
- Classification: flavor/strategy input change.
- Coherence: internally coherent by direct control flow; INFERRED thresholds vary by role and are plausible role-ratio bands.

`CvGameCoreDLL_Expansion2/CvGrandStrategyAI.cpp`, policy flavor priority scan.
- Surrounding default logic: grand strategy policy priority already counts military flavors such as offense, defense, naval, naval recon, ranged, and air.
- MOD change: when enabled, additionally counts policy flavors for archer, siege, skirmisher, naval melee, naval ranged, submarine, fighter, and bomber.
- Classification: flavor/strategy input change, indirect to production through grand-strategy/personality flavor state.
- Coherence: INFERRED coherent with role-split unit production flavors; indirect effect only.

`CvGameCoreDLL_Expansion2/CvTechClasses.cpp`, tech grand-strategy priority.
- Surrounding default logic: conquest-focused tech priority counts military flavors including offense, military training, mobile, ranged, defense, and air.
- MOD change: always-commented as "AI_UNIT_PRODUCTION : New flavors" and includes naval, archer, siege, skirmisher, naval melee, naval ranged, submarine, bomber, and fighter flavor names in conquest tech priority. This block is not gated by `MOD_AI_UNIT_PRODUCTION`.
- Classification: flavor/strategy input change; not a runtime MOD gate.
- Coherence: STALE_OR_MISMATCH: comment names AI_UNIT_PRODUCTION, but source does not guard it with `MOD_AI_UNIT_PRODUCTION`. Treat as default current behavior, not appendix-only behavior, if documenting tech choice.

`CvGameCoreDLLUtil/include/CvEnums.h` and `CvGameCoreDLL_Expansion2/CvGameCoreUtils.cpp`.
- Surrounding default logic: `UnitAITypes` enum and `getUnitAIString(...)` map UnitAI values to debug strings.
- MOD change: `UNITAI_SKIRMISHER` and `UNITAI_SUBMARINE` are annotated "New UNITAI for MOD_AI_UNIT_PRODUCTION"; `getUnitAIString(...)` handles them.
- Classification: enum/schema support and logging/debug support.
- Coherence: always compiled; not unreachable. Patch risk is high because enum ordering and database mappings are sensitive.

`CvGameCoreDLL_Expansion2/CvEconomicAI.cpp`, `EconomicAIHelpers::IsPotentialNavalExplorer(UnitAITypes eType)`.
- Surrounding default logic: potential naval explorers are attack sea, reserve sea, and assault sea UnitAI types.
- MOD change: submarines are potential naval explorers only when enabled.
- Classification: flavor/strategy input change, indirect to production through exploration demand rather than `ChooseProduction(...)` scoring.
- Coherence: INFERRED plausible but not directly tied to default city production in inspected code.

`CvGameCoreDLL_Expansion2/CvHomelandAI.cpp`, sentry suitability.
- Surrounding default logic: land fortifyable defense/attack/counter units can be sentries.
- MOD change: `UNITAI_COUNTER` is excluded when enabled.
- Classification: indirect role-behavior change, not production selection.
- Coherence: INFERRED coherent with "counter is AA only" interpretation seen elsewhere; not a production block.

`CvGameCoreDLL_Expansion2/CvTacticalAI.cpp`, emergency purchase and formation placement.
- Surrounding default logic: emergency city defense can buy ranged, naval melee, counter, or defense units; ranged units are second/third line by range.
- MOD change: emergency purchase uses `UNITAI_DEFENSE` instead of randomized counter/defense because comment says "Counter is AA only now"; AA/intercept-capable units can be third-line.
- Classification: final selection change for emergency purchase, and tactical role change; not the default `ChooseProduction(...)` queue path.
- Coherence: INFERRED coherent with counter-as-AA interpretation.

`CvGameCoreDLL_Expansion2/CvAdvisorRecommender.cpp`.
- Surrounding default logic: advisor recommendation flavor categorization has default branches.
- MOD change: comments mention "New flavors" under `MOD_AI_UNIT_PRODUCTION`.
- Classification: logging/UI recommendation aid, not city production selection.
- Coherence: likely not relevant to AI production decisions inspected here.

The only MOD-gated blocks directly changing city unit-production scoring are in `CvUnitProductionAI::CheckUnitBuildSanity(...)`, with supporting strategy activation in `CvMilitaryAI`. Because `AI_UNIT_PRODUCTION` is disabled by default in `NewCustomModOptions.xml`, the default pipeline should be documented without those role-split enough/need filters.

INFERRED tweak candidates from inspected code only:
- If enabling `MOD_AI_UNIT_PRODUCTION`, audit XML/database support for all referenced strategy names and flavors before trusting the new scoring block.
- If `UNITAI_COUNTER` is no longer generic counter/defense under the enabled MOD, the direct exclusions in production/tactical/homeland code are internally consistent. If database units still use `UNITAI_COUNTER` for ordinary land counters, those exclusions would likely underuse them as escorts/sentries.

The atlas is decision-first, not file-first, because the important AI behaviors cross file boundaries. A single decision usually has separate trigger, candidate generation, scoring, selection, application, logging, and side-effect paths. For example, city unit production starts from `CvCity::doProduction` in `CvGameCoreDLL_Expansion2/CvCity.cpp`, enters `CvCityAI::AI_chooseProduction` in `CvGameCoreDLL_Expansion2/CvCityAI.cpp`, scores candidates in `CvCityStrategyAI::ChooseProduction` in `CvGameCoreDLL_Expansion2/CvCityStrategyAI.cpp`, delegates unit sanity to `CvUnitProductionAI::CheckUnitBuildSanity` in `CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`, and finally queues units through `CvCity::pushOrder` in `CvCity.cpp`.

Operation unit demand is stored in `CvAIOperation::m_viListOfUnitsWeStillNeedToBuild`, filled by `CvAIOperation::GrabUnitsFromTheReserves` when required formation slots cannot be filled from existing units. Cities inspect this demand through `CvPlayerAI::PeekAtNextUnitToBuildForOperationSlot` and `CvCity::GetUnitForOperation`, then choose a trainable unit through `CvUnitProductionAI::RecommendUnit`.

| Class / manager | Decisions affected |
|---|---|
| `CvUnitProductionAI` (`CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`, `.h`) | unit base weights, `RecommendUnit(...)`, `CheckUnitBuildSanity(...)`, and unit production logging. Affects generic unit production, operation/army unit demand, emergency purchases, faith/economic hurry, and advisor/helper valuation. |

| Function / enum / table | Decisions affected |
|---|---|
| `CvUnitProductionAI::GetWeight(...)`, `AddFlavorWeights(...)`, `RecommendUnit(...)`, `CheckUnitBuildSanity(...)` (`CvUnitProductionAI.cpp`) | unit base weights, role recommendation, normal production sanity, operation/army sanity, purchase/hurry sanity. |

- type-specific scoring: `CvUnitProductionAI::GetWeight` / `CheckUnitBuildSanity`; `CvBuildingProductionAI::GetWeight` / `CheckBuildingBuildSanity`; `CvProjectProductionAI::GetWeight` / `CheckProjectBuildSanity`; `CvProcessProductionAI::GetWeight` / `CheckProcessBuildSanity`; duration reweighting in `CvCityStrategyAI::ReweightByDuration`.

- generic units: `CvCityStrategyAI::ChooseProduction`, `CITY_BUILDABLE_UNIT`, `CvCity::canTrain`, `CvUnitProductionAI::GetWeight`, `CvUnitProductionAI::CheckUnitBuildSanity`.

- operation units: `CvCity::GetUnitForOperation`, `CvPlayerAI::PeekAtNextUnitToBuildForOperationSlot`, `CvUnitProductionAI::RecommendUnit`, `CITY_BUILDABLE_UNIT_FOR_OPERATION`.

- unit/building selection helpers: `CvMilitaryAI::BuyEmergencyUnit`, `BuyEmergencyBuilding`; `CvCityStrategyAI::ChooseHurry`; `CvUnitProductionAI::RecommendUnit`; `CvUnitProductionAI::CheckUnitBuildSanity(..., bForPurchase=true)`; `CvBuildingProductionAI::CheckBuildingBuildSanity`.

| Shared function / concept | Decisions affected | Risk |
|---|---|---|
| `CvUnitProductionAI::CheckUnitBuildSanity(...)` | generic unit production, operation/army production sanity, operation direct queue path, economic hurry, religion faith purchase, military emergency purchase, policy/process helper valuation. | RISK a unit-scoring change can affect normal queues and immediate purchases. |
| `CvUnitProductionAI::RecommendUnit(...)` | operation slot role conversion, army slot role conversion, military emergency purchases, tactical emergency purchases. | RISK role-helper top-picks do not use the same threshold selection as normal production. |

- Keep the warning that `CvUnitProductionAI::RecommendUnit(...)` is a helper, not the normal final selector. Operation, army, emergency, and hurry paths call it, but normal queued production still competes in `CvCityStrategyAI::ChooseProduction(...)` as `CvCityBuildable` entries.

- Reject/defer patching `CvUnitProductionAI::CheckUnitBuildSanity(...)` based only on atlas production records. it is shared by generic units, operation/army buildables, purchases, emergency paths, and faith/economic hurry paths. Runtime candidate logs must identify whether a bad outcome comes from base flavor weight, sanity score, duration reweighting, current-production inertia, threshold randomness, or application.

`CvUnitProductionAI` is declared in `CvGameCoreDLL_Expansion2/CvUnitProductionAI.h` and implemented in `CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp`. It is owned by `CvCityStrategyAI`.

Inputs consumed: `CvCityStrategyAI::FlavorUpdate` broadcasts latest city flavors into `CvUnitProductionAI::AddFlavorWeights`. `AddFlavorWeights` multiplies `CvUnitEntry::GetFlavorValue(eFlavor)` by current city flavor. `RecommendUnit` consumes requested `UnitAITypes`, optional strategic-resource allowance, `CvUnitEntry::GetUnitAIType`, `CvCity::canTrain`, cached unit weights or fallback raw flavor sums, and turns-left reweighting. `CheckUnitBuildSanity` consumes `CvUnitEntry`, `CvCity::canTrain`/purchase state, supply, maintenance, resources, valid placement plots, city threat/siege/development, unit role/domain/default AI, economic and military strategies, recommended army/navy/explorer counts, diplomacy/war state, beliefs, policies, traits, and current production.

Selection mechanism: Generic units enter `CvCityStrategyAI::ChooseProduction` by looping `GC.GetGameUnits()->GetNumUnits()`, requiring `CvCity::canTrain`, using `GetWeight`, then passing through `CheckUnitBuildSanity` and final city production threshold selection. Operation/army callers use `RecommendUnit`, which stable-sorts and returns the top candidate, then the selected unit still competes in city production as `CITY_BUILDABLE_UNIT_FOR_OPERATION` or `CITY_BUILDABLE_UNIT_FOR_ARMY`.

| Feature | Required trigger scenario | Required save/load scenario | Recommended logging points | Expected authoritative path |
| --- | --- | --- | --- | --- |
| `AI_UNIT_PRODUCTION` | Enable option with role strategies/flavors in DB, run military strategy update and unit production scoring. | Save before AI production choice; reload and compare selected unit role and strategies. | `CvMilitaryAI::UpdateMilitaryStrategies`, `CvUnitProductionAI::CheckUnitBuildSanity`. | `CvMilitaryAI.cpp:2061`, `CvUnitProductionAI.cpp:1580` |

### Reference provenance

Consolidated from historical audit material. Source paths/symbols and line numbers in this reference belong to the reported older baseline; line numbers are navigation hints, not modern-source verification.

### Task 1U current-source score graph

Initial evidence `src-20261029-vp-c285a18` / `audit-20261029-task1u-01`; all43 records revalidated unchanged against authoritative `src-20261029-vp-548` / `audit-20261029-task1u-b` in [source snapshots](../source-snapshots.md#task-1u-b-authoritative-vp-548-identity). VERIFIED_IN_SOURCE for the expressions below; effective loaded values UNKNOWN except the separately identified reference DB. Prior narrative above retains its historical scope. This is a partial provenance pass: an accessor named below is an explicit unresolved upstream leaf unless its producer contract is described in the linked owner. It is not a complete score graph under the maintained schema.

Demand → city/latest cache plus independent manager/GS state → generic/operation/army candidates → sanity → shared duration/continuation/threshold selection → ORDER_TRAIN. Operation fulfillment is a separate state transition, not implied by the buildable tag. See [operation bridge](operation-demand.md#task-1u-current-operation-bridge), [shared selection](../production/city-selection.md#task-1u-current-unit-selection), [feature matrix](role-strategies.md#task-1u-feature-and-profile-matrix), and [flavor paths](../infrastructure/flavors.md#task-1u-current-unit-flavor-contracts).

#### Term-record inheritance

The following bounded term inventory uses `units.city-training:t001` onward. Order is source order; branches retain source short circuit/else order. Scope is one city/candidate/invocation (indexed promotions/beliefs/yields/flavors where specified). Inputs named as native getters are unresolved producer leaves unless linked to a current contract. Runtime observations/effective values are UNKNOWN. Literal numbers and enum sentinels are CODE_CONSTANT; named GD reads are DB_DEFINE; unit/formation/flavor coefficients are DB_VALUE/FLAVOR_OBJECT_ROW; state/counts are RUNTIME_STATE or DERIVED_METRIC; strategy predicates MANAGER_STATE; native permission queries LEGALITY; direct trait/policy/belief reads TRAIT_POLICY_RELIGION. These immediate origins do not resolve every upstream dependency.

All integer divisions truncate toward zero; `sqrti(int)` returns `int(sqrt((float)abs(input)))`, so float conversion precedes the root and integer conversion. For defined nonoverflowing inputs, float rounding near a square can differ from exact mathematical integer square root; reconstruct t005 using the native sequence or its observed result. The duration helper uses floating `pow` followed by `int`. No source overflow safety is asserted for arithmetic not explicitly widened. Cache reset occurs in FlavorUpdate; cached weights serialize. Sanity locals initialize on each call and do not persist. Conditions and outputs in the table inherit parameters `(eUnit,bForOperation,iFlavorWeight,bForPurchase,bFree)`. All sanity return sentinels reject at ordinary caller precheck (`>0` required), but [empty-sanity fallback](../production/city-selection.md#task-1u-current-unit-selection) can restore candidates. Logging is NONE for individual numeric terms, PARTIAL for aggregate/rejection outcomes; see [obs007](../logging-coverage.md#obs007). None of these records claims that unlogged positive legality passes can be reconstructed.

Source locations below refer to `CvGameCoreDLL_Expansion2/CvUnitProductionAI.cpp` unless another file is given. `B` means local `iBonus`, initially zero; `F` means local input flavor score after root. All `B +=` rows consume the preceding executed version of B and feed the next executed row; early returns skip remaining rows. This explicitly preserves overwrite and floor behavior.

| ID | Source / operation / expression and exact branch | Origin / unresolved input boundaries |
|---|---|---|
| <a id="t001"></a>t001 | Reset: cache[unit]=0; AddFlavorWeights: cache[u]+=UnitFlavor[u,f]*cityLatest[f], all units, skip zero multiplier/null entry | FLAVOR_OBJECT_ROW × FLAVOR_RECIPIENT_LATEST; [flavor contract](../infrastructure/flavors.md#task-1u-current-unit-flavor-contracts) |
| <a id="t002"></a>t002 | GetWeight: barbarian owner returns 1, else cached weight | CODE_CONSTANT / stored cache |
| <a id="t003"></a>t003 | RecommendUnit: role<=NO_UNITAI → NO_UNIT; enumerate unit IDs; require role membership, allowed resource flag, canTrain with continue-current parameter | Unit_AITypes, Units.ResourceType, native legality |
| <a id="t004"></a>t004 | RecommendUnit: raw cache==0 → sum all object flavor coefficients; duration-transform; keep >0; stable descending sort; first or NO_UNIT | No personality multiplier in fallback; deterministic top pick, unit enumeration breaks equal-weight ties; no sanity here |
| <a id="t005"></a>t005 | Sanity: B=0; input<1→SR_IMPOSSIBLE; F=sqrti(10*input); null entry→SR_IMPOSSIBLE | root + CODE_CONSTANT; input is wrapper/cache/caller value, not always flavor-only |
| <a id="t006"></a>t006 | !free && purchase requires IsCanPurchase(true,true,unit,...,GOLD); !free && !purchase && puppet rejects; !free && siege && !combat rejects | LEGALITY / puppet / siege; free does not bypass all later gates |
| <a id="t007"></a>t007 | buildings<2 && !siege && !purchase→SR_STRATEGY; any globally trainable allowed class that is upgrade of candidate→SR_STRATEGY | Building count and GetUnitClassTrainingAllowedAnywhere producer unresolved |
| <a id="t008"></a>t008 | !siege&&!free, combat&&!noMaintenance&&!trade: avg=unitMaintenance/max(1,totalUnits); bankruptcyTurns(avg)<9 rejects, else <17 B-=avg*25 | Treasury expense/bankruptcy producer unresolved |
| <a id="t009"></a>t009 | Combat+garrison+nonair requires at least one ring0..before ring3 valid empty combat plot of matching land/water domain | placement LEGALITY; ring constants and native move predicate |
| <a id="t010"></a>t010 | explorers=GetNumUnitsWithUnitAI(EXPLORE,true,true); land/sea=military count+combat production; subtract current default-role explorer or combat domain if !purchase; total=land+sea before land-=explorers | Counts include production; different count populations must be retained |
| <a id="t011"></a>t011 | NeedsSupply=(melee>0\|\|ranged>0)&&!NoSupply; reject land(nonexplore)/sea/explore when respective count>=recommended count | Recommended manager contracts in managers.md; unrelated to an actual supply number at this stage |
| <a id="t012"></a>t012 | !free&&minor&&needsSupply: total>max(4,(era+3)*max(1,cities)) rejects; sea<=2 B+=max(0,300-sea*100); sea<recommended B+=(recommended-sea)*100, bullied +100, else reject; land analog max(0,800-land*100), deficit*150, bullied+250 | MinorCiv recently-bullied and era/state; caps and deficit terms distinct |
| <a id="t013"></a>t013 | !free&&combat, landmass tiles<=3, land+land garrison+!operation→SR_USELESS | Landmass and garrison; commented inland-sea block is inactive source |
| <a id="t014"></a>t014 | Nonminor: unit ResourceType exists → available(false)>0 B+=5*available else impossible; nonspaceship + pursuing/close spaceship + aluminum requirement>0 + available<=remaining spaceship+core-city need rejects | Units/resource entry + diplomacy + aluminum demand producers unresolved |
| <a id="t015"></a>t015 | Nonminor nonspaceship with ResourceType: B+=max(40,(available-required)*40); invested class B+=500 | Distinct from t014; resource semantics follow getter, not inferred strategic classification |
| <a id="t016"></a>t016 | Nonminor CITY_SPECIAL: count(true), subtract current matching role when !purchase; armies=land/6; if count<armies B+=2000*max(3-count,1), operation +10000 | Integer division; role count/default role |
| <a id="t017"></a>t017 | Nonminor !free city-attack-support&&!operation: bombardCount(true)<sameRoleCount(false) rejects; else B+=10*(5-sameRoleCount) | Negative addition allowed |
| <a id="t018"></a>t018 | Nonminor suicide: nukeDamage>0 +100; else ranged>0 && existingNukes>0 -50; else +25 | Units fields/runtime nuke count |
| <a id="t019"></a>t019 | Nonminor policy-unlocked OR move-after-purchase: surplus=(gold-purchaseCost)/d, d=10 combat war,25 combat peace,50 civilian; positive surplus B+=min(cap,surplus), cap=250/200/150 | Runs even for training; purchase price producer unresolved |
| <a id="t020"></a>t020 | Nonminor carrier: !operation&&!NeedAirCarriers rejects; land explorer B+=positive(recommended-count)*500 | Minor carrier test nested in nonminor block is unreachable; helper need contract unresolved |
| <a id="t021"></a>t021 | Nonminor sea combat requires ocean connection; deficit=(recommended-sea); positive deficit gift-unit trait +75; deficit*=max(1,era); positive&&!barbarian deficit*=5 if naval critical else 2 if naval need; warValue=sum(4 unfriendly matching war-domain,2 other matching,1 other domain), skip minors but divide by max(1,all war players); overall SEA war +10; positive warValue multiplies deficit; B+=deficit*30 | MANAGER_STATE/TRAIT_POLICY_RELIGION; exact domains/count divisor matter |
| <a id="t022"></a>t022 | Nonminor land combat: deficit=(recommended-land); positive gift trait +150; era multiply; positive&&!barbarian warValue same domain rules/divisor as t021, overall LAND +15; default DEFENSE/ATTACK, or COUNTER only with !AI_UNIT_PRODUCTION, add 2 per local unassigned settler or 1 assigned settler; positive warValue multiply; B+=deficit*30 | Gate changes COUNTER treatment; no operation exemption from force caps |
| <a id="t023"></a>t023 | Nonminor air: bomber*2>fighter*3 rejects bomber; converse rejects fighter; accepted fighter/bomber B+=2000+(maxAir-teamAirCount(true))*100; other air +1000 | Role balance distinct from native air-capacity gate |
| <a id="t024"></a>t024 | Nonminor (land interceptRange>0)\|\|baseLandAirDefense>20: each valid neighboring/at-war major with air>0 adds cities if AA<cities and adds cities if theirAir>=ourAir; B+=need*50 | Player validity/proximity/AA producer unresolved |
| <a id="t025"></a>t025 | Nonminor meleeCombat>0 + active GS_CONQUEST B+=50; positive unit-class productionModifier B+=modifier/5 | Not city/latest flavors; direct economic strategy / production modifier |
| <a id="t026"></a>t026 | Nonminor VP messenger: no valid minor met, waiting local messenger, or count(true)>3 rejects; influence=sum unit/player/city free promotion mission influence; NEED_DIPLOMATS ×2 else CRITICAL ×3 else reject; VP CS-alliance paper>0 ×2; B+=influence | Promotion DB and existing state; ordinary need branch takes priority over critical |
| <a id="t027"></a>t027 | Nonminor spaceship part: nonhuman city-production AI rejects (separate spaceship controller); remaining GS_SPACESHIP +10000 else1000; closeVictory +10000 else2500; positive city space modifier ×100 added; B<=0 overwritten1 | Explicit direct-controller boundary; not ordinary AI generic training |
| <a id="t028"></a>t028 | Nonminor meleeCombat>0 valid state-religion beliefs: faithKills/5 for ATTACK/FAST; enemyCityModifier for ATTACK/RANGED/SKIRMISHER/FAST/BOMBARD; friendlyCityModifier for DEFENSE/COUNTER; own lands (otherReligion+general)*2/3 for defense roles; their lands same for attack roles; sum positive yieldKills[y]/5; B+=religiousTotal | Beliefs table effects/validity and role membership; changed since release anchor |
| <a id="t029"></a>t029 | Nonminor trade: population<=4 rejects; B+=land/seaTradePriority*10; war -100; diplomat trait +750 else700 | Trade priority producer unresolved |
| <a id="t030"></a>t030 | Nonminor unit properties each independently +100: goldenAgeTurns, beakerTurns, cultureBoost, messenger role, baseGold, buyCS, baseHurry, general, admiral, greatWork; each adds further100 for matching trait family | Matches respectively tourism/expansionist; nerd; tourism; diplomat; diplomat; diplomat; smaller/warmonger; expansionist/warmonger; diplomat/warmonger; tourism. Do not collapse simultaneous properties |
| <a id="t031"></a>t031 | Settler: foodTurns<=1 rejects; ENOUGH_EXPANSION rejects; city ENOUGH_SETTLERS rejects; local settler rejects; E=GS-adjusted EXPANSION; positive settleQuality(bestPlot) added; earlyExpansion+100; continentFeeder+50; expansionWLTKD+10; empireUnhappy-10; capital&&cities>2 -25+capitalSettlerModifier; E<=0 rejects; E+=skippedSettlers*10; B+=E*23 | GS layer plus direct manager/site/trait effects; best settle plot quality unresolved |
| <a id="t032"></a>t032 | Nonminor archaeologist: !NEED_ARCHAEOLOGISTS rejects; count(true)<=0 +5000; cultureVictory +5000; digTourism>0 +2500; each artifactYield[y]>0 +500; break above CULTURE_LOCAL when !JFD | DB/strategy/trait/runtime; JFD extends yield iteration |
| <a id="t033"></a>t033 | Workboat: existing tactical zone nonfriendly rejects; reachable PT_WORKER_SEA_UNIT_SAFE range12; need subtracts every matching-role unit and other-city production (includes own when purchase); eligible owned unimproved needed-resource plots with nonrazing owner increment; bonus resources require owning/effective city work range; closest=min path length; need<=0 rejects; training B+=1000*need*(localPop+era), purchase B+=1000*need*(capitalPop+era)-closest | Pathfinding/resource-improvement predicates unresolved; unit decrement loop has no explicit owner filter |
| <a id="t034"></a>t034 | Worker: nonfriendly tactical zone or local waiting worker rejects; missing=citiesNeedingImprovements+1-count(true); scale=missing>2?3:1; city ENOUGH rejects; WANT B+=200*missing*scale; NEED B+=500*missing*scale | WANT/NEED additions independent, not else branches |
| <a id="t035"></a>t035 | Nonminor combat: matching overall war domain B+=allEnemies.size()*100; major-war bAtWar: combat +threat, civilian -threat; combat+operation+skippedOps>0 B+=skippedOps*100 | Threat and war classifications separate; bAtWar excludes minor-only wars |
| <a id="t036"></a>t036 | Nonminor combat && cities>1: best city for unitcombat +25*cities; independently best city for domain +25*cities | GetBestMilitaryCity producer unresolved; both bonuses may apply |
| <a id="t037"></a>t037 | Nonminor combat promotion loop: trait free unitclass +100, trait free unitcombat +10, player free promotion +10; stop after accumulated>=100; B+=sum; civilization class override +100 | Not capped exactly100: break after additions; unique bonus has no combat guard inside nonminor block |
| <a id="t038"></a>t038 | Nonminor combat: operation +500; rangedStrength>0 adds rangedStrength; underrepresented default role +200; land lacking land garrison +25 | Direct unit strength and derived composition, not flavor |
| <a id="t039"></a>t039 | LandCount<=cities*2 && land candidate: combat+300 else-300; seaCount<=effectiveCoastalCities && sea: combat+300 else-300; siege combat+500 else-500 | Runs outside nonminor guard |
| <a id="t040"></a>t040 | Combat: ERADICATE_BARBARIANS +250 else CRITICAL +500; combat&&!purchase current same unit war+100 else peace+50, other current combat unit -100 | Else priority matters; current-production score mutation precedes city selector inertia |
| <a id="t041"></a>t041 | Every positive YieldOnCompletion[y] contributes yield*1 to B; free && B<=F overwrites B=F; purchase+combat+siege +250 | DB unit completion yields; free result normally at least 2F after final addition, not merely F |
| <a id="t042"></a>t042 | Combat&&AI_UNIT_PRODUCTION: matching default role NEED +100 else ENOUGH rejects SR_BALANCE; roles RANGED/BOMBARD/SKIRMISHER/FAST/ATTACK_SEA/ASSAULT_SEA/SUBMARINE/ATTACK_AIR/DEFENSE_AIR | Strategies ARCHER/SIEGE/SKIRMISHER/MOBILE/NAVAL_MELEE/NAVAL_RANGED/SUBMARINE/BOMBER/FIGHTER; ATTACK_SEA ENOUGH rejection is commented out; no operation/free exemption |
| <a id="t043"></a>t043 | B<0→SR_UNKNOWN even if F+B positive; otherwise F+=B; occupied&&!NoOccupiedUnhappiness F/=5; return max(1,F) | Final negative-bonus gate, occupation division then floor. Old list omitting SR_UNKNOWN was incomplete |

#### Prior-pass unresolved leaves (resolved/bounded by Task 1U-B)

This table enumerates direct sanity branches, not complete transitive provenance. The initial pass left loader/data provenance, personality/strategy transitions, best-city, finance, role diversity, tactical/site/trade/resource/aluminum/threat and purchase inputs unresolved. The Task 1U-B sections close or explicitly bound these former leaves at named source contracts. The current disposition of these former gaps is the Task 1U-B p001–p016 producer/legality/flavor contracts below; untouched historical scope remains PARTIAL. Native player/plot legality and Lua vetoes are shared dependencies, not reconstructed from prerequisites. Non-unit competitor scores remain explicitly unresolved at the shared selector owner.

Completeness search found additional callers: `CvAdvisorRecommender.cpp:96`, `CvPolicyAI.cpp:3798` (free purchase context), `CvReligionClasses.cpp:6974,7496`, `CvEconomicAI.cpp:3246`, `CvMilitaryAI.cpp:576,589`, `CvProcessProductionAI.cpp:444`, and ChooseHurry. Their existence is VERIFIED_IN_SOURCE; full per-caller parameter/legality/application provenance is **not yet mapped**, particularly process scoring which consumes sanity and can compete against units. This was the prior pass's completion blocker; the Task 1U-B caller table below now classifies every current call-site family.

#### Current native training gates and application boundaries

Same snapshot/pass as t001–t043; source `CvCity.cpp:8642–8808`, `CvPlayer.cpp:canTrainUnit`14033–14330. All gate outputs here are LEGALITY with DB_VALUE/DB_DEFINE/TRAIT_POLICY_RELIGION/RUNTIME_STATE parents; their deep shared helpers/effective profile remain PARTIAL. Candidate calls use visible=false, ignoreCost=false, purchase=false and continue only for currently producing unit. Application pushOrder calls canTrain with default continue=false after queue clearing, so selection legality is not an application guarantee.

City gates in order: valid entry; player eligibility (city allowed-training class can bypass tech); reject locally trainable upgrades; annexable puppet requires VP work-rate noncombat; purchase-only blocks training; AI nonbarbarian supplied combat requires unitsToSupply<unitsSupplied; Zulu replacement; settlers minimum CITY_MIN_SIZE_FOR_SETTLERS; VP maximum oversupply floor via MAX_UNIT_SUPPLY_PRODMOD/PRODUCTION_PENALTY_PER_UNIT_OVER_SUPPLY; required building classes; team air count<city capacity; plot.canTrain; Lua CityCanTrain test-all veto.

Player gates: valid class; trait NoTrain; gift-only unless barbarian; civilization unit mapping/class replacement; cost!=-1; ResourceType total>0 except barbarian; war-only major war; founders major-only/no-annexing/OCC-human restrictions; policy requirement; NO_RELIGION blocks founder/spreader/heresy units; DEFAULT_MAX_NUM_BUILDERS cap for land workers; AND tech requirements unless override, plus obsolete-tech rejection; spaceship victory validity/project cap/count including making with continue decrement. For !testVisible: unhappy settlers if VERY_UNHAPPY_CANT_TRAIN_SETTLERS; prerequisite project; HasResourceForNewUnit (quantity contract unresolved); global/team/player/per-city class limits with making/continue; no-nukes/nukes validity and league prohibition; special-unit validity; trade slots/routes; Lua PlayerCanTrain veto. This bounds meaningful legality without claiming every plot/resource/league/trade internal predicate decomposed.

Application/creation findings belong to [queue owner](../../mechanics/production/queue-and-creation.md#task-1u-current-unit-queue-and-creation). Ordinary completion does not call the explicit promised-slot finish wrapper in the inspected path. Created units can receive explorer roles, so subsequent reserve suitability can differ from requested/default role. Detailed action selection remains deferred.

### Task 1U-B source and consumer closure

Authoritative source src-20261029-vp-548 / audit-20261029-task1u-b. All **43 stable records t001–t043** above retain their IDs and expressions: entire UnitProductionAI.cpp/.h is materially unchanged from prior pass and selected 5.4.8 bodies were inspected. They are grouped ordered records, not a claim there are only43 elementary arithmetic operations. Current upstream read of each term resolves through [producer contracts](../strategies/managers.md#task-1u-b-producer-contracts-on-548), [flavor lifecycle](../infrastructure/flavors.md#task-1u-b-flavor-lifecycle-closure), legality contract below and [operation lifecycle](operation-demand.md#task-1u-b-lifecycle-closure-on-vp-548). Prior c285a18 is comparison evidence, not authority. Direct scorer branch inventory is closed; transitive whole-engine/independent-decision provenance remains bounded as described, and full city-choice provenance remains partial.

Exact object origins: UnitClasses::CacheResults consumes Units scalar Combat/RangedCombat/Domain/DefaultUnitAI/Class/CombatClass/ResourceType/NoSupply/NoMaintenance/Trade/CityAttackOnly/Suicide/NukeDamageLevel/PolicyType/MoveAfterPurchase/AirInterceptRange/BaseLandAirDefense/GoldenAgeTurns/BaseBeakersTurnsToCount/BaseGold/BaseHurry/CultureBoost and referenced project/role IDs. `CityAttackOnly` loads IsCityAttackSupport (do not invent CityAttackSupport column). Keyed tables: Unit_Flavors.Flavor; Unit_ResourceQuantityRequirements.Cost; Unit_YieldOnCompletion.Yield; Unit_FreePromotions.PromotionType; Unit_ClassUpgrades.UnitClassType; Unit_AITypes.UnitAIType. Getter arrays default according to loader; GetFlavorValue null0, GetUnitAIType nullfalse, resource requirement null−1. IsGreatWorkUnit scans named unit great-work entries; it is not a single bool column. Promotion mission influence loads promotion data; free-promotion membership comes separately from unit, player and city. Belief exact current getters/roles and integer 2/3 remain t028, not the legacy renamed methods.

Term input edges: t007→rules allowed-training state; t008→p004/005; t009→p016 placement; t010→p016 counts; t011/012/020–022→p001/002/003 plus p014 trait; t014/015→p012/013; t016–019→DB/runtime counts/p015; t023/024→role counts and tactical/diplomacy interface; t025→p014; t026→promotion effects/strategy state/p012 paper; t027→p013 and independent spaceship controller; t028→p014 belief validity/rows; t029→p008; t030→p014 classifications; t031→flavor f006+p009/strategy flags/skipped counter; t032→p014; t033/034→p011/p016 improvement-need; t035→p010/war state; t036→p007; t037/038→p014/p006; t039–043→prior B versions, read-time counts/occupation/control and object rows. Literals remain CODE_CONSTANT, no undocumented tunable weight is inferred.

#### All recommender/sanity call-site dispositions

Current-source `rg RecommendUnit|CheckUnitBuildSanity` across all gameplay C++ produced the following complete call-site families; definitions are not callers. Parameters shown are operation/purchase/free (defaults false).

| Caller / current source | Classification / unit-side contract |
|---|---|
| CityStrategyAI914/932 normal | IN_SCOPE_CORE: op+army(true,false,false), generic(false,false,false); shared competition/queue |
| CityStrategyAI1332/1344/1355 hurry | IN_SCOPE_INTERFACE: op(true,true,false), army/generic(false,true,false); candidate currency differs from gold predicate inside sanity; no queue implied |
| City34181/34185 GetUnitForOperation | IN_SCOPE_CORE: requested primary then secondary role; recommendation only |
| City15637/15641/15645/15740 CheckForOperationUnits | IN_SCOPE_CORE: primary/secondary; purchase(true,true,false) and short build(true,false,false), constant100; direct commitment distinction |
| City15795 army purchase | IN_SCOPE_INTERFACE: (true,true,false), constant100; acquisition/result plus later recruitment |
| MilitaryAI2779/2782 | IN_SCOPE_CORE: required open-slot primary/secondary recommendation |
| MilitaryAI576/589 BuyEmergencyUnit | IN_SCOPE_INTERFACE: requested role; (false,true,false),100; gold budget priority AI_GOLD_PRIORITY_UNIT then faith fallback, native PurchaseUnit result |
| EconomicAI3246 | IN_SCOPE_INTERFACE: hurry-selected unit, (true,true,false),100; investments bypass creation; successful purchase resets demand counters, not exact promise |
| ReligionClasses6974 | IN_SCOPE_INTERFACE: faith hurry military purchase, repeats (false,true,false),100 despite faith context; matches operation/army unit or other military purchase conditions; acquisition/reserve feedback |
| ReligionClasses7496 | IN_SCOPE_INTERFACE: capital RecommendUnit(ATTACK,true), then per-city faith-native legality/net income/supply gate; shared recommendation no final city competition |
| ProcessProductionAI444 | IN_SCOPE_CORE: capital unit sanity for league reward class proxy1500, (false,false,false); [process proxy contract](../production/city-selection.md#task-1u-b-selector-and-process-interface-closure) |
| PolicyAI3798 | ADJACENT_DEFERRED strategic policy valuation interface: granted unit, (false,true,true),10; does not queue unit. Free does not skip every sanity gate; policy choice internals excluded |
| AdvisorRecommender96 | NON_AI/PRESENTATION_ONLY recommendation scoring using (false,false,false); no automatic training/acquisition ownership |

#### Structured native legality contract (5.4.8)

LEGality result is bool; a failed pre-enumeration native gate removes candidate before any sanity log. City8642–8808→Player::canTrainUnit14033–14330→Plot::canTrain14261–14366; exact parameters are preserved by caller. Table links existing source-grounded predicates, not UI guesses at permission.

| Gate family / owner | Input contract / variant / failure and observability |
|---|---|
| Entry/civilization/class/player | Valid entry/class; trait NoTrain; gift-only; civilization replacement mapping; production cost; war-only; founders major/no-annexing/OCC; policy/religion option. Fails false; no per-candidate native eligibility log |
| Tech/allowed-training/upgrade | Units prereq/AND/obsolete tech; city allowed class may bypass tech; locally/globally permitted upgrade classes alter legality/sanity separately; source entries/rules state, not score flavors |
| Resource | ResourceType total and HasResourceForNewUnit p012; UNITS_RESOURCE_QUANTITY_TOTALS changes total requirement branch; continue affects held resources, purchase sets continue=false; separate aluminum scoring reservation |
| Counts/supply/city | Global/team/player/per-city unit-class max including making; supplied AI combat hard cap; settlers city minimum/very unhappy Define; air capacity/team count; city prerequisite buildings; puppet/workrate/VP; purchaseOnly. Failed predicate false; normal application clears queue then rechecks without continue flag |
| Domain/plot | Plot::canTrain: prereqResources requires water-neighbor area resource for sea or land area resources; sea city requires coast/minArea with VP canals flag; land min landmass size; outside-city domain/water/minArea checks. No hidden score contribution |
| Game/native extensions | Victory validity/project caps; no-religion, OCC, no nukes/nukes validity, league nuclear prohibition; special-unit validity/trade capacity+routes; Lua PlayerCanTrain/CityCanTrain test-all veto, registered listener state UNRESOLVED_EXTERNAL |
| Purchase boundary | IsCanPurchase30668: puppet exceptions (trait/unit/city), resistance/raze/placement when testing cost; GOLD canTrain(purchase=true), price>=0, investment not already applied, gold, civilian/combat cooldown and purchase-required building classes. FAITH: price>0, religion/enhancement/belief/era unlock, native training, domain/trait exemptions, local/global cooldown and faith balance; some specific-faith branches return early. Native purchase behavior is separate from sanity's fixed GOLD test |

Complete loaded ruleset, script listener results and live legality are UNRESOLVED_EXTERNAL; source contract is sufficient for candidate exclusion logging. Broader purchase allocation, policy decisions and unit movement remain outside this audit.

Additional candidate semantics: generic cache<=0 prevents enumeration even if a later direct sanity bonus would be large; recommendation fallback applies only cache==0, not negative. Operation primary role recommendation is compared internally only among that role's candidates; secondary runs only if NO_UNIT, not after the recommended primary later fails sanity. Unit object coefficients can therefore matter as candidate gates independently of how small the root-scaled base is in the final score.

VP 5.4.8 `sqrti` conversion above is VERIFIED_IN_SOURCE at `7307aefdf985a4f401a7996a896283557b896e2b`. A float32 reference-model witness was STATIC_VALIDATED; native C++ compilation and game runtime behavior were not tested. This clarification asserts no overflow safety or gameplay change.
