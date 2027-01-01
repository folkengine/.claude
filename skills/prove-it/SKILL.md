---
name: "prove-it"
description: "Use when the user types /prove-it, or asks to prove a change works, define what done means, or have a fresh agent check finished work. Not for a quick look at a change (/showme)."
---

# /prove-it

"Done" is a claim. This skill turns it into evidence: agree what proof looks like, gather it through the public surface, then have an agent that did not do the work try to break it.

| Invocation | Does |
|---|---|
| `/prove-it plan <task>` | Step 1 only, before work starts |
| `/prove-it` | All steps, on the uncommitted change, else the latest commit that changes code |
| `/prove-it <commit, path or document>` | All steps, on that target |

## 1. Write the proof contract

Three to seven lines. Each line has a **claim** about behaviour, the **evidence** that would settle it, and what a **failure** would look like.

| Work | Evidence that counts |
|---|---|
| Library | A call through the public API, with output compared to a value worked out independently of the code |
| CLI or TUI | The real command, its output and its exit code |
| Web page | The page opened in a browser, the changed path clicked through, a screenshot that was looked at |
| Automation | One real example run from end to end against a safe target |
| Document or report | Every number and factual claim traced to its source |

"All tests pass" is never a whole contract. Include at least one line about something nearby that must **not** have changed.

If the contract depends on a decision only the user can make, ask. Otherwise show it and continue.

## 2. Gather the evidence

- Run the repo's own gate first (`make ayce` where it exists). It is the floor, not the proof.
- Work through the contract the way a user of the code would. If the repo has a `FEATURES.md`, use its steps for the affected features.
- Keep commands and trimmed output for each line.
- Never send, publish, pay, deploy or delete real data to get evidence. Use a dry run or a fake, and say so.

## 3. Check that the tests can fail

For each test added or changed with this work, break the behaviour it covers in a throwaway copy and run it. A test that stays green proves nothing: report it as hollow. Look for expected values copied from the implementation's own output.

In Rust, if `cargo-mutants` is already installed, run it on the changed files instead of breaking code by hand.

## 4. Hand it to a fresh checker

Start a subagent with a clean context. Give it only:

- the original request, in the user's words
- the contract
- the diff or the finished document, and how to run it

Do not give it your reasoning, your evidence or your opinion that it works. Tell it to assume something is broken, find it, try the surrounding features as well as the new one, and report reproduction steps. It changes no project files.

If subagents are not available, say that the check was not independent and give the user a prompt to paste into a new session. Do not grade your own work and call it independent.

Reproduce each finding before you act on it. Fix confirmed defects if fixing is part of the task, then repeat the affected contract lines. Stop after two rounds and report what is left: two agents correcting each other indefinitely is not progress.

## 5. Report

```
**Verdict:** PROVEN / NOT PROVEN / PARTLY PROVEN
| Claim | Evidence | Result |
**Checker found:** <confirmed defects, or "nothing it could reproduce">
**Hollow tests:** <names, or none>
**Not checked:** <what this run could not see>
```

- PROVEN needs evidence on every line and an independent check.
- "Not checked" is never left blank. There is always something.
- If a confirmed defect has now happened twice, suggest `/twice`.

## Match the effort to the stakes

For a throwaway prototype, do steps 1 and 2 and say the rest was skipped. For anything that cannot be undone, do every step and leave the final action to the user.