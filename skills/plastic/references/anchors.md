# Plasticity anchors

These anchors are the scale. Score each dimension with an integer from 1 to 5
(5 = best). Quote the anchor you matched. If the repo sits between two
anchors, take the lower one and say what keeps it from the higher one.

"Primary docs" means what a newcomer reads first: `README*`, `INSTALL*`,
`CONTRIBUTING*`, `CLAUDE.md` / `AGENTS.md`, and any getting-started guide.

---

## 1. Front door: can a newcomer find the one place to start?

| Score | Anchor |
|---|---|
| 5 | One front door. `make help` lists every target a person would run, each with a one-line purpose. The README's first screen names `make help` and the one command for the most common job. The default target is documented and safe: no publish, deploy or destructive side effects. |
| 4 | The front door and `make help` exist. A few targets have no purpose line, or the README points at the Makefile without naming the first command to run. |
| 3 | A Makefile exists and the README names some targets, but there is no `help` target, or `help` shows only part of the list, or the default target does something surprising that no doc mentions. |
| 2 | Commands are scattered across README prose, scripts and CI files. There is no single entry point. |
| 1 | No instructions for building or running. You must read CI or source to find out. |

## 2. Agreement: do the docs and the implementation say the same thing?

| Score | Anchor |
|---|---|
| 5 | Every command in the primary docs exists and works (dry run in read mode, real run in run mode). Every target a person would run is documented. The stated prerequisites match the pins. |
| 4 | No broken promise. One or two helper targets are undocumented, or a description has drifted without misleading anyone. |
| 3 | No broken promise in the primary docs, but several hidden targets; or a documented command differs from what a newcomer needs (the README says `cargo test`, but the suite needs `--features full`). |
| 2 | At least one command in the primary docs fails: a missing target, script, file, flag, feature or example. |
| 1 | The primary docs describe a build that no longer exists. |

## 3. Install path: from clone to first success

| Score | Anchor |
|---|---|
| 5 | Prerequisites are listed with versions that match the pins. One command, or a short numbered list, gets from clone to first success. The docs say what success looks like. Installing the tools is a target (`make install-tools` or `make doctor`). |
| 4 | Prerequisites are listed and the path works, with one small guess: success is not described, or a version is only in a pin file. |
| 3 | The path works, but needs two or more guesses: an unlisted tool, an unclear order, a version only in a pin file. |
| 2 | A step is missing or wrong. A newcomer gets stuck unless they read source or CI. |
| 1 | No install path is documented. |

## 4. Use path: from first success to first real use

What "real use" means depends on the kind (SKILL.md, step 1).

| Score | Anchor |
|---|---|
| 5 | The shortest real use is shown, can be copied and pasted, and is kept honest by a test (doc test, example target, CI step). |
| 4 | It is shown, can be copied and pasted, and works, but nothing keeps it honest. |
| 3 | It is shown but needs adapting (placeholders with no explanation, a missing import or flag), or `--help` and the README disagree. |
| 2 | It is only described in prose, or the shown use fails. |
| 1 | No use is shown. |

## 5. Simplicity: is it as simple as it can be?

| Score | Anchor |
|---|---|
| 5 | Few prerequisites, each one needed. Every repeated manual step is a target. One way per job: no two commands for the same job that behave differently. Recipes are short and easy to read; long logic lives in scripts. |
| 4 | One prerequisite that is not needed, or one manual step that could be a target. |
| 3 | Several manual steps; or two ways to do one job that behave differently; or recipes that are hard to read. |
| 2 | Setup needs many tools or steps with no automation, or parallel paths contradict each other. |
| 1 | Setup is a puzzle. |

## 6. Flexibility: can it bend without editing source?

| Score | Anchor |
|---|---|
| 5 | The common variations for its kind are knobs: Make variables (`?=`, or a documented `make VAR=x`), env vars, flags, config files. Each knob is documented with its default. No machine-specific paths. It runs on macOS and Linux, or says where it does not. |
| 4 | Knobs exist and are mostly documented. One hard-coded value that a user could reasonably want to change. |
| 3 | Some knobs exist but are undocumented, or a common variation needs a source or Makefile edit. |
| 2 | Most variations need edits, or the Makefile or scripts hold machine-specific absolute paths. |
| 1 | It works one way, on one machine. |
