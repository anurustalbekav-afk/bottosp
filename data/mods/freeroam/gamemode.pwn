// Freeroam Pro - sample SA-MP gamemode shipped with bottosp.
// Compiled per-purchase with a generated ip_lock.inc that pins this gamemode
// to the buyer's server IP via the SA-MP/open.mp 'bind' console var.

#include <a_samp>
#include "ip_lock.inc"

#define COLOR_HELLO  0xC8FFC8FF

main()
{
    print(" ");
    print(" ====================================");
    print("   Freeroam Pro - bottosp build");
    print(" ====================================");
    print(" ");
}

public OnGameModeInit()
{
    SetGameModeText("Freeroam Pro");
    ShowPlayerMarkers(PLAYER_MARKERS_MODE_GLOBAL);
    ShowNameTags(1);
    EnableStuntBonusForAll(0);
    DisableInteriorEnterExits();
    return 1;
}

public OnPlayerConnect(playerid)
{
    SendClientMessage(playerid, COLOR_HELLO, "Welcome to Freeroam Pro!");
    return 1;
}

public OnPlayerRequestClass(playerid, classid)
{
    SetPlayerPos(playerid, 1958.3783, 1343.1572, 15.3746);
    SetPlayerCameraPos(playerid, 1958.3783, 1340.1572, 17.3746);
    SetPlayerCameraLookAt(playerid, 1958.3783, 1343.1572, 15.3746);
    return 1;
}

public OnPlayerSpawn(playerid)
{
    SetPlayerPos(playerid, 1958.3783, 1343.1572, 15.3746);
    GivePlayerWeapon(playerid, 24, 100);
    return 1;
}
