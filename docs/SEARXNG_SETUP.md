# Local SearXNG Setup

A.R.I.S. uses SearXNG to obtain real search results before the research agent reads public pages and creates source-backed citations. Until a provider exists, web research reports `NOT_CONFIGURED`.

A.R.I.S. does not install Docker, start services, change the firewall, expose ports publicly, or choose a random public SearXNG instance.

## Recommended Endpoint

Use a trusted local endpoint bound only to loopback:

```text
http://127.0.0.1:8080
```

The configured SearXNG endpoint may use localhost. Page reading is separate and continues to block localhost, private, link-local, credential-bearing, and internal URLs.

## Option 1: Existing Local SearXNG

If SearXNG is already running, verify it manually in a browser:

```text
http://127.0.0.1:8080
```

Verify JSON search support:

```text
http://127.0.0.1:8080/search?q=Python+official+documentation&format=json
```

The second URL must return JSON, not an HTML error page.

## Option 2: Docker Desktop, Manual Only

Install and start Docker Desktop yourself. A.R.I.S. never runs these commands automatically.

Example manual container command:

```powershell
docker run --name aris-searxng --detach --publish 127.0.0.1:8080:8080 searxng/searxng:latest
```

Example Compose file:

```yaml
services:
  searxng:
    image: searxng/searxng:latest
    container_name: aris-searxng
    restart: "no"
    ports:
      - "127.0.0.1:8080:8080"
```

Review the official SearXNG settings before relying on the service. In particular, ensure JSON output is enabled for the local instance.

## Configure Current Session

Preferred configuration order:

1. `ARIS_SEARXNG_URL`
2. Legacy `SEARXNG_URL`
3. `data/config.json`
4. `NOT_CONFIGURED`

Current CMD session:

```bat
set "ARIS_SEARXNG_URL=http://127.0.0.1:8080"
```

Or use the safe helper from the same CMD session:

```bat
call scripts\setup_searxng_env.cmd --apply-session
```

Current PowerShell session:

```powershell
$env:ARIS_SEARXNG_URL = "http://127.0.0.1:8080"
```

The helper and commands above are session-only. They do not persist configuration.

Project configuration is also supported:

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

## Verify A.R.I.S.

Run the setup checker:

```powershell
.\.venv\Scripts\python.exe tools\check_searxng_setup.py
```

Run the explicit live verification:

```powershell
.\.venv\Scripts\python.exe tools\check_live_web_research.py
```

Expected honest states:

- `PASS / SKIPPED_LIVE`: no provider configured; no live success claimed.
- `FAILED`: provider configured but unavailable, invalid, timed out, or returned invalid JSON.
- `PASS`: SearXNG responded and research returned real public source URLs and citations.
- Research status `PARTIAL`: provider worked, but some public pages could not be read; errors remain visible.

## Disable or Remove Configuration

Remove the current CMD session value:

```bat
set ARIS_SEARXNG_URL=
```

Remove the current PowerShell session value:

```powershell
Remove-Item Env:ARIS_SEARXNG_URL -ErrorAction SilentlyContinue
```

For project configuration, remove or empty `web_search.searxng_url` in `data/config.json`.

## Troubleshooting

### NOT_CONFIGURED

Set `ARIS_SEARXNG_URL` in the current session or configure `data/config.json`, then rerun the live checker.

### FAILED or Connection Refused

Confirm SearXNG is running and listening on `127.0.0.1:8080`. Check that the configured port matches the actual port.

### No Internet

The local SearXNG page may open while its search engines cannot reach the internet. A.R.I.S. will report empty or partial results rather than inventing sources.

### Empty Results

Try the harmless query `Python official documentation` directly in SearXNG. Review enabled engines and SearXNG logs.

### Timeout

Confirm the service is responsive. Increase `web_search.timeout_seconds` only after checking the local service and network.

### HTML or Error Instead of JSON

Open the JSON verification URL above. Ensure the SearXNG instance permits `format=json`; otherwise A.R.I.S. reports provider failure.

### Provider URL Contains Credentials

Credential-bearing provider URLs are rejected. Keep secrets out of URLs and use a trusted loopback-only local instance.
