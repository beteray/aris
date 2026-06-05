# Jarvis Core Layer for Windows

Jarvis Core Layer is a Windows-first, local-first assistant core. The current build includes the Phase 1.9 model workflow pass plus earlier backend, GUI, command parsing, queue, simulation, undo, aliases, macros, Android bridge status, and application connector foundations.

This is not a full Jarvis system yet. Later features are shown as `NOT_CONFIGURED` or `COMING_SOON` instead of being exposed as working.

Current overall status after the latest audit: `PARTIAL / NOT READY`.

## What Is Local

- Config files live in `data/`.
- Notes are stored in local SQLite at `data/jarvis.db` on first run.
- Logs are JSONL files in `logs/`.
- Ollama chat uses `http://localhost:11434` by default.

## What Uses Internet

- Ollama only if you configure a remote endpoint.
- Android ntfy notifications use the configured ntfy server and topic.
- Syncthing mode writes files into your configured local shared folder; Syncthing itself handles device sync.
- KDE Connect, ADB, scrcpy, and LocalSend use local executables when configured or available on PATH.
- Application connectors launch local executables or detect running processes. App-specific APIs such as Spotify playback control or OBS scene control are not claimed as working unless configured in a later phase.
- Web search is present as a configurable interface, but it stays `NOT_CONFIGURED` unless a SearXNG endpoint is configured.

## Install

```bat
install_windows.bat
```

Or manually:

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Run GUI

```bat
run_dev.bat
```

Or:

```bat
python -m jarvis.app.main
```

## Run Backend API

```bat
python -m uvicorn jarvis.backend.server:app --reload --host 127.0.0.1 --port 8765
```

Useful endpoints:

- `GET /health`
- `GET /tools`
- `GET /ai/models`
- `GET /ai/workflows`
- `POST /ai/chat`
- `POST /ai/classify`
- `POST /ai/memory/embed`
- `POST /ai/memory/search`
- `POST /ai/vision/smoke`
- `GET /files/allowed`
- `POST /files/list`
- `POST /files/search`
- `POST /files/info`
- `GET /connectors`
- `POST /chat`
- `POST /ncu`
- `POST /commands`
- `POST /commands/confirm`
- `POST /undo`
- `GET /context`
- `GET /queue`
- `GET /aliases`
- `GET /macros`
- `GET /android/status`
- `POST /android/send-text`
- `POST /android/launch-scrcpy`
- `GET /app-connectors`
- `POST /app-connectors/launch`
- `GET /connector-builder`
- `POST /connector-builder/create`
- `POST /connector-builder/teach-macro`
- `POST /actions/{tool_name}`
- `POST /emergency-stop`

## Run Tests

```bat
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m compileall jarvis tests tools
.venv\Scripts\python.exe -m pip check
```

Phase 1 MVP acceptance check:

```bat
.venv\Scripts\python.exe tools\check_phase1.py
```

Use this lighter variant when you want to avoid live Ollama generation or GUI construction:

```bat
.venv\Scripts\python.exe tools\check_phase1.py --skip-live-ai --skip-gui
```

Phase 2 acceptance check:

```bat
.venv\Scripts\python.exe tools\check_phase2.py
```

Phase 2 validates NCU, multi-action parsing, context, action queue, confirmations, simulation, undo, aliases, macros, corrections, and Phase 1 regression. It does not require live Ollama, GUI construction, Android setup, app launching, Spotify, Discord, OBS, VS Code, gaming/streaming modes, wake word, or advanced app control.

## Ollama Setup

Install Ollama, pull the current role models, then start Ollama:

```bat
ollama pull qwen3:8b
ollama pull qwen2.5:7b
ollama pull gemma3:4b
ollama pull qwen3-embedding:0.6b
ollama pull qwen3-vl:8b-instruct
ollama serve
```

Change model settings in `data/config.json` or environment variables:

- `JARVIS_OLLAMA_BASE_URL`
- `JARVIS_OLLAMA_MODEL`

If Ollama is not reachable, the GUI and health screen report it honestly as `NOT_CONFIGURED`.

