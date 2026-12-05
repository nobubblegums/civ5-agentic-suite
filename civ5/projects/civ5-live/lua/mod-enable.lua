local status=Modding.CanEnableMod({{P.mod_id,P.version}})
assert(status[1]==0,"game reports this mod cannot be enabled")
EnableMod(P.mod_id,P.version)
return {requested=true, id=P.mod_id, version=P.version}
