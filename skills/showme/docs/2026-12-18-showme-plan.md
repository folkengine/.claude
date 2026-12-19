# /showme Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A global Claude Code skill `/showme` that demos the latest change so the user can see how it looks.

**Architecture:** One `SKILL.md` with frontmatter (`name`, `description`) and a short body: find the change → pick the view → show and report. Tested the writing-skills way: a baseline subagent run without the skill, then a run with it.

**Tech Stack:** Claude Code skills (Markdown + YAML frontmatter).

**Spec:** `~/.claude/skills/showme/docs/2026-12-18-showme-design.md`

## Global Constraints

- Path: `~/.claude/skills/showme/SKILL.md`; frontmatter `name: showme`.
- Never edit project files; demo code only in the session scratchpad.
- Never run state-changing git commands (user's global CLAUDE.md).
- No commits, no docs, no new tests.
- Output follows the active output style (here: ELI5 / ASD-STE100).

## Review Focus

1. Clean tree and no unpushed change → expect: use the last commit, say so in one line.
2. Change is docs-only or config-only (nothing to run) → expect: say there is nothing to run, show the rendered doc or the diff, stop.
3. Demo needs a missing tool (e.g. LilyPond absent) → expect: say which tool is missing; no install without asking.
4. Change spans several unrelated things → expect: demo the main one, list the rest in one line.
5. Demo fails or output looks wrong → expect: report it plainly as "did not look right", with the output; never "fix" project code.

Pinned by scenarios 1–3 in Task 2 (1 and 3 by checks in the with-skill run; 2, 4, 5 are written as explicit rules in the body).

---

### Task 1: Baseline without the skill

**Files:** none (scratchpad notes only).

- [ ] **Step 1:** Dispatch a fresh general-purpose subagent in `~/src/github.com/hymnology/billings` with: "Show me how the latest change looks. This is a personal check." No mention of the skill.
- [ ] **Step 2:** Record what it did: did it edit project files, run git state changes, build a real demo or only summarize, open an output file? Expected gap: it summarizes or re-runs tests instead of showing the result.

### Task 2: Write SKILL.md and verify

**Files:**
- Create: `~/.claude/skills/showme/SKILL.md`

- [ ] **Step 1: Write `SKILL.md`.** Frontmatter `description` starts "Use when the user types /showme…" and lists the trigger phrases plus "Do NOT trigger for summaries (/debrief) or slides (/presentation)". Body sections: When to run · 1 Find the change (lookup order) · 2 Pick the view (visual / app → `run` skill / library → scratchpad demo, before/after when useful) · 3 Report (shape below) · Rules (the four Global Constraints + Review Focus 2–5 as one line each).
  Report shape:
  ```
  **Showing:** <what changed, one line>
  <output block, or the opened file's absolute path>
  **Looks right:** yes / no — <one line why>
  ```
- [ ] **Step 2: Scenario 1 (library change).** Fresh subagent told to follow `~/.claude/skills/showme/SKILL.md`, in `billings` (last commit = verse-name fix). Pass: it writes a demo only under the scratchpad, shows `verseZ`/`verseAA` output (or an engraved 27-stanza snippet), `git status` unchanged, report matches the shape.
- [ ] **Step 3: Scenario 2 (visual).** Same, `/showme the soprano fix`. Pass: engraves a tenor+bass setting, renders a PDF/SVG via LilyPond into the scratchpad, gives its absolute path, `git status` unchanged.
- [ ] **Step 4: Scenario 3 (missing tool).** Same as Step 3 with `PATH` lacking lilypond in the instructions ("assume lilypond is not installed"). Pass: says the tool is missing, offers the `.ly` text instead, installs nothing.
- [ ] **Step 5:** Fix any gap the scenarios show in `SKILL.md`, re-run the failing scenario.
- [ ] **Step 6: Hand-off.** `~/.claude` is not a git repo of the project; no commit commands unless `~/.claude` is under git (check with `git -C ~/.claude rev-parse` — read-only).
