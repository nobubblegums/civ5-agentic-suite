-- Pagination adapter; source/notice details: helper-sources.json.
local function page(a,f)
 table.sort(a,function(x,y)return x.id<y.id end)
 local o,more,last={},false,P.after
 for _,v in ipairs(a) do if v.id>P.after then
  if #o==P.limit then more=true;break end
  local r=f(v.v);r.id=v.id;o[#o+1]=r;last=v.id
 end end
 return {schema=1,turn=Game.GetGameTurn(),player=P.player or Game.GetActivePlayer(),city=P.city,unit=P.unit,items=o,more=more,next_after=more and last or nil}
end
