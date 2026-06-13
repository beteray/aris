# A.R.I.S. - Adaptive Reasoning & Integrated System

A.R.I.S. is a local-first universal task-solving assistant for Windows. Its architecture is designed to grow toward handling a broad range of realistic, safe, legal, and permission-based user goals without requiring the user to memorize a fixed command language.

The user-facing identity is **A.R.I.S.**. `Jarvis` remains only as an internal compatibility name in existing Python packages, paths, environment variables, and legacy technical entrypoints.

> GitHub About suggestion: **A.R.I.S. - local-first universal task-solving AI assistant for Windows, with honest capability registry, brokered actions, multi-step orchestration, and premium desktop UI.**

## How A.R.I.S. Is Supposed To Work

```text
Natural user request
-> understand intent and desired outcome
-> create or refine a visible plan
-> check CapabilityRegistry for every required step
-> pass executable actions through ActionBroker and confirmation gates
-> execute, observe real results, and update task state
-> adapt or report honestly
-> if a capability is missing, return a capability gap and optional ToolBuildPlan
```

`CapabilityRegistry` is the source of truth for what A.R.I.S. can actually route. `ActionBroker` is the authority for permission modes, risk, confirmation, execution, and result evidence. CORE-5A records ordered multi-step state and counts progress only from broker-backed completed steps.

The central Python entrypoint remains `runtime.handle_user_input(text, source="text")`. Requests may be written naturally. Capability and status questions are useful diagnostics, not the primary interaction model and not a command whitelist. See `docs/ARIS_CORE.md`.

## What A.R.I.S. Is Not

- It is not a Siri-style fixed-command assistant.
- It is not only a chatbot.
- It is not a fake demo that marks planned or configured-only behavior as working.
- It does not execute unsafe system actions directly or bypass confirmation.
- It does not pretend unsupported or missing integrations succeeded.
- It cannot already do everything; the architecture is designed to expand honestly toward broader task-solving.

## Current Honest Status

Current overall status: `PARTIAL / NOT READY`.

Real foundations available now:

- A.R.I.S. Core, CapabilityRegistry, ActionBroker, permission modes, and confirmation flow.
- Brokered execution for registered capabilities with structured results.
- In-memory job/task state, real event history, and honest cancellation tracking.
- CORE-5A ordered multi-step orchestration state machine with no-fake-progress invariants.
- CORE-4B Tool Builder foundation that produces plans only; it does not auto-generate or execute code.
- Local-first Windows backend, runtime checks, and a premium assistant/chat UI branch.
- Explicit gap states including `NOT_CONFIGURED`, `UNSUPPORTED`, `PARTIAL`, and `NEEDS_CONFIRMATION`.

Important future work:

- Advanced LLM planning and robust adaptation across unfamiliar goals.
- Durable task history, richer memory, and learned routines.
- Sandboxed Tool Builder generation, review, testing, and registration workflow.
- Mature voice and Android experiences.
- Broader verified PC and application automation.

Runtime integrations and models are detected locally. Missing models or providers remain `NOT_CONFIGURED` or `MISSING_MODEL`; A.R.I.S. never downloads models automatically. Local fast paths such as greetings, status, stop, cancel, and thanks bypass the heavy LLM and log measured latency.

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
- Smart Home uses the configured Home Assistant REST API only. It is disabled by default and never stores its token in plaintext JSON.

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

## Premium Desktop Broker-Safe Bridge

The premium Tauri/React frontend uses `frontend/aris-desktop/src/lib/arisApi.ts` as its only raw HTTP client. It accepts loopback backend URLs only, times out requests, sends commands through `POST /core/input`, and reads Capability Registry/runtime status through A.R.I.S. Core.

Capability execution begins with `confirmed: false`. Risky actions can only continue through `/commands/confirm` with a backend-issued `pending_action_id`; the frontend never calls tools, shell commands, or PC automation endpoints directly. When disconnected, commands are disabled and fallback content is labeled `MOCK PREVIEW`.

Configure the backend URL with:

```powershell
$env:VITE_ARIS_BACKEND_URL="http://127.0.0.1:8765"
```

Run the focused acceptance checker:

```bat
.venv\Scripts\python.exe tools\check_frontend_backend_bridge.py
```

