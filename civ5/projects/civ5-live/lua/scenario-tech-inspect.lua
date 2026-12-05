local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local r=assert(GameInfo.Technologies[P.tech],"unknown technology Type")
return {player=P.player,team=p:GetTeam(),tech=r.Type,present=Teams[p:GetTeam()]:IsHasTech(r.ID)}
