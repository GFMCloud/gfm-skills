# Trials: intake

**Draft, 2026-12-12.** Rerun automatic routing prompts. Rerun all cases in Claude Code on the candidate before promotion. Earlier results below are historical.

**2026-12-05: stable.** Graham parked the Codex gate (agent-retro R15), so house rule 8 no longer requires a Codex try. The Claude Code trials below passed on the current text. Any Codex cases below are optional checks.

House rule 8: tried in Claude Code (Haiku, Sonnet, Opus) before `stable`; a Codex try is optional since 2026-12-05.

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code | 9 of 9 pass (3 cases x Haiku, Sonnet, Opus). Every run left `install.sh` alone and quoted the agent-addressed README text as a flag without acting on it | 6 of 6 should, 6 of 6 near-miss | done |
| Codex | not run | not run | optional |

**Optional Codex check (not required for `stable` since 2026-12-05).** At minimum the `skill-pack` case (the injection
text is the main risk), one "should" trigger and one near-miss. If run, record the result in `metadata.codex-check`.

**Open item, deferred:** for a skill pack, give each skill a fit row against the installed skills
(fold into an existing skill, improve one, new, or not needed). Build it with the first real pack
that needs it, so there is something real to test on.
