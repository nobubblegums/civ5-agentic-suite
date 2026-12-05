assert(ContextPtr:GetID()=="ModdingGameSetupScreen","not the modded setup")
assert(not Controls.StartButton:IsDisabled(),"start disabled")
assert(not Path.UsesExtension(PreGame.GetMapScript(),".Civ5Map"),"scenario requires its own recipe")
if type(OnStart)=="function" then OnStart()
else
 PreGame.SetPersistSettings(false)
 PreGame.SetLoadWBScenario(false)
 Events.SerialEventStartGame()
 UIManager:SetUICursor(1)
end
return {requested=true}
