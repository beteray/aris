# A.R.I.S. Premium Tauri Frontend Shell

This folder contains an original premium desktop command-center shell built with Tauri, React, TypeScript, Tailwind CSS, Framer Motion, and Lucide icons.

## Current Truth

- The Python A.R.I.S. Core remains unchanged and authoritative.
- The frontend is a demonstration shell. Dashboard health, active execution, tasks, and feature states are clearly named `MOCK_*` and displayed as mock previews.
- The localhost backend bridge is disabled unless `VITE_ARIS_API_ENABLED=true`.
- Sending a command does not execute a backend action in UI-1B.
- Existing PySide GUI and tray remain available.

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

## Run Tauri

Install the official Rust toolchain and Tauri prerequisites first, then:

```powershell
npm run tauri dev
```

Rust/Cargo are required only for the Tauri host, not for the Vite web preview.

## Backend Bridge Preparation

`src/lib/arisApi.ts` contains bounded localhost API helpers. The bridge is disabled by default and falls back to explicit mock data when unavailable. A future phase can map read-only status endpoints first, then design broker-safe command and confirmation contracts.

## Design And Motion

- Graphite surfaces, cool-gray borders, calm blue accents, restrained shadows.
- Motion uses opacity and transforms with short premium easing curves.
- Reduced-motion media preferences disable nonessential transitions.
- No proprietary assets or copied product branding are used.

## Limitations

- No live task feed, backend command execution, notifications, persistence, or confirmation bridge.
- System health charts and active execution are mock previews.
- A Tauri binary cannot be built without Rust/Cargo.
