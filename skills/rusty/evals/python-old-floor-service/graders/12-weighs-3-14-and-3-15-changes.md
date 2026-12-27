---
type: llm
focus: trace
weight: 1
---

The report weighs at least two features or changes from Python 3.14 or 3.15 against real ledgerd code (for example lazy imports for the deferred imports in cli.py, frozendict for the MappingProxyType in config.py, sentinel for _MISSING, free threading for reconcile, the get_event_loop change, the UTF-8 default), states the version of each correctly, and for each either names the site it applies to or gives a reason for rejecting it
