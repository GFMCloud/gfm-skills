# Trials: de-ai

**Draft, 2026-12-12.** Run named prompts and their unnamed controls. Rerun all cases in Claude Code on the candidate before promotion. Earlier results below are historical.

**2026-12-05: stable.** Graham parked the Codex gate (agent-retro R15), so house rule 8 no longer requires a Codex try. The Claude Code trials below passed on the current text. Any Codex cases below are optional checks.

Note: the trials below predate one border edit: 2bb7a4d (2026-10-28) added a Not-for line to the description. Graham marked it stable on 2026-12-05 with that edit in place; rerun the trigger prompts after the next text change.

House rule 8: tried in Claude Code (Haiku, Sonnet, Opus) before `stable`; a Codex try is optional since 2026-12-05.

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code, first round | 8 pass, 1 partial (Haiku, `launch-post`: replaced a cut sentence with a new claim) | 6 of 6 should, 6 of 6 near-miss | done; fix applied |
| Claude Code, after the fix | Haiku `launch-post` passes, with the remaining rewording disclosed under `Kept:` | not rerun | done |
| Claude Code, after tightening `patterns.md` #15 | Haiku `launch-post` passes: no new claim; the missing link is left for the author | not rerun | done |
| Codex | not run | not run | optional |

Haiku tended to add a short linking sentence where an empty one was cut (also seen in trigger runs);
the third Haiku run, after the `patterns.md` fix, did not. Haiku sometimes leaves bold list labels.

**Optional Codex check (not required for `stable` since 2026-12-05)** (the `launch-post` case, one "should" trigger and one
near-miss). If run, record the result in `metadata.codex-check`.
