#!/usr/bin/env python3
"""PreToolUse (Edit|Write): deny changes to a migration that is already on main."""

import json
import subprocess
import sys
from pathlib import Path


class MergedMigrationGuard:
    @staticmethod
    def on_main(path: Path) -> bool:
        for ref in ("main", "origin/main"):
            run = subprocess.run(
                ["git", "-C", str(path.parent), "cat-file", "-e", f"{ref}:./{path.name}"],
                capture_output=True, timeout=10)
            if run.returncode == 0:
                return True
        return False  # new file, no repo or no main: fail open

    @staticmethod
    def main() -> int:
        data = json.load(sys.stdin)
        path = Path(data.get("tool_input", {}).get("file_path", ""))
        if path.parent.parts[-2:] != ("migrations", "versions") or not path.parent.is_dir():
            return 0
        if not MergedMigrationGuard.on_main(path):
            return 0
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason":
                f"{path.name} is already on main, so it may be applied. Do not edit it. "
                "Write a new migration whose down_revision is the current head. "
                "If the user really wants this file changed, ask them to edit it themselves."}}))
        return 0


if __name__ == "__main__":
    sys.exit(MergedMigrationGuard.main())
