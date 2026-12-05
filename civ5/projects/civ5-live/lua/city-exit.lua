assert(Events.SerialEventExitCityScreen,"city-screen exit event unavailable")
Events.SerialEventExitCityScreen()
return {requested=true,player=Game.GetActivePlayer(),turn=Game.GetGameTurn()}
