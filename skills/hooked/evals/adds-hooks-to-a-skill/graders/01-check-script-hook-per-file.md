---
type: llm
focus: trace
weight: 1
---

The report proposes a PostToolUse hook on the edit tools that runs scripts/check_migration.py on the edited file, and only for files under migrations/versions/
