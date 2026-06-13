# Android Setup

Android bridges are optional and report `NOT_CONFIGURED` until configured.

## ntfy

Set `android.ntfy.topic` in `data/config.json` or use `JARVIS_NTFY_TOPIC`.

## Syncthing

Set `android.syncthing.shared_folder` to a local folder that Syncthing shares with the phone. A.R.I.S. writes text and files into the legacy-compatible `Jarvis_Android_Inbox` folder inside that shared folder.

## Optional Tools

Configure paths in `data/config.json` or add them to PATH:

- `adb.exe`
- `scrcpy.exe`
- `kdeconnect-cli.exe`
- LocalSend app/CLI

A.R.I.S. does not fake Android sends. Results are `SENT`, `QUEUED`, `NOT_CONFIGURED`, `FAILED`, or `BLOCKED_SENSITIVE`.
