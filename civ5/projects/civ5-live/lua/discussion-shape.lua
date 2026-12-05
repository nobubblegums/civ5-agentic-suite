local C=Controls;local b=C.BackButton
local k="unsupported"
local n=0;for i=1,11 do if not C["Button"..i]:IsHidden() then n=n+2^i end end
if C.WarConfirm:IsHidden() and C.DenounceConfirm:IsHidden() and C.LeaderPanel:IsHidden() then
 if n==0 and not b:IsHidden() and not b:IsDisabled() then k="ack"
 elseif n==6 and b:IsHidden() and not C.Button1:IsDisabled() and not C.Button2:IsDisabled() and C.Button1Label:GetText()==Locale.ConvertTextKey("TXT_KEY_DIPLO_DISCUSS_YES_WORK_TOGETHER") and C.Button2Label:GetText()==Locale.ConvertTextKey("TXT_KEY_DIPLO_DISCUSS_NO_GO_IT_ALONE") then k="friendship" end
end
