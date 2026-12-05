local u=assert(UI.GetHeadSelectedUnit(),"no selected unit")
assert(u:GetOwner()==id and u:GetID()==P.unit,"selected unit mismatch")
assert(GameInfo.Units[u:GetUnitType()].Type=="UNIT_SETTLER","ordinary settler required")
local n=0
for v in p:Units() do if v:IsSelected() then n=n+1 end end
assert(n==1,"group selection not supported")
local plot=u:GetPlot()
local action
for i=0,#GameInfoActions do
 local a=GameInfoActions[i]
 if a and a.Type=="MISSION_FOUND" then
  assert(not action,"ambiguous founding action")
  assert(a.Visible and Game.CanHandleAction(i,plot,true) and Game.CanHandleAction(i,plot,false),"founding action unavailable")
  assert(a.SubType==ActionSubTypes.ACTIONSUBTYPE_MISSION and a.MissionType==MissionTypes.MISSION_FOUND,"unexpected founding metadata")
  assert(a.ConfirmCommand==false and a.InterfaceModeType==-1,"founding needs unresolved follow-up")
  action=i
 end
end
assert(action,"founding action absent")
local x,y=u:GetX(),u:GetY()
Game.HandleAction(action)
return {player=id,unit=P.unit,x=x,y=y,action=action,mission="MISSION_FOUND",turn=Game.GetGameTurn()}
