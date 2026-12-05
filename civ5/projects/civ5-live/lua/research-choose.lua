local row=assert(GameInfo.Technologies[P.tech],"unknown technology Type")
assert(row.Type==P.tech and p:CanResearch(row.ID),"technology not currently legal")
assert(p:GetNumFreeTechs()==0,"free-tech choice is separate from normal research")
Network.SendResearch(row.ID,0,-1,false)
return {requested=row.Type,id=row.ID,player=id,turn=Game.GetGameTurn()}