Smoke checks:

```bat
.venv\Scripts\python.exe tools\check_ollama.py
.venv\Scripts\python.exe tools\check_model_roles.py
.venv\Scripts\python.exe tools\check_vision_model.py
.venv\Scripts\python.exe tools\update_checklist_status.py
.venv\Scripts\python.exe tools\check_phase1.py
.venv\Scripts\python.exe tools\check_phase2.py
.venv\Scripts\python.exe tools\check_all.py
```

Current model roles:

- `MAIN_CHAT`: `qwen3:8b`, fallback `qwen2.5:7b`
- `FAST_COMMAND`: `gemma3:4b`, fallback `qwen3:8b`
- `MEMORY_EMBEDDING`: `qwen3-embedding:0.6b`
- `VISION_SCREEN`: `qwen3-vl:8b-instruct`
- `CODING`: `qwen3:8b`, fallback `qwen2.5:7b`

## Android ntfy Setup

Set `android.ntfy.topic` in `data/config.json`, or export `JARVIS_NTFY_TOPIC`. Until a topic is set, the Android ntfy connector reports `NOT_CONFIGURED` and will not pretend to send messages.

Phase 3 Android bridge settings live in `data/config.json`:

- `android.syncthing.shared_folder`: local folder shared with the phone by Syncthing.
- `android.adb.adb_path`: optional path to `adb.exe`; PATH is checked when empty.
- `android.adb.device_id`: optional preferred ADB serial.
- `android.scrcpy.scrcpy_path`: optional path to `scrcpy.exe`; PATH is checked when empty.
- `android.kde_connect.cli_path`: optional path to `kdeconnect-cli.exe`; PATH is checked when empty.
- `android.kde_connect.device_id`: optional preferred KDE Connect device id.
- `android.localsend.app_path`: optional LocalSend app executable for launch.
- `android.localsend.cli_path`: optional LocalSend CLI executable. Direct LocalSend send is not exposed as working unless real CLI behavior is configured later.

## Application Connector Setup

Phase 4 app connector settings live in `data/config.json` under `application_connectors`.

Built-in connector ids:

- `spotify`
- `discord`
- `obs`
- `vscode`
- `game_launcher`

Each supports:

- `executable`: exact executable path or command.
- `process_names`: process names used for status detection.
- `fallback_commands`: commands checked on PATH when `executable` is empty.

Custom experimental connectors live in `data/custom_connectors.json` and can be created in the Apps tab or through `connector_builder.create`.

## Permissions

Modes:

- `SAFE`: read-only operations and chat.
- `ASSIST`: low-risk helpful actions such as opening apps, opening URLs, and creating notes.
- `CONTROL`: medium/high-risk control actions after confirmation.
- `ADMIN`: critical operations after strong confirmation.

Risk levels:

- `READ_ONLY`
- `LOW_RISK`
- `MEDIUM_RISK`
- `HIGH_RISK`
- `CRITICAL_RISK`
- `BLOCKED`

The Action Broker validates tool existence, permission mode, risk, confirmation, emergency stop, execution result, and logging.

## Emergency Stop

Emergency stop is available from the GUI, tray menu when the system tray is available, backend API, and the basic voice command router text path. It returns mode to `SAFE`, blocks non-read-only actions while active, and logs the event.

## Working Features

