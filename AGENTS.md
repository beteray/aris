Use branch `aris-ui-1d-native-tauri-build` as the latest A.R.I.S. state.



Read `AGENTS.md` before changing anything.



Continue from UI-2A.



Create a new branch and a Merge Request for:



UI-2B — Real Backend Runtime Control + App Launcher UX



Goal:

Make the A.R.I.S. desktop `.exe` able to safely control and guide the local backend runtime.



Implement:



1\. Backend runtime status in the desktop UI.

2\. Start backend button.

3\. Stop backend button.

4\. Restart backend button.

5\. Open logs button.

6\. Diagnostics panel.

7\. Clear user setup guidance if backend is not running.

8\. No dead buttons.

9\. No fake success states.

10\. All real actions must go through A.R.I.S. Core / Capability Registry / ActionBroker.

11\. Do not bypass confirmations.

12\. Do not send inline `confirmed=true`.

13\. Do not directly run destructive commands from the frontend.

14\. Keep UI premium, simple, Apple-like, and accessible.



Run:



\* npm install

\* npm run lint

\* npm run build

\* npm run tauri build

\* .venv\\Scripts\\python.exe tools\\check\_desktop\_onboarding.py

\* .venv\\Scripts\\python.exe tools\\check\_premium\_frontend.py

\* .venv\\Scripts\\python.exe tools\\check\_tauri\_native\_readiness.py

\* .venv\\Scripts\\python.exe tools\\check\_all\_safe.py

\* .venv\\Scripts\\python.exe tools/audit\_project.py

\* pytest



Final output:



\* Branch name

\* Files changed

\* What works

\* What is disabled and why

\* Build/check results

\* Merge Request title and description



Do not work from `master`.

Do not fake features.

Do not merge automatically.



