local id=Game.GetActivePlayer()
local u=assert(UI.GetHeadSelectedUnit(),"no selected unit")
assert(u:GetOwner()==id,"selected unit not owned")
assert(P.unit==nil or P.unit==u:GetID(),"requested unit not selected")
local out,more,last={},false,P.after
for i=P.after+1,#GameInfoActions do
 local a=GameInfoActions[i]
 if a and a.Visible and Game.CanHandleAction(i,u:GetPlot(),true) then
  if #out==P.limit then more=true;break end
  local shown=u:MovesLeft()>0 or a.SubType==ActionSubTypes.ACTIONSUBTYPE_PROMOTION or a.Type=="COMMAND_CANCEL" or a.Type=="COMMAND_STOP_AUTOMATION"
  local r={id=i,type=a.Type,subtype=a.SubType,visible=true,displayed=shown,handleable=Game.CanHandleAction(i,u:GetPlot(),false),confirm_command=a.ConfirmCommand,identifiers={},follow_up=a.ConfirmCommand and "confirmation" or (a.InterfaceModeType>=0 and "interface-mode" or "unknown")}
  for _,k in ipairs{"MissionType","MissionData","CommandType","CommandData","InterfaceModeType","AutomateType"} do local v=a[k];if v and v>=0 then r.identifiers[k]=v end end
  if P.detailed then
   local m={}
   for k,v in pairs(a) do local t=type(v);if t=="string" or t=="number" or t=="boolean" then m[k]=v end end
   r.metadata=m
  end
  out[#out+1]=r
  last=i
 end
end
return {schema=1,turn=Game.GetGameTurn(),player=id,unit=u:GetID(),scope="UI selection",items=out,more=more,next_after=more and last or nil}
