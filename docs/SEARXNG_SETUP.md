# SearXNG Setup

A.R.I.S. uses SearXNG to obtain real search results before the research agent reads public pages and creates source-backed citations. It does not assume a public SearXNG instance and does not install or start one automatically.

Configure a trusted endpoint with the preferred environment variable:

```powershell
$env:ARIS_SEARXNG_URL = "http://127.0.0.1:8080"
```

For a persistent user-level value in Windows CMD:

```bat
setx ARIS_SEARXNG_URL "http://127.0.0.1:8080"
```

Or add it to `data/config.json`:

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

The legacy `SEARXNG_URL` environment variable remains supported, but `ARIS_SEARXNG_URL` has precedence.

Run the explicit live check:

```powershell
.\.venv\Scripts\python.exe tools\check_live_web_research.py
```

When no provider is configured, the checker exits successfully with `SKIPPED_LIVE`. When an endpoint is configured, the checker performs a harmless JSON search and only passes live verification when real public source URLs and citations are returned.

The configured SearXNG endpoint may use localhost. Page reading remains separate and continues to block localhost, private, link-local, and internal URLs.
