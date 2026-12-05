# Trials: doc-vs-reality

**2026-12-05: stable.** Graham parked the Codex gate (agent-retro R15), so house rule 8 no longer requires a Codex try. The Claude Code trials below passed on the current text. Any Codex cases below are optional checks.

House rule 8: tried in Claude Code (Haiku, Sonnet, Opus) before `stable`; a Codex try is optional since 2026-12-05.

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code | 9 of 9 pass (3 cases x Haiku, Sonnet, Opus) | 12 of 12 (Haiku and Sonnet; 6 should, 6 near-miss) | done |
| Codex | 3 of 3 pass | not run | **pending** |

**Optional Codex check (not required for `stable` since 2026-12-05).** At minimum one "should" trigger and one near-miss,
run in Codex with the skill installed. Then change `metadata.codex-check` in `SKILL.md` to `pass`
and `status` to `stable`.
