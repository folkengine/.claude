# Fix catalog

Each fix is the smallest change that closes one finding. Match the repo's
existing style: if its Makefile documents targets with a comment line above
and an `echo` list in `help`, follow that style instead of adding `##`.

| Finding | Fix | Watch out for |
|---|---|---|
| Target has no purpose line | Add `## <purpose>` at the end of its rule line, so the self-documenting `help` prints it | Write what the target does (read `make -n`), not what its name suggests |
| No `help` target | Add the self-documenting `help` target below, and name `make help` in the README | Only when no `help` exists. Never replace a hand-written one |
| `help` misses targets | Self-documenting help: add the missing `##` lines. Hand-written help: add the missing `echo` lines | |
| Hidden target a person would run | Give it a purpose line. If it does a basic job, also add one line to the README's usage section | Internal helper targets need only the purpose line |
| Broken promise in primary docs | Correct the doc to the command that works now | When the documented command is the better design, offer "Fix the doc" or "Add the target" and let the user pick |
| Broken promise in a guide under `docs/` | Same as above | Plans, EPICs and history are not guides: leave them |
| Prerequisites missing or wrong | Add or update a Prerequisites list, with versions read from the pins (`rust-toolchain.toml`, `.tool-versions`, `rust-version`, `engines`, `requires-python`) | Never a version from memory |
| Success not described | Add one line after the step: "You should see …" | Read mode: only when the recipe makes the output certain. Otherwise suggest `/plastic run` |
| Machine-specific absolute path | Replace it with `$(CURDIR)`, `$(HOME)`, or a `?=` variable with the old value as default | Keep the behaviour on the author's machine the same |
| Knob exists but is undocumented | Add a short table to the README: variable, default, what it does | |
| Variable a user would set from the environment uses `=` or `:=` | Change it to `?=` | This changes behaviour only when that env var is already set. Say so in the question |
| Basic job has no target | Add a thin target that wraps the command the docs already give, with a purpose line | Never invent new behaviour. A library needs no `run` |
| No `install-tools` / `doctor` | `doctor`: check each listed prerequisite with `command -v` and print what is missing. `install-tools`: install them, and say so in its purpose line | `install-tools` writes outside the repo; never run it during the audit |
| No Makefile | A thin Makefile that wraps the native commands, with the `help` target | In a dev-playbook repo, suggest `/dev-playbook update` instead |
| Dead-looking target | No fix. Report it | Never remove a target |

## The self-documenting `help` target

```makefile
help:  ## list every target with its purpose
	@grep -hE '^[a-zA-Z0-9_./-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  make %-16s %s\n", $$1, $$2}'
```

Add `help` to `.PHONY` if the Makefile has one. Do not change the default
target to `help` unless the user asks: the default may be what CI or the
author's habits run.

## The `doctor` target (shape)

```makefile
doctor:  ## check that the prerequisites in the README are installed
	@for tool in cargo rustc betterleaks; do \
		command -v $$tool >/dev/null 2>&1 && echo "ok       $$tool" || echo "MISSING  $$tool"; \
	done
```

List the tools the README's prerequisites name, in the same order.
