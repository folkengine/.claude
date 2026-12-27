#!/usr/bin/env python3
"""Save a run's timing.json from the numbers in its completion notice.

    save_timing.py <run-dir> <total_tokens> <duration_ms> [<transcript.jsonl>]

With a transcript, also records the wall-clock span between its first and last line.
"""

import datetime
import json
import sys
from pathlib import Path


class Timing:
    @staticmethod
    def wall_clock(transcript):
        stamps = []
        for line in open(transcript, errors="ignore"):
            try:
                stamp = json.loads(line).get("timestamp")
            except ValueError:
                continue
            if stamp:
                stamps.append(datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")))
        return round((max(stamps) - min(stamps)).total_seconds(), 1) if stamps else None

    @staticmethod
    def main(argv):
        run, tokens, millis = Path(argv[1]), int(argv[2]), int(argv[3])
        data = {"total_tokens": tokens, "duration_ms": millis, "total_duration_seconds": round(millis / 1000, 1)}
        if len(argv) > 4:
            data["wall_clock_seconds"] = Timing.wall_clock(argv[4])
        (run / "timing.json").write_text(json.dumps(data, indent=2) + "\n")
        print(run, data)


if __name__ == "__main__":
    Timing.main(sys.argv)
