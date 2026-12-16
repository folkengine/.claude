# Host mode (no container engine)

Use this only when the user chose "scan on the host" in step 1. It replaces
steps 2–3 of SKILL.md; steps 4–7 stay the same. Everything is still static:
the target's code never runs. What you lose is the second wall — a parser bug
in git or a scanner would run on the user's machine — so "no sandbox" is the
first gap in Coverage.

## Extra rules on the host

- **Clone** (git URL targets) with the same hardening the sandbox uses, and
  show the command first:

  ```bash
  GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null -c core.fsmonitor=false \
    -c protocol.ext.allow=never -c protocol.file.allow=never \
    clone --no-recurse-submodules <url> <workdir>/repo
  ```

- **Local repo you didn't just clone: read `.git/config` before any git
  command.** Keys like `core.fsmonitor`, `core.pager`, `core.sshCommand`,
  `core.hooksPath`, `diff.external`, `filter.*`, or `!`-aliases execute
  programs when git runs. The tripwire inventory reports them
  (`git.safe_to_run_git`). If any are set, don't run git there; say so in
  Coverage. Otherwise use `git -C "$R" -c core.fsmonitor=false
  -c core.hooksPath=/dev/null --no-pager …`.

## Inventory and tools

```bash
python3 -I <skill-dir>/scripts/tripwire.py inventory "$R"
```

It reports ecosystems, manifests and lockfiles, file and line counts,
binaries, git facts, and which scanners are installed vs. missing **for the
ecosystems this repo actually uses**, with a one-line install command.

If relevant scanners are missing, stop and ask the user — one question, two
options: install the listed ones (show the exact line the inventory prints),
or continue without them. Do not install anything without a yes. If they
decline, continue; every missing scanner becomes a named gap in Coverage,
and the manual review goes deeper on the areas that scanner would have
covered.

## Tripwires and scanners

```bash
python3 -I <skill-dir>/scripts/tripwire.py scan "$R" --json > <workdir>/raw/tripwire.json
python3 -I <skill-dir>/scripts/tripwire.py scan "$R" > <workdir>/raw/tripwire.md
```

Then run each installed, relevant scanner exactly as
[scanners.md](scanners.md) says, from outside the repo, writing raw output
to `<workdir>/raw/`. Record each as `ran` / `missing` / `skipped (why)` with
its version; that table goes into Coverage verbatim.
