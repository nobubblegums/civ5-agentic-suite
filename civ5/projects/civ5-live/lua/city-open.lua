local id=Game.GetActivePlayer()
local c=assert(Players[id]:GetCityByID(P.city),"owned city unavailable")
assert(not UI.IsCityScreenUp(),"city screen already open")
UI.DoSelectCityAtPlot(c:Plot())
return {requested=true,player=id,city=c:GetID(),turn=Game.GetGameTurn()}
