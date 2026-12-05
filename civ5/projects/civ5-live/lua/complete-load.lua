if Controls.ActivateButton:IsHidden() or Game.GetPausePlayer()~=Game.GetActivePlayer() then return false end
if type(OnActivateButtonClicked)=="function" then OnActivateButtonClicked()
else
 Events.LoadScreenClose()
 if not PreGame.IsMultiplayerGame() and not PreGame.IsHotSeatGame() then Game.SetPausePlayer(-1) end
 UI.SetDontShowPopups(false)
end
return true
