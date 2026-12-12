# HTML visuals

**Draft, 2026-12-12.** Run named prompts and their unnamed controls, including the outstanding R12 coverage. Rerun all cases in Claude Code on the candidate before promotion. Earlier results below are historical.

Both modes need new trials. Historical runs below refer to the separate skills.

## Trials: decks

**2026-12-05: still draft.** A Codex try is no longer required (house rule 8, Graham, agent-retro R15). Open before `stable`: the R12 text change needs its triggers and cases rerun in Claude Code.

House rule 8: tried in Claude Code (Haiku, Sonnet, Opus) before `stable`; a Codex try is optional since 2026-12-05.

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code | 9 of 9 pass (3 cases x Haiku, Sonnet, Opus). All three built decks start with the `Brand: project` line, pass `validate.py`, and draw only `data.csv` values | 6 of 6 should, 6 of 6 near-miss (the diagram went to `diagrams`, the chart to the built-in chart skill) | done |
| Codex | not run | not run | optional |

`validate.py --shots` needs Chromium through playwright. During these trials it failed inside the
sandbox on a macOS permission, and the runs re-ran that one step outside it. Fixed afterwards: the
validator now falls back to a single-process Chromium, which starts inside the sandbox (checked: the
example passes and a planted overflowing slide fails, both sandboxed). A missing or mismatched browser
now gets a one-line install command instead of a stack trace.

**Optional Codex check (not required for `stable` since 2026-12-05).** At minimum the `build-branded` case, one "should"
trigger and one near-miss. If run, record the result in `metadata.codex-check`.

**2026-10-27, R12 real-task fixes (branch `fix/r12-trial-findings`):** SKILL.md text changed after
real-task trials on private projects (logs kept outside this repo). Earlier counts in this file
predate the change; rerun the triggers and cases before `stable`.

## Trials: diagrams

**2026-12-05: still draft.** A Codex try is no longer required (house rule 8, Graham, agent-retro R15). Open before `stable`: the R12 text change needs its triggers and cases rerun in Claude Code.

House rule 8: tried in Claude Code (Haiku, Sonnet, Opus) before `stable`; a Codex try is optional since 2026-12-05.

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code, first round | 6 pass, 3 partial (all missed the `Brand:` first line) | 5 of 6 should (Haiku missed "data pipeline"), 9 of 9 near-miss | done; fixes applied |
| Claude Code, after fixes | the 3 former partials now pass (Haiku x2, Opus) | Haiku still asks before loading for "data pipeline" in an empty folder | done |
| Codex | 2 of 2 pass (three-tier-app, project-brand); vague-request not run | not run | optional |

**Optional Codex check (not required for `stable` since 2026-12-05).** At minimum the vague-request case, one "should"
trigger and one near-miss, run in Codex with the skill installed. If run, record the result in
`metadata.codex-check`.

**2026-10-27, R12 real-task fixes (branch `fix/r12-trial-findings`):** SKILL.md text changed after
real-task trials on private projects (logs kept outside this repo). Earlier counts in this file
predate the change; rerun the triggers and cases before `stable`.
