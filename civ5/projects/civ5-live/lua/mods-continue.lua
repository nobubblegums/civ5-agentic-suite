assert(#Modding.GetEnabledModsByActivationOrder()>0,"no mods selected; refusing an unmodded start")
OnNextButtonClicked()
return {requested=true}
