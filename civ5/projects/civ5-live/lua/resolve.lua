local id=GameInfoTypes[P.name]
assert(type(id)=="number" and id>=0,"unknown GameInfoTypes name")
return {name=P.name, id=id}
