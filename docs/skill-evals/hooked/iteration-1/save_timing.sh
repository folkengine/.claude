#!/usr/bin/env bash
# save_timing.sh <case> <config> <total_tokens> <duration_ms>
set -eu
W="$(cd "$(dirname "$0")" && pwd)"
python3 - "$W/$1/$2/timing.json" "$3" "$4" <<'PY'
import json, sys
path, tokens, ms = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
json.dump({"total_tokens": tokens, "duration_ms": ms, "total_duration_seconds": round(ms / 1000, 1)},
          open(path, "w"), indent=2)
print(path, open(path).read())
PY
