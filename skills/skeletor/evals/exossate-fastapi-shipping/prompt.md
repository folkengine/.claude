---
tags: [skill-creator]
max_turns: 120
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

parcelo/ is our shipping backend. I want a hollow version of it: the same app, but every endpoint is a fake that gives back a canned answer. No database, no redis, nothing real. Just the foundation, as basic as it gets, so a new hire can see how it's put together and run it.