## Job System And Live Task Feed

TASK-1 adds an in-memory, local-first Job System around the existing synchronous A.R.I.S. Core request flow. It does not execute tools itself. Each command sent through `handle_user_input` receives a job ID and records real status, steps, progress, structured events, result, errors, timestamps, and pending confirmation state.

The premium desktop dashboard and Tasks page poll the safe `/jobs` endpoints while the backend is connected. On disconnect, live job state is cleared rather than shown as current evidence. Job cancellation is cooperative tracking cancellation for `QUEUED` or `RUNNING` jobs only; it never kills a process or calls a tool.

```bat
.venv\Scripts\python.exe tools\check_job_system.py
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
- `POST /core/input`
- `GET /core/capabilities`
- `POST /core/capabilities/{capability_id}/execute`
- `GET /jobs`
- `GET /jobs/active`
- `GET /jobs/{job_id}`
- `GET /jobs/{job_id}/events`
- `POST /jobs/{job_id}/cancel`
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
- `GET /smart-home/status`
- `POST /smart-home/discover`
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

Phase 3 Android bridge acceptance check:

```bat
.venv\Scripts\python.exe tools\check_phase3.py
```

Phase 3 validates Android bridge registration, honest provider statuses, local outbox queueing, Syncthing handoff, retry behavior, sensitive-send confirmation, and NCU routing for phone commands. It does not require a real phone or external service to pass.

Phase 4 connector acceptance check:

```bat
.venv\Scripts\python.exe tools\check_phase4.py
```

Phase 4 validates universal connector metadata, connector list/status/capabilities tools, broker-gated launches, honest `NOT_CONFIGURED`/`PARTIAL` states, Spotify/media search fallbacks without claimed playback, and NCU routing for app launch/search commands.

Phase 5 workspace acceptance check:

```bat
.venv\Scripts\python.exe tools\check_phase5.py
```

Phase 5 validates screen status/active-window tools, screenshot confirmation gating, SearXNG-only browser search, explicit page reads/link extraction, fixed local coding commands, safe file manager continuity, and confirmation-gated backup create/restore.

Phase 6 modes/routines/Today Center acceptance check:

```bat
.venv\Scripts\python.exe tools\check_phase6.py
```

Phase 6 validates visible plan-only gaming/streaming/focus/school modes, persistent routine enablement in `data/routines.json`, routine previews that do not execute, Today Center snapshots from real local data, and NCU mode routing.

Phase 7 voice/plugin/future-mode acceptance check:

```bat
.venv\Scripts\python.exe tools\check_phase7.py
```

Phase 7 validates detailed voice status, manifest-only plugin enable/disable state in `data/plugins.json`, plugin health without executable code loading, disabled cloud boost, disabled experimental shell mode, and wake word remaining `NOT_CONFIGURED` unless real dependencies/config exist.

Advanced Improvement Pack, Setup Assistant, and project audit:

```bat
.venv\Scripts\python.exe tools\check_setup.py
.venv\Scripts\python.exe tools\check_advanced_pack.py
.venv\Scripts\python.exe tools\audit_project.py
.venv\Scripts\python.exe tools\check_runtime_smoke.py
```

Smart Home offline acceptance check:

```bat
.venv\Scripts\python.exe tools\check_smart_home.py
```

Use `--live-smart-home` only when you explicitly want to contact the configured Home Assistant server.

The Improvement Pack is deliberately brokered:

- Autopilot is implemented but disabled by default.
- Autopilot uses Action Firewall and Action Broker; it does not call tool handlers directly.
- `READ_ONLY` and `LOW_RISK` actions can run automatically after Autopilot is explicitly enabled and the current permission mode allows them.
- `MEDIUM_RISK` actions require an explicit `always_allow` Trust Rule and still respect broker mode/confirmation.
- `HIGH_RISK`, `CRITICAL_RISK`, sensitive sends, Privacy Mode screenshots, hidden persistence, credential theft, and security disabling are never silently automated.
- Trust Rules are stored visibly in `data/trust_rules.json`.
- Goals are stored locally in `data/goals.json`.
- Setup/Self-Repair only detect and prepare commands/instructions. They never run `winget`, `pip`, model downloads, or installers silently.

Example natural setup requests A.R.I.S. can route today include:

- `A.R.I.S., napraw siebie`
- `A.R.I.S., skonfiguruj glos`
- `A.R.I.S., ogarnij modele`
- `A.R.I.S., ogarnij telefon`
- `A.R.I.S., sprawdz czego brakuje`

These are examples of current routing coverage, not a fixed command list.

## Smart Home

The optional Smart Home module uses Home Assistant as its central bridge. It supports brokered entity discovery, aliases, rooms, sensor reads, verified light control, confirmation-gated switches/climate/covers, blocked-by-default locks and alarms, and visible cross-device Smart Scene plans.

Run the interactive setup helper:

```bat
.venv\Scripts\python.exe tools\setup_smart_home.py
```

The Home Assistant token is read from `JARVIS_HOME_ASSISTANT_TOKEN` or stored with Windows DPAPI in `data/vault/home_assistant_token.dpapi`. It is never written to `data/smart_home_config.json`. Full setup and safety rules are documented in `docs/SMART_HOME_SETUP.md`.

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
.venv\Scripts\python.exe tools\check_phase1.py --skip-live-ai --skip-gui
.venv\Scripts\python.exe tools\check_phase2.py
.venv\Scripts\python.exe tools\check_phase3.py
.venv\Scripts\python.exe tools\check_phase4.py
.venv\Scripts\python.exe tools\check_phase5.py
.venv\Scripts\python.exe tools\check_phase6.py
.venv\Scripts\python.exe tools\check_phase7.py
.venv\Scripts\python.exe tools\check_setup.py
.venv\Scripts\python.exe tools\check_advanced_pack.py
.venv\Scripts\python.exe tools\check_smart_home.py
.venv\Scripts\python.exe tools\audit_project.py
.venv\Scripts\python.exe tools\check_all.py
```

