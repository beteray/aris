# A.R.I.S. Smart Home Setup

A.R.I.S. Smart Home is an optional, local-first connector. Core A.R.I.S. does not require it. Home Assistant is the preferred bridge because it already provides one API for lights, switches, sensors, scenes, climate devices, covers, locks, alarms, and many vendor integrations.

Smart Home remains `DISABLED` or `NOT_CONFIGURED` until it is explicitly enabled, a URL is configured, a token is available securely, the REST API responds, `/api/states` works, and at least one entity exists in the local registry.

## Safety Model

- Every action runs through A.R.I.S. ActionBroker.
- Lights and safe scene activation are low-risk.
- Switches, covers, fans, automation triggers, and climate changes require confirmation.
- Locks, alarms, cameras, security devices, and high-power plugs are high-risk.
- Lock, alarm, camera, and high-power control are disabled by default.
- Privacy Mode blocks camera access, protects presence-sensitive reads, and redacts detailed entity/room metadata from Smart Home action logs.
- A.R.I.S. never stores or prints the Home Assistant token in JSON or action logs.

## Configure Home Assistant

1. Open Home Assistant and create a long-lived access token from your user profile.
2. Run:

```powershell
.\.venv\Scripts\python.exe tools\setup_smart_home.py
```

3. Select `Configure URL`, for example `http://homeassistant.local:8123`.
4. Select `Configure token securely`.
5. On Windows, A.R.I.S. encrypts the token with DPAPI in `data/vault/home_assistant_token.dpapi`.
6. Alternatively, set the token only for the process:

```powershell
$env:JARVIS_HOME_ASSISTANT_TOKEN = "your-token"
```

7. Enable Smart Home and run entity discovery from the setup helper or GUI.
8. Use the setup helper to assign aliases and rooms to discovered entities.

`data/smart_home_config.json` contains non-secret settings only. Never add a token field to it.

## Entity Aliases And Rooms

Discovered and manually edited mappings live in `data/smart_home_entities.json`. Example:

```json
{
  "entity_id": "light.desk_lamp",
  "friendly_name": "Desk Lamp",
  "aliases": ["lampka", "swiatlo przy biurku"],
  "room": "pokoj",
  "domain": "light",
  "risk_level": "LOW_RISK",
  "autopilot_allowed": true,
  "requires_confirmation": false,
  "high_power": false
}
```

Mark a risky plug with `"high_power": true`. It remains blocked until `high_power_plug_control_enabled` is explicitly enabled and confirmation succeeds.

## Smart Scenes

A.R.I.S. Smart Scene mappings live in `data/smart_home_scenes.json`. A Smart Scene returns a visible multi-tool plan. It does not execute hidden steps. Every later step still has to pass through ActionBroker and its own safety rules.

Home Assistant scene entities can be activated through `smart_home.activate_scene`. The REST call can be verified as accepted, but Home Assistant scenes do not expose a stable final state, so A.R.I.S. reports this honestly as partial verification.

## Example Natural Requests

These requests demonstrate current Smart Home routing coverage; they are not a required phrase list.

```text
A.R.I.S., zgas swiatlo w pokoju
Wlacz lampke przy biurku
Przyciemnij swiatlo do 30%
Jaka jest temperatura w pokoju?
Czy okno jest otwarte?
Tryb noc
Odblokuj drzwi
```

The final lock command is blocked by default. Enabling lock control still does not remove the broker's high-risk confirmation requirement.

## GUI

The Smart Home GUI tab is currently `PARTIAL`. It provides real connection status, discovery, device/room/scene counts, privacy status, recent actions, and a real Disable Smart Home action. Advanced alias, room, and scene editing remains CLI/file based.

## Checker

Safe offline acceptance check:

```powershell
.\.venv\Scripts\python.exe tools\check_smart_home.py
```

This uses a stateful fake Home Assistant transport. It verifies real service calls and state verification without contacting a home server.

Optional explicit live check:

```powershell
.\.venv\Scripts\python.exe tools\check_smart_home.py --live-smart-home
```

## Troubleshooting

- `DISABLED`: enable the optional module using the setup helper.
- `NOT_CONFIGURED`: configure the URL and a secure token.
- `OFFLINE`: check the Home Assistant address, network, and timeout.
- `AUTH_FAILED`: create a new long-lived token and store it securely.
- `PARTIAL`: Home Assistant is reachable but no local entities are registered, or an action cannot expose a stable final state.
- An unresolved or ambiguous entity must be fixed by discovery and alias/room editing.

## Known Limitations

- REST area/device registry discovery is not claimed; discovery imports `/api/states`.
- Camera streams are not implemented.
- No hidden or proactive home routines run.
- Smart Scene plans do not auto-execute their steps.
- Advanced GUI editors for aliases, rooms, and scenes are not implemented.