- PySide6 main window.
- Tray agent with fallback if the system tray is unavailable.
- Command palette.
- Natural Commands tab with parse, execute, simulation, and undo controls.
- Android panel with bridge status, text send, LocalSend launch, and scrcpy launch controls.
- Apps panel with app connector status, launch, and custom connector creation.
- FastAPI backend.
- Ollama main chat with hidden thinking metadata.
- Fast command classification for pre-routing only; it never executes actions.
- Minimal memory embedding store/search with severe-secret refusal.
- Vision debug smoke path for explicit image files. This is not a screen reader.
- Model role routing, fallback status, and setup checks.
- Safe file manager for allowed folders: list/search/info/preview, create file/folder, rename, copy, move, ZIP, extract, backup, local recycle, permanent-delete gates, and undo for supported file actions.
- Permission system.
- Action Broker.
- Action Queue.
- Simulation Engine.
- Context Stack.
- Undo Manager for reversible note creation and supported file operations.
- Rule-based NCU for supported Polish/English commands.
- Multi-intent parsing for supported actions.
- Local aliases in `data/aliases.json`.
- Local macros in `data/macros.json`.
- GUI confirmation flow for queued actions requiring confirmation.
- Android status aggregation.
- Syncthing text/file delivery into a real configured shared folder.
- ADB device detection and guarded file push.
- KDE Connect device detection, ping, and share wrappers.
- scrcpy launch wrapper with confirmation and ADB device detection.
- LocalSend app launcher when configured.
- Application connector registry for Spotify, Discord, OBS, VS Code, and a configurable game launcher.
- App Connector Builder for experimental custom manifests.
- Custom connector phrase teaching as real local macros.
- VS Code open existing path wrapper when VS Code is configured.
- Tool registry.
- Connector registry.
- System status tool.
- Notes tool backed by SQLite.
- App launcher through the Windows connector.
- Browser URL opener through the browser connector.
- Android ntfy connector, working only after configuration.
- Health screen and JSON health report.
- JSONL action/error/health/tool/memory logs.
- Health report includes recent error records.
- Tests for permissions, Action Broker, registries, plugins, health, NCU, context, queue, simulation, and undo.

## Natural Command Examples

```text
Odpal notepad
Otwórz https://example.com
Zapisz notatkę: pamiętaj o testach
Zapisz to
Wyślij to na telefon
Sprawdź czy telefon jest połączony
Pokaż ekran telefonu
Odpal Discord
Odpal Spotify
Odpal OBS
Sprawdź status Discord
Jak mówię dc, chodzi mi o Discord
Jak mówię odpal setup, chodzi mi o Discord, Spotify i OBS
Odpal setup
Cofnij
Jarvis stop
```

Commands that map to configured tools run through the Action Broker. Recognized but unimplemented actions, such as closing an app, are reported as `NOT_CONFIGURED` and are not executed.

## Not Configured Yet

- Real STT/TTS engines.
- Wake word.
- Browser automation.
- App close/kill actions.
- Spotify playback API control.
- Discord message/channel control.
- OBS WebSocket scene/record/stream control.
- Direct LocalSend file transfer. The launcher/status are implemented; send is not claimed as working without a real CLI path and behavior.
- Screen reader.
- Full RAG over memory.
- Gaming, streaming, focus, school, and routine engines.

## More Setup Docs

- `docs/OLLAMA_SETUP.md`
- `docs/ANDROID_SETUP.md`
- `docs/FILE_MANAGER.md`
- `docs/SAFETY_MODEL.md`
- `docs/FEATURE_STATUS.md`

## Safety Notes

Jarvis does not run shell/admin actions in Phase 4. It does not kill processes, modify Windows security, scrape credentials, or perform hidden automation. Android file transfer and phone-screen launch are medium-risk brokered actions. App connectors launch configured local apps only. File manager actions are limited to allowed folders by default, block system/credential locations, require confirmation for risky operations, and use Jarvis local recycle rather than silent permanent deletion.

## Troubleshooting

- If the GUI does not start, confirm PySide6 is installed in the active environment.
- If chat says Ollama is not configured, start Ollama and confirm the model name in `data/config.json`.
- If Android send returns `NOT_CONFIGURED`, set an ntfy topic first.
- If Android Syncthing send returns `NOT_CONFIGURED`, set `android.syncthing.shared_folder` to an existing Syncthing-shared folder.
- If ADB or scrcpy reports `NOT_CONFIGURED`, install the tool or set the exact executable path in `data/config.json`.
- If an app connector reports `NOT_CONFIGURED`, set its executable path or add a fallback command in `application_connectors`.
- If app launch fails, add a real executable path or command to `data/config.json` under `apps.aliases`.
