from __future__ import annotations

import argparse
import os

import uvicorn

from jarvis.backend.api_security import BIND_HOST_ENV, evaluate_bind_safety


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the localhost-first A.R.I.S. backend.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    safety = evaluate_bind_safety(args.host)
    print(f"Backend API safety: {safety.status} - {safety.message}")
    if not safety.allowed:
        return 2
    os.environ[BIND_HOST_ENV] = args.host
    uvicorn.run("jarvis.backend.server:app", host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

