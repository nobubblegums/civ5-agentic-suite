assert(not Game.IsNetworkMultiPlayer(),"single-player only")
assert(o.kind=="leader-root" and o.turn==P.turn and o.player==P.player and o.title==P.title and o.message==P.message,"leader dialog changed or blocked")
OnReturn()
return {observe={},expected={hidden=true,root_up=false}}
