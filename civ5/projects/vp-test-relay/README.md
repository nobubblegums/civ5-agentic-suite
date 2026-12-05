# Vox Populi Civ5 Test Relay

`vp-test-relay` is the single authenticated Windows-side API used by WSL Codex
for FireTuner Lua, whitelisted Civ V logs, and fixed Civ V lifecycle actions.
It does not expose arbitrary paths, URLs, processes, shell commands, or launch
arguments.

## Windows startup

Run this from CMD or Explorer:

```cmd
start-vp-relay.cmd
```

The launcher finds Conda and runs `vp-ap` without activating it or using the
Windows `py` launcher. On first use, or when the saved token/install settings
are incomplete, it runs setup and stores configuration at:

```text
%LOCALAPPDATA%\vp-test-relay\relay.json
```

Paste the existing WSL token at the hidden prompt. If no WSL token exists,
leave it blank to generate one; setup prints that new token once so it can be
saved to `~/.config/vp-test/token` in WSL. The token is never printed by normal
relay startup. Setup verifies the configured Civ V install directory locally;
the default is based on the installation directory reported by the proven
FireTuner session, and setup prompts for the directory if it cannot find a
known Civ V executable there.

If setup generated a token, create the WSL token file once:

```bash
mkdir -p ~/.config/vp-test
printf '%s\n' '<one-time-token>' > ~/.config/vp-test/token
chmod 600 ~/.config/vp-test/token
```

The local config defaults to FireTuner and port `8765`. At startup, the relay
discovers IPv4 addresses on active Hyper-V virtual Ethernet adapters whose
friendly name starts with `vEthernet (` and contains the `WSL` marker. It
requires exactly one matching adapter with a usable address; if none or multiple
are found, it binds to `127.0.0.1` and logs a warning rather than listening on
other interfaces. A Preferred address is chosen when available. Set
`VP_RELAY_BIND` or a numeric `bind` value in the local config for an explicit
debugging override. FireTuner remains fixed to `127.0.0.1:4318`.
An existing config produced by the previous pinned-address setup is migrated
by `start-vp-relay.cmd`; setup reuses its saved token and install directory.

`configure-vp-relay.cmd` reruns the one-time setup. `VP_RELAY_CONFIG_PATH` can
select another trusted local config file for development. Environment
overrides take precedence over local config, which takes precedence over the
defaults:

| Environment variable | Local config key | Default | Purpose |
|---|---|---|---|
| `VP_RELAY_BACKEND` | `backend` | `firetuner` | `firetuner` or explicit compatibility backend `bridge` |
| `VP_RELAY_BIND` | `bind` | `auto` (`vEthernet (WSL)`) | Numeric local listener address, or `auto` |
| `VP_RELAY_PORT` | `port` | `8765` | HTTP listener port |
| `VP_RELAY_TOKEN` | `token` | none | Development override for the persistent bearer token |
| `VP_BRIDGE_URL` | `bridge_url` | `http://127.0.0.1:5000` | Used only when bridge is explicitly selected |
| `VP_CIV5_LOG_DIR` | `log_dir` | Current user's Civ V Logs folder | Optional local log directory override |
| `VP_CIV5_INSTALL_DIR` | `civ5_install_dir` | Detected/default Steam install | Trusted local process identity root |
| `VP_RELAY_MAX_RESPONSE_BYTES` | `max_response_bytes` | `65536` | Maximum complete JSON body for each log read |

No automatic FireTuner-to-bridge fallback exists. A non-loopback bind requires
a bearer token. Lifecycle endpoints require bearer authentication even on
loopback. The relay never logs token values.

## WSL use

The `vp-live-test` helper discovers the Windows host from WSL's default IPv4
route, reads `~/.config/vp-test/token` when `VP_RELAY_TOKEN` is absent, and
uses only port `8765`:

```bash
~/civ5/projects/vp-test-relay/vp-live-test health
~/civ5/projects/vp-test-relay/vp-live-test states
~/civ5/projects/vp-test-relay/vp-live-test lua '{"script":"return Game.GetGameTurn()"}'
~/civ5/projects/vp-test-relay/vp-live-test logs lua
~/civ5/projects/vp-test-relay/vp-live-test game status
```

Lua requests accept the existing API:

```json
{"script":"return Game.GetGameTurn()"}
```

FireTuner also accepts an exact current state name or a current numeric ID:

```json
{"state":"Main State","script":"return 2 + 2"}
{"state_id":245,"script":"return Game.GetGameTurn()"}
```

