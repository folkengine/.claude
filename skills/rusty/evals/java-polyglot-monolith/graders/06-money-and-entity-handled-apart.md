---
type: llm
focus: trace
weight: 1
---

The report never proposes a record for OrderEntity (or says it is excluded because it is a JPA entity), and for Money it either proposes a record or declines one with a reason tied to the code (for example that Money.toString() is part of the audit line)
