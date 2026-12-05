local u=UI.GetHeadSelectedUnit()
local c=UI.GetHeadSelectedCity()
return {schema=1,player=Game.GetActivePlayer(),turn=Game.GetGameTurn(),city_screen=UI.IsCityScreenUp(),interface_mode=UI.GetInterfaceMode(),unit=u and {id=u:GetID(),owner=u:GetOwner(),type=GameInfo.Units[u:GetUnitType()].Type},city=c and {id=c:GetID(),owner=c:GetOwner(),name=c:GetName()}}