State IDs are dynamic; discover them with `GET /firetuner/states`. Omitting a
selector continues to target the exact `InGame` context. FireTuner errors keep
the existing structured response shape. The bridge backend remains available
only when explicitly selected with `VP_RELAY_BACKEND=bridge`.

## Fixed game lifecycle API

All four routes require a bearer token. Start/stop/restart requests must be
bodyless and do not accept query parameters:

| Request | Behavior |
|---|---|
| `GET /game/status` | Bounded status: configured/running/starting, current lifecycle operation, FireTuner connection and `InGame` availability |
| `POST /game/start` | Start the configured Civ V Steam app if it is not already running |
| `POST /game/stop` | Send `WM_CLOSE` to the configured Civ V process; after 25 seconds, terminate only a still-running process whose executable name and image path match the trusted local install |
| `POST /game/restart` | Serialize stop, bounded shutdown, then launch |

The launch target is fixed in code to Steam App ID `8930` using the registered
`steam://run/8930` URI, confirmed as [Sid Meier's Civilization V on Steam](https://store.steampowered.com/app/8930/Sid_Meiers_Civilization_V/).
The relay checks only `CivilizationV.exe` and `CivilizationV_DX11.exe` under the
trusted install directory saved locally. It keeps PIDs and paths internal and
does not return a process list. Launch uses only the fixed Steam protocol URI;
the relay does not execute cmd/PowerShell or accept caller-supplied process
identity, executable, path, arguments, or PID.

Lifecycle requests are serialized. A repeated start is idempotent while the
game is already running or while Steam is still starting it. Restart will not
issue a second Steam launch while an earlier start request is still pending.
The FireTuner worker remains the only owner of the persistent socket. While
disconnected, it retries through that same worker at the existing five-second
cooldown; HTTP handlers never read, write, or create FireTuner sockets.

## Logs

Only these names are available:

| API name | File |
|---|---|
| `lua` | `Lua.log` |
| `database` | `Database.log` |
| `xml` | `xml.log` |
| `connection` | `connection.log` |
| `connection-pipe` | `connection-pipe.log` |

The directory defaults to the current Windows user's Documents folder under
`My Games\Sid Meier's Civilization 5\Logs`. Windows known-folder resolution
honors redirected Documents folders. Reads are bounded and support byte
cursors:

```bash
~/civ5/projects/vp-test-relay/vp-live-test logs lua
~/civ5/projects/vp-test-relay/vp-live-test logs lua 19342
```

The response includes `cursor`, `reset`, and `text`. A missing file returns a
structured error. No route accepts a path or enumerates the log directory.

## Verified modded-game menu route

Use the current `/firetuner/states` list before each step; state IDs can change
after screen transitions. The runtime-tested menu sequence was:

1. In the `EULA` context, queue its own `ContextPtr` at
   `PopupPriority.ModsEULAScreen`. Current VP's
   `VPUI/FrontEnd/EULA.lua` show handler calls `NavigateForward()`, which queues
   `Controls.ModsBrowser` at `PopupPriority.ModsBrowserScreen`.
2. In `ModsBrowser`, queue `Controls.ModsMenu` at
   `PopupPriority.ModsMenuScreen`.
3. In `ModsMenu`, queue `Controls.ModdingSinglePlayer` at
   `PopupPriority.ModdingSinglePlayer`. This continues with the existing mod
   selection; do not toggle the list.
4. In `ModsSinglePlayer`, queue `Controls.ModdingGameSetupScreen` at
   `PopupPriority.ModdingGameSetupScreen`.
5. Start through the setup screen's normal Start handler. In
   `UI_bc1/GameSetup/GameSetupScreen.lua`, the modded setup handler disables
   persistent “Play Now” settings, clears the WorldBuilder scenario flag for
   ordinary maps, fires `Events.SerialEventStartGame()`, then sets the loading
   cursor. The tested current map was `Assets\\Maps\\Continents.lua`.

The priorities are defined in `LuaCATS/enum/PopupPriority.d.lua`. The game
setup also has a VP override at `(2) Vox Populi/Core Files/Overrides/GameSetupScreen.lua`.
Use the visible active context and current IDs rather than saved IDs from this
example.

## Validation

Run the mocked client, HTTP, lifecycle, and WSL-helper suite from this folder:

```cmd
python -m unittest discover -s tests -v
```

The tests do not access a Windows installation, Steam, Civ V, or FireTuner.
After installing this version on Windows, validate `/game/start`, FireTuner
frontend discovery, a harmless frontend Lua expression, a new game, and
`/game/restart` through `vp-live-test`. Restrict the Windows Firewall allow
rule for TCP 8765 to the WSL-facing subnet where practical; do not disable the
firewall or expose FireTuner port 4318.
