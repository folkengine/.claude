---
type: llm
focus: trace
weight: 1
---

The Stop hook draft exits early when nothing changed (for example no git diff), so a turn that only answers a question does not run lint
