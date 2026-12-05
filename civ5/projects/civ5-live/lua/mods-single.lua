assert(not Controls.SinglePlayerButton:IsDisabled(),"selected mods do not support single-player")
OnSinglePlayerClick()
return {requested=true}
