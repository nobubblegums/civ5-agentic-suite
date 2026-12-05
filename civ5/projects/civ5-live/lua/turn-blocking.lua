local id=Game.GetActivePlayer();local p=assert(Players[id],"active player unavailable")
local control=assert(GameInfoTypes.CONTROL_ENDTURN,"end-turn control unavailable")
local b=p:GetEndTurnBlockingType()
local name="UNKNOWN_ENDTURN_BLOCKING_TYPE"
for k,v in pairs(EndTurnBlockingTypes) do if v==b and k~="NUM_ENDTURN_BLOCKING_TYPES" then name=k;break end end
return {player=id,turn=Game.GetGameTurn(),turn_active=p:IsTurnActive(),can_end=Game.CanDoControl(control),blocking_type=b,blocking_name=name,notification_index=p:GetEndTurnBlockingNotificationIndex(),ui_can_end=UI.CanEndTurn(),city_screen=UI.IsCityScreenUp()}
