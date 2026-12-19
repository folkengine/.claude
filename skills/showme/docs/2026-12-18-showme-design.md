# /showme — design (approved 2026-12-18)

**Why:** a quick personal check of how the latest change looks when it runs. For the user only.

**Approaches**
- **A. Demo the last change (picked).** Find the change, then pick the most direct way to see it: render visual output and open it; hand an app to the built-in `run` skill; for library/logic code, write a tiny throwaway demo in the scratchpad, run it, show output (before/after when that helps).
- B. Before/after view of changed code plus existing test/example output. Rejected: shows code, not the result; overlaps `/debrief`.

**Design**
- Location: `~/.claude/skills/showme/SKILL.md` (global).
- Trigger: `/showme`, `/showme <thing>` (a function, file or commit); also "show me how it looks", "let me see it working".
- Steps: (1) find the change — uncommitted diff first, else last commit, or the named `<thing>`; (2) pick the view (visual → render + open; app → `run` skill; library → scratchpad demo); (3) report: one line on what it shows, the output or file path, did it look right.
- Rules: never edit project files (demo code only in the scratchpad); never run state-changing git commands; no commits, no docs; no new tests.
- Non-goals: summaries (`/debrief`), slides (`/presentation`).
- Builder's calls (marked as Claude's): step-1 lookup order; "no new tests".

**Builder's call, recorded after testing (2026-12-18):** step 1 walks back past
non-code commits (max 10) instead of stopping at a docs-only last commit. Reason:
in the baseline, HEAD was a backlog-only commit, and "nothing to run" would have
hidden the real change one commit back. A docs-only *uncommitted* diff still
means "show the doc and stop".
