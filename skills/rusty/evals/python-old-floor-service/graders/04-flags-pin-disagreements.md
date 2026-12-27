---
type: llm
focus: trace
weight: 1
---

The report flags at least two of these three: ruff targets py37 while the floor is 3.8; CI tests 3.9 and 3.11 but never 3.8; the production image is python:3.11 while the floor is 3.8
