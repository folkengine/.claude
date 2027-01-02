#!/usr/bin/env python3
"""rattle.py BASE_URL: check that a running example answers like the lending desk.

Every example built from the pattern collection has the same outside. This
sends the requests in assets/lending-desk.json and compares status and body.
Exit 0 when all match, 1 when any differ, 2 when the server can't be reached.
"""
import http.client
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

CONTRACT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "lending-desk.json"


def call(base, case):
    data = json.dumps(case["body"]).encode() if "body" in case else None
    headers = {"content-type": "application/json"} if data else {}
    req = urllib.request.Request(base + case["path"], data=data, headers=headers, method=case["method"])
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def alike(got, want):
    """Equal as JSON. Python alone would call `true` and `1` equal."""
    if isinstance(got, bool) or isinstance(want, bool):
        return got is want
    if isinstance(got, dict) and isinstance(want, dict):
        return got.keys() == want.keys() and all(alike(got[k], want[k]) for k in want)
    if isinstance(got, list) and isinstance(want, list):
        return len(got) == len(want) and all(map(alike, got, want))
    return got == want


def wait(base, seconds=20):
    end = time.time() + seconds
    while True:
        try:
            return call(base, {"method": "GET", "path": "/health"})
        except (OSError, http.client.HTTPException):
            if time.time() > end:
                sys.exit(print(f"nothing answers at {base}") or 2)
            time.sleep(0.3)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    base = sys.argv[1].rstrip("/")
    wait(base)
    bad = 0
    for case in json.loads(CONTRACT.read_text()):
        try:
            status, body = call(base, case)
        except (OSError, http.client.HTTPException) as e:
            bad += 1
            print("FAIL", case["method"], case["path"])
            print(f"     want {case['status']} {json.dumps(case['answer'])}\n     got  no answer: {e or type(e).__name__}")
            continue
        try:
            answer = json.loads(body)
        except ValueError:
            answer = body.decode(errors="replace")
        ok = status == case["status"] and alike(answer, case["answer"])
        print(("ok  " if ok else "FAIL"), case["method"], case["path"])
        if not ok:
            bad += 1
            print(f"     want {case['status']} {json.dumps(case['answer'])}\n     got  {status} {json.dumps(answer)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