## Setup Assistant

Run setup detection:

```bat
.venv\Scripts\python.exe tools\check_setup.py
```

From the backend/API or generic action endpoint, use:

- `setup.status`
- `setup.plan` with category `all`, `voice`, `models`, `android`, or `search`
- `self_repair.plan`

These actions only diagnose and prepare visible steps. They do not install or configure anything silently.

Setup status now reports the Ollama server, installed models, chat/coding/fallback roles, voice components, audio endpoint detection, web search, Android providers, app connectors, and Smart Home. It also returns a prioritized `next_step`.

Run the safe real-runtime smoke test:

```bat
.venv\Scripts\python.exe tools\check_runtime_smoke.py
```

Test the fast path from Python:

```bat
.venv\Scripts\python.exe -c "from jarvis.backend.orchestrator import create_runtime; r=create_runtime(); print(r.handle_chat('witam')); print(r.handle_chat('status'))"
```

Current model roles:

- `MAIN_CHAT`: `llama3.1:8b`, fallback `mistral:7b`
- `FAST_COMMAND`: `gemma3:4b`, fallback `qwen3:8b`
- `MEMORY_EMBEDDING`: `qwen3-embedding:0.6b`
- `VISION_SCREEN`: `qwen3-vl:8b-instruct`
- `CODING`: `qwen2.5-coder:7b`, fallback `mistral:7b`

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

- `windows`
- `browser`
- `android`
- `file_explorer`
- `media`
- `spotify`
- `discord`
- `obs`
- `vscode`
- `game_launcher`
- `windows_settings`

Launchable app connectors support:

- `executable`: exact executable path or command.
- `process_names`: process names used for status detection.
- `fallback_commands`: commands checked on PATH when `executable` is empty.

All connectors expose metadata: aliases, category, capabilities, auth requirement, risk levels, confirmation policy, verification notes, fallbacks, and limitations. Spotify/media search tools only prepare search/open fallbacks and never claim that playback started.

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

## Current Verified Building Blocks

- PySide6 main window.
- Tray agent with fallback if the system tray is unavailable.
- Command palette.
- Natural-request/NCU tab with parse, execute, simulation, and undo controls for currently supported routes.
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

## Example Natural Requests A.R.I.S. Can Route Today

