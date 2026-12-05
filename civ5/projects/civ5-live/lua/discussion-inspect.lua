local a={};for i=1,11 do local b=C["Button"..i];if not b:IsHidden() then a[#a+1]={button=i,text=C["Button"..i.."Label"]:GetText(),disabled=b:IsDisabled()} end end
if ContextPtr:IsHidden() then k="none" end
local actions={}
if k=="friendship" then actions.decline={callback="OnButton2",requires_authorization=true}
elseif k=="ack" then actions.back={callback="OnBack",requires_authorization=false} end
return {context=ContextPtr:GetID(),hidden=ContextPtr:IsHidden(),kind=k,title=C.TitleText:GetText(),message=C.LeaderSpeech:GetText(),turn=Game.GetGameTurn(),player=Game.GetActivePlayer(),choices=a,back_hidden=b:IsHidden(),back_disabled=b:IsDisabled(),overlays_hidden=C.WarConfirm:IsHidden() and C.DenounceConfirm:IsHidden() and C.LeaderPanel:IsHidden(),actions=actions}
