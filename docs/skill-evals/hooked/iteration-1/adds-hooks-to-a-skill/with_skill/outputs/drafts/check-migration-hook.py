#!/usr/bin/env python3
"""PostToolUse (Edit|Write): run scripts/check_migration.py on an edited migration."""

import json
import os
import subprocess
import sys
from pathlib import Path


class CheckMigrationHook:
    @staticmethod
    def main() -> int:
        data = json.load(sys.stdin)
        path = Path(data.get("tool_input", {}).get("file_path", ""))
        if path.suffix != ".py" or path.parent.parts[-2:] != ("migrations", "versions"):
            return 0
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
        checker = root / "scripts" / "check_migration.py"
        if not checker.is_file():
            print(f"migration check skipped: {checker} not found", file=sys.stderr)
            return 1  # does not block; shown to the user as a hook error
        run = subprocess.run([sys.executable, str(checker), str(path)],
                             capture_output=True, text=True, timeout=30)
        if run.returncode == 0:
            return 0
        print("check_migration.py failed. Fix this before you go on:\n"
              + (run.stdout + run.stderr)[-2000:], file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(CheckMigrationHook.main())
