assert(P.discard==true,"explicit discard=true is required")
if ContextPtr:IsHidden() then UIManager:QueuePopup(ContextPtr,PopupPriority.InGameMenu) end
OnMainMenu()
OnYes()
return {requested=true}
