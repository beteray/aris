# A.R.I.S. Premium Tauri Frontend Shell

This folder contains the premium A.R.I.S. assistant/chat shell built with Tauri, React, TypeScript, Tailwind CSS, Framer Motion, and Lucide icons.

The UI is designed around natural task requests, real Core responses, honest capability state, and broker-safe progress. It is not intended to present a fixed command catalog.

## Current Truth

- The Python A.R.I.S. Core remains unchanged and authoritative.
- First launch opens a seven-step local onboarding wizard.
- Non-sensitive UI preferences are stored in localStorage under `aris_desktop_setup_v1`.
- The frontend connects only to a loopback backend URL. The default is `http://127.0.0.1:8765`.
- Commands use `POST /core/input`; capability execution always sends `confirmed: false`.
- `src/lib/arisApi.ts` is the only raw HTTP client. Components never call tools or system-action endpoints directly.
- The Tools page reads real Capability Registry metadata when connected.
- Runtime, model, web, autostart, and tray status are read through Core capabilities.
- Pending risky actions can be approved or rejected only through `/commands/confirm` with a backend-issued `pending_action_id`.
- The dashboard and Tasks page show real in-memory jobs created by A.R.I.S. Core requests.
- Job status, steps, progress, result, and structured events come from the backend JobStore.
- Job cancellation is cooperative tracking cancellation only and never kills a process.
- The execution demo remains available only with `VITE_ARIS_SHOW_MOCK_EXECUTION=true` in development and is labeled `MOCK PREVIEW`.
- Existing PySide GUI and tray remain available.
- A real native Tauri executable has been built. Native availability does not imply that the Python backend is running.

## First Run And Backend

The wizard collects display name, language, UI mode, local safety preferences, backend URL, and optional web-research preference. It never stores tokens or sensitive backend configuration.

Start the backend separately:

```powershell
scripts\start_aris.cmd --backend
```

When the backend is unavailable, the desktop UI remains usable for Setup and status review, but real commands are disabled and shown as `NOT_CONNECTED`.

## Run Web Development Mode

```powershell
cd frontend\aris-desktop
npm install
npm run dev
```

Open `http://127.0.0.1:1420`.

## Build Web Frontend

```powershell
npm run lint
npm run build
```

## Native Windows Tauri Build Requirements

The native Windows host requires:

- Node.js and npm.
- Rust and Cargo from the official [`rustup` installer](https://rustup.rs/).
- [Microsoft Visual Studio Build Tools](https://visualstudio.microsoft.com/downloads/) with the Desktop development with C++ workload.
- Windows 10 or 11 SDK.
- [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/).

Run the safe readiness checker from the repository root:

```powershell
.\.venv\Scripts\python.exe tools\check_tauri_native_readiness.py
scripts\check_tauri_native.cmd
```

The checker detects requirements and prints exact next steps. It never installs system components and never runs a native build.

The optional helper can also verify the React build:

```powershell
scripts\check_tauri_native.cmd --build
```

If Rust/Cargo are missing, install Rust with official `rustup`, then open a new terminal and verify:

```powershell
rustc --version
cargo --version
```

If MSVC or the Windows SDK is missing, install Visual Studio Build Tools with the Desktop development with C++ workload and a Windows 10 or 11 SDK. Do not treat a passing React build as proof that these native requirements exist.

After all requirements are detected, inspect Tauri and run the native build explicitly:

```powershell
npm run tauri -- info
npm run tauri build
```

Rust/Cargo and MSVC are required only for the Tauri host, not for the Vite web preview. A web build passing does not mean the native host passed.

## Broker-Safe Backend Bridge

`src/lib/arisApi.ts` contains bounded localhost API helpers. Set `VITE_ARIS_BACKEND_URL` to a loopback URL if the default `http://127.0.0.1:8765` is not correct. Commands route through `/core/input`; capability requests send `confirmed: false`. The frontend never directly invokes tools, shell commands, or PC automation.

When Core returns `NEEDS_CONFIRMATION`, the UI only enables approval when a real pending action ID exists. Typed confirmations require entering `CONFIRM`. When the backend is unavailable, the bridge reports `NOT_CONNECTED`, real command input is disabled, and fallback surfaces are labeled `MOCK PREVIEW`.

Run the focused bridge checker from the repository root:

```powershell
.\.venv\Scripts\python.exe tools\check_frontend_backend_bridge.py
.\.venv\Scripts\python.exe tools\check_job_system.py
```

## Design And Motion

- Graphite surfaces, cool-gray borders, calm blue accents, restrained shadows.
- Motion uses opacity and transforms with short premium easing curves.
- Reduced-motion preferences disable nonessential transitions and repeated status animations.
- No proprietary assets or copied product branding are used.

## Visual QA

After `npm run dev`, verify the Dashboard and Status pages at:

- `1280x720`
- `1366x768`
- `1440x900`
- `1920x1080`

For each size, confirm there is no horizontal body overflow, the sidebar remains usable, status pills do not overlap, the main card can scroll without clipping, and the command input remains visible. Also verify page transitions, the active navigation movement, progress fill, working indicator, and reduced-motion mode.

## Limitations

- Job history is currently in memory and resets when the backend process restarts.
- Jobs wrap the existing synchronous Core request flow; background execution scheduling and process interruption are not implemented.
- Start/Stop/Restart backend controls are not implemented in UI-2B-A. The UI only shows and copies the manual start command.
- Feature pages beyond Dashboard, Status, Setup, Tools, and the Core command composer remain honest previews.
- Confirmation is available only for backend responses containing a real `pending_action_id`. A missing ID stays visibly unavailable.
- Final packaging, installer, signing, updater, and native release work remain deferred.