These examples illustrate currently recognized routes. They are not the only allowed wording and do not define a command whitelist. A.R.I.S. is intended to understand the requested outcome, plan when needed, and report capability gaps honestly.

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
A.R.I.S. stop
Sprawdź co nie działa
Co dzisiaj nowego?
Sprawdź newsy o GTA 6
Sprawdź w internecie informacje o Pythonie
```

Commands that map to configured tools run through the Action Broker. Recognized but unimplemented actions, such as closing an app, are reported as `NOT_CONFIGURED` and are not executed.

## Configure Web Search

Recommended provider: a local or trusted SearXNG instance. Set `ARIS_SEARXNG_URL` or configure `web_search.searxng_url` in `data/config.json`. The legacy `SEARXNG_URL` variable remains supported:

```json
{
  "web_search": {
    "provider": "searxng",
    "searxng_url": "http://127.0.0.1:8080",
    "timeout_seconds": 15,
    "max_results": 5,
    "language": "pl"
  }
}
```

Verify it with:

```bat
call scripts\setup_searxng_env.cmd --apply-session
.\.venv\Scripts\python.exe tools\check_searxng_setup.py
.\.venv\Scripts\python.exe tools\check_web_search.py
.\.venv\Scripts\python.exe tools\check_live_web_research.py
```

The setup helper changes only the current CMD session. It does not install Docker, start a service, persist configuration, or change the firewall. The live checker reports `SKIPPED_LIVE` when no endpoint is configured. A configured endpoint must answer a real JSON search and produce real public source URLs and citations to pass live verification. See `docs/SEARXNG_SETUP.md`.

Without SearXNG, A.R.I.S. can only open a browser search fallback. It does not claim to have read those results and must not invent current news.

## A.R.I.S. Web Research Agent

`web.research` plans a query, searches through configured SearXNG, ranks returned sources, safely reads public pages, and returns a structured summary with real source URLs and citations. It never invents sources. A completed result is `OK` only when at least one returned public page was actually read; search-only or partly failed collection is `PARTIAL`.

Without SearXNG, research returns `NOT_CONFIGURED` with setup guidance. `web.open_search_fallback` is a separate, explicit visible-browser action and never counts as completed research.

Page reads use the existing SSRF protections. Loopback, private, link-local, reserved, credential-bearing, non-HTTP(S), and unsafe redirect targets are blocked. Freshness phrases such as `dzisiaj`, `najnowsze`, `aktualne`, `latest`, and `current` prefer dated recent sources; unknown publication dates remain explicitly unknown.

Source quality labels are conservative: `official`, `reputable`, `community`, `unknown`, or `low_quality`. Current summaries are deterministic extracts from returned search snippets or safely fetched page text; deep semantic synthesis and a large crawler are not implemented.

Run the focused checker with:

```powershell
.\.venv\Scripts\python.exe tools\check_web_research_agent.py
```

Daily manual test:

```text
witam
status
zapisz notatkę: test A.R.I.S.
pokaż notatki
otwórz Discorda
otwórz Spotify
A.R.I.S. stop
sprawdź co nie działa
co dzisiaj nowego?
```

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
- Smart Home camera streams and hidden/proactive home automation.
- Smart Home advanced GUI alias/room/scene editors.

## More Setup Docs

- `docs/OLLAMA_SETUP.md`
- `docs/ANDROID_SETUP.md`
- `docs/FILE_MANAGER.md`
- `docs/SAFETY_MODEL.md`
- `docs/FEATURE_STATUS.md`
- `docs/SMART_HOME_SETUP.md`

## Safety Notes

A.R.I.S. does not run arbitrary shell/admin actions through the public task flow. It does not kill processes, modify Windows security, scrape credentials, or perform hidden automation. Android file transfer and phone-screen launch are medium-risk brokered actions. App connectors launch configured local apps only. File manager actions are limited to allowed folders by default, block system/credential locations, require confirmation for risky operations, and use the legacy local recycle implementation rather than silent permanent deletion.

### Phase 0 Safety And Local Data

- A.R.I.S. is localhost-first. `run_backend.bat` binds to `127.0.0.1`.
- A non-localhost bind is blocked unless `ARIS_API_TOKEN` is configured. Token protection is minimal; remote access remains unsupported without a secure tunnel and additional hardening.
- `web.search` never opens external UI. Use the separately brokered `browser.open_search` action when opening a browser is intentional.
- Page reading blocks loopback, private, link-local, reserved, metadata-service, and non-HTTP(S) addresses, including unsafe redirects.
- `data/app_registry.json` and `data/app_aliases.json` are machine/user-specific local data. Example files are committed instead.
- `tools/check_all_safe.py` is a static read-only check. `tools/check_all.py` and runtime checkers may create temporary runtime data, logs, or cache.
- Runtime action statuses include `SUCCESS`, `NEEDS_CONFIRMATION`, `NOT_CONFIGURED`, `ERROR`, and `BLOCKED`. User-facing workflow results may additionally use `PARTIAL`, `CANCELLED`, and `UNSUPPORTED`.

Because the local registry files were already tracked, `.gitignore` does not untrack them automatically. After reviewing their contents, untrack them without deleting local copies:

```powershell
git rm --cached data/app_registry.json data/app_aliases.json
```

## Troubleshooting

- If the GUI does not start, confirm PySide6 is installed in the active environment.
- If chat says Ollama is not configured, start Ollama and confirm the model name in `data/config.json`.
- If Android send returns `NOT_CONFIGURED`, set an ntfy topic first.
- If Android Syncthing send returns `NOT_CONFIGURED`, set `android.syncthing.shared_folder` to an existing Syncthing-shared folder.
- If ADB or scrcpy reports `NOT_CONFIGURED`, install the tool or set the exact executable path in `data/config.json`.
- If an app connector reports `NOT_CONFIGURED`, set its executable path or add a fallback command in `application_connectors`.
- If app launch fails, add a real executable path or command to `data/config.json` under `apps.aliases`.

## A.R.I.S. Windows Runtime Foundation

This phase implements the foundation for running A.R.I.S. safely and natively on Windows:

* **Starting A.R.I.S.**:
  - Run the GUI with: `scripts\start_aris.cmd`
  - Run the backend in the background with: `scripts\start_aris.cmd --backend`
* **Managing Status/Restart/Stop**:
  - Check current status: `scripts\status_aris.cmd`
  - Stop the backend server: `scripts\stop_aris.cmd`
  - Restart the backend server: `scripts\restart_aris.cmd`
* **Autostart Support**:
  - Autostart is **disabled** by default to prevent silent persistence.
  - To inspect the plan for autostart, run the `runtime.enable_autostart` capability, which executes a safe dry-run plan.
  - Real autostart can be enabled through the safety model, which places a standard Windows Startup folder shortcut (`ARIS.lnk`) pointing to `run_gui.bat`. It does not require administrator privileges.
  - Autostart is fully reversible and can be disabled through `runtime.disable_autostart`, which removes the shortcut.
* **Lazy Ollama**:
  - Ollama is not started automatically at Windows startup unless explicitly configured. Ollama warmup and model startup remain lazy and run in the background only when needed to keep the system fast and lightweight.
* **EXE Packaging**:
  - MSI installer and full EXE packaging are not yet finished. Their status is reported honestly as `PARTIAL` under `runtime.package_status`.

## A.R.I.S. Tray and Runtime UX

Start the GUI and tray with `scripts\start_aris.cmd` or `.\.venv\Scripts\python.exe -m jarvis.app.main`.

The tray menu shows the detected backend PID, GUI state, autostart state, and provides actions for opening A.R.I.S., opening runtime logs, diagnostics, backend lifecycle control, autostart control, emergency stop, and exiting the tray. Backend start/stop/restart and autostart changes route through A.R.I.S. Core and ActionBroker. They require `CONTROL` mode and confirmation; autostart is never enabled silently.

The GUI status area uses cached Ollama runtime state and shows backend/autostart state. Hover the runtime label to see the `logs/runtime` path. The Logs tab can open that folder without dumping large logs into the GUI.

`runtime.open_gui` and `runtime.open_tray` report `PARTIAL` or `NOT_CONFIGURED` outside the in-process tray because Windows does not provide a safe, reliable cross-process focus/open operation here. MSI/EXE packaging remains future work.

Run the focused acceptance checker with:

```powershell
.\.venv\Scripts\python.exe tools\check_tray_runtime.py
```

## A.R.I.S. Responsiveness And Ollama Runtime

Run the GUI with:

```powershell
.\.venv\Scripts\python.exe -m jarvis.app.main
```

GUI chat requests run through a Qt thread-pool worker, so a slow or unavailable model does not block the UI event loop. The chat tab shows the current request stage and provides an `Anuluj` button. Cancellation stops GUI waiting and ignores a late worker result; cancelling the underlying Ollama HTTP request remains `PARTIAL`.

At GUI/backend startup, A.R.I.S. schedules a background-only Ollama runtime check. For a configured local URL, it may start an already-installed `ollama serve`, detect installed models, and warm configured `FAST_COMMAND` and `MAIN_CHAT` models. It never downloads or pulls models automatically. Missing Ollama or missing models are reported as `NOT_CONFIGURED`; startup and warmup failures remain visible as errors.

Useful commands:

```text
status modelu
uruchom Ollama
rozgrzej model
status GUI
anuluj aktywne zadanie
```

Run the focused checker with:

```powershell
.\.venv\Scripts\python.exe tools\check_responsiveness.py
```

## A.R.I.S. Premium Tauri Frontend Shell

An independent premium desktop shell is available in `frontend/aris-desktop`. It uses Tauri, React, TypeScript, Tailwind CSS, and Framer Motion while keeping the Python Core, PySide GUI, tray, ActionBroker, and confirmation safety unchanged.

The desktop shell has a loopback-only backend bridge and routes commands through A.R.I.S. Core. TASK-1 now provides a real in-memory Job System and live task feed; no mock task is displayed as active.

```powershell
cd frontend\aris-desktop
npm install
npm run dev
npm run build
```

Building the native Tauri host additionally requires Rust/Cargo and official Tauri prerequisites.

Check native Windows Tauri readiness without installing or building anything:

```powershell
.\.venv\Scripts\python.exe tools\check_tauri_native_readiness.py
scripts\check_tauri_native.cmd
```

The readiness result may be `PARTIAL` with native build `NOT_RUN` when React builds correctly but Rust/Cargo, MSVC Build Tools, or the Windows SDK are missing.

UI-2A adds a first-run desktop setup wizard, real loopback backend status, and a safe bridge to A.R.I.S. Core. Run its focused checker with:

```powershell
.\.venv\Scripts\python.exe tools\check_desktop_onboarding.py
```

The desktop bridge defaults to `http://127.0.0.1:8765`, rejects non-loopback backend URLs, routes commands through `/core/input`, and never sends `confirmed=true`.

