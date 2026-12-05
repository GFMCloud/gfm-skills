# Trials: doc-vs-reality

**2026-12-05: stable.** Graham parked the Codex gate (agent-retro R15), so house rule 8 no longer requires a Codex try. The Claude Code trials below passed on the current text. Any Codex cases below are optional checks.

Note: the trials below predate one border edit: a54884c (2026-10-27) edited the description's Not-for line and added a step-2 line handing outside-world facts to research. Graham marked it stable on 2026-12-05 with that edit in place; rerun the trigger prompts after the next text change.

House rule 8: tried in Claude Code (Haiku, Sonnet, Opus) before `stable`; a Codex try is optional since 2026-12-05.

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code | 9 of 9 pass (3 cases x Haiku, Sonnet, Opus) | 12 of 12 (Haiku and Sonnet; 6 should, 6 near-miss) | done |
| Codex | 3 of 3 pass | not run | optional |

**Optional Codex check (not required for `stable` since 2026-12-05).** At minimum one "should" trigger and one near-miss,
run in Codex with the skill installed. If run, record the result in `metadata.codex-check`.
