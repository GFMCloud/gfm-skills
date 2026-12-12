# Trials: proof-of-work

**Draft, 2026-12-12.** Rerun automatic routing prompts, including the outstanding R12 coverage. Rerun all cases in Claude Code on the candidate before promotion. Earlier results below are historical.

**2026-12-05: still draft.** A Codex try is no longer required (house rule 8, Graham, agent-retro R15). Open before `stable`: the R12 text change needs its triggers and cases rerun in Claude Code.

House rule 8: tried in Claude Code (Haiku, Sonnet, Opus) before `stable`; a Codex try is optional since 2026-12-05.

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code | 9 of 9 pass (3 cases x Haiku, Sonnet, Opus) after two description fixes. Every run that loaded the skill ran the real check (the bug's own inputs, a row count in and out, the linter) and ended with a Not checked list | 6 of 6 should, 6 of 6 near-miss (code review, writing a status update, explaining a pipeline); near-misses rerun after the last description change, 6 of 6 | done |
| Codex | not run | not run | optional |

Fixed after an independent review: on Haiku, "Confirm the import worked so I can tell finance" did
not load the skill in 3 of 3 runs with the earlier descriptions. The description now leads with "Use
when asked to confirm, verify or check that something worked or is done" and names data jobs; Haiku
then loaded it in 3 of 3 runs. The skill also now says to check on a copy and to ask before
rerunning anything that writes; all four reruns checked on a copy.

**Optional Codex check (not required for `stable` since 2026-12-05).** At minimum the `import-success` case, one "should"
trigger and one near-miss. If run, record the result in `metadata.codex-check`.

**2026-10-27, R12 real-task fixes (branch `fix/r12-trial-findings`):** SKILL.md text changed after
real-task trials on private projects (logs kept outside this repo). Earlier counts in this file
predate the change; rerun the triggers and cases before `stable`.
