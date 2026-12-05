local w,h=Map.GetGridSize();assert(P.x<w and P.y<h,"plot out of bounds");local q=assert(Map.GetPlot(P.x,P.y),"plot unavailable")
return {x=P.x,y=P.y,owner=q:GetOwner(),plot_type=q:GetPlotType(),terrain=q:GetTerrainType(),feature=q:GetFeatureType(),resource=q:GetResourceType(),quantity=q:GetNumResource(),improvement=q:GetImprovementType(),route=q:GetRouteType()}
