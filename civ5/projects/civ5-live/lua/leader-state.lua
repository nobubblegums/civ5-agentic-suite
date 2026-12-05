local C=Controls
local o={context=ContextPtr:GetID(),hidden=ContextPtr:IsHidden(),title=C.TitleText:GetText(),message=C.LeaderSpeech:GetText(),turn=Game.GetGameTurn(),player=Game.GetActivePlayer(),root_up=UI.GetLeaderHeadRootUp(),kind="unsupported"}
local clear=true
for _,name in ipairs({"DiscussionDialog","DiploTrade"}) do local c=assert(ContextPtr:LookUpControl("/LeaderHeadRoot/"..name),"child context unavailable");clear=clear and c:IsHidden() end
o.children_hidden=clear
if o.hidden then o.kind="none"
elseif clear and o.root_up and not C.RootOptions:IsHidden() and C.WarConfirm:IsHidden() and not C.BackButton:IsHidden() and not C.BackButton:IsDisabled() then o.kind="leader-root" end
