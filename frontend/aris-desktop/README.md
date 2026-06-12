# A.R.I.S. Premium Tauri Frontend Shell

This folder contains an original premium desktop command-center shell built with Tauri, React, TypeScript, Tailwind CSS, Framer Motion, and Lucide icons.

## Current Truth

- The Python A.R.I.S. Core remains unchanged and authoritative.
- The frontend is a demonstration shell. Dashboard health, active execution, tasks, and feature states are clearly named `MOCK_*` and displayed as mock previews.
- The localhost backend bridge is disabled unless `VITE_ARIS_API_ENABLED=true`.
- Sending a command does not execute a backend action in UI-1C.
- Existing PySide GUI and tray remain available.
- The native Tauri host is `NOT_RUN` on this machine because Rust/Cargo and the Windows native build toolchain are not installed.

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

## Backend Bridge Preparation

`src/lib/arisApi.ts` contains bounded localhost API helpers. The bridge is disabled by default and falls back to explicit mock data when unavailable. A future phase can map read-only status endpoints first, then design broker-safe command and confirmation contracts.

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

- No live task feed, backend command execution, notifications, persistence, or confirmation bridge.
- System health charts and active execution are mock previews.
- A Tauri binary cannot be built without Rust/Cargo, MSVC Build Tools, and a Windows SDK.
- Native packaging remains `NOT_RUN` until `npm run tauri build` completes on a configured machine.
