#!/usr/bin/env python3
"""Convenience client for the AARE-X retrieval ingestion endpoint.

Usage:
  python scripts/ingest.py                      # ingest everything in the mounted corpus/ dir
  python scripts/ingest.py path/to/file.md ...  # ingest specific local files inline
  RETRIEVAL_URL=http://localhost:8003 python scripts/ingest.py

Uses only the standard library so it runs anywhere without extra installs.
"""
import json
import os
import sys
import urllib.request

BASE = os.getenv("RETRIEVAL_URL", "http://localhost:8003").rstrip("/")
ENDPOINT = f"{BASE}/api/v1/ingest"


def post(payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        ENDPOINT, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    files = sys.argv[1:]
    if not files:
        # Corpus-directory mode: ingest whatever is mounted at the service's CORPUS_DIR.
        print(f"Triggering corpus ingestion via {ENDPOINT} ...")
        result = post({})
    else:
        documents = []
        for path in files:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                documents.append({
                    "title": os.path.splitext(os.path.basename(path))[0],
                    "content": f.read(),
                    "source": os.path.basename(path),
                })
        print(f"Ingesting {len(documents)} file(s) inline via {ENDPOINT} ...")
        result = post({"documents": documents})

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
