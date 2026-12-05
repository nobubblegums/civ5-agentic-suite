assert(not Game.IsNetworkMultiPlayer() and Game.GetGameTurn()==P.turn and Game.GetActivePlayer()==P.player and C.TitleText:GetText()==P.title and C.LeaderSpeech:GetText()==P.message,"dialog changed")
local e={hidden=true}
if P.action=="decline" then
 assert(k=="friendship" and P.authorize_decline,"unauthorized decline")
 OnButton2();e={kind="ack",title=P.title,turn=P.turn,player=P.player}
else assert(k=="ack","no safe Back");OnBack() end
return {observe={},expected=e}