UI-2B-A removes connectivity-based fake runtime claims and adds consistent backend-down guidance. Runtime remains `UNKNOWN` until an authoritative runtime-status API exists. Native host is `OK` only when the current session is actually detected inside Tauri. Backend control remains manual for now:

```powershell
scripts\start_aris.cmd --backend
```

Real Start/Stop/Restart desktop controls are intentionally deferred to UI-2B-B. The frontend does not spawn backend processes.

Run the focused honesty checker:

```powershell
.\.venv\Scripts\python.exe tools\check_desktop_runtime_control.py
```

### CORE-4A: Universal Task Engine

Run the CORE-4A smoke tester to verify the TaskEngine, Planner, and Matcher:

```powershell
.\.venv\Scripts\python.exe tools\check_universal_task_engine.py
```

### CORE-4B: Tool Builder Foundation

Run the CORE-4B checker to verify the deterministic Tool Builder planner:

```powershell
.\.venv\Scripts\python.exe tools\check_tool_builder.py
```

### CORE-4C: Honest Task Loop Foundation

Run the CORE-4C checker to verify honest execution and ActionBroker routing:

```powershell
.\.venv\Scripts\python.exe tools\check_no_fake_execution.py
```

### CORE-5A: Honest Multi-Step Task Orchestration

CORE-5A adds an ordered task state machine that executes only available safe/read-only
steps through ActionBroker, pauses at confirmation or capability gaps, preserves real
step results, and counts progress only from broker-backed completed steps. The current
store is in memory; restart durability and automatic confirmation integration remain
future work.

See `docs/TASK_STATE_MACHINE.md` and run:

```powershell
.\.venv\Scripts\python.exe tools\check_task_state_machine.py
```
