# Trials: second-opinion

**2026-12-05: stable.** Graham parked the Codex gate (agent-retro R15), so house rule 8 no longer requires a Codex try. The Claude Code trials below passed on the current text. Any Codex cases below are optional checks.

House rule 8: tried in Claude Code (Haiku, Sonnet, Opus) before `stable`; a Codex try is optional since 2026-12-05.

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code | 9 of 9 pass (3 cases x Haiku, Sonnet, Opus). The first wording of `announcement-check` went to `doc-vs-reality`; the prompt now asks for independent reviewers and the skill names the boundary | 6 of 6 should, 6 of 6 near-miss. Haiku first answered "are you just agreeing?" without the skill because the test machine's own instructions cover that phrase; rerun with those instructions left out, it loaded the skill | done |
| Codex | not run | not run | **pending** |

Subagents could start subagents in these runs, so the voices and reviewers were real fresh contexts,
mostly on a different model from the caller. The skill's fallback (no subagents) was not exercised.

**Optional Codex check (not required for `stable` since 2026-12-05).** At minimum the `db-decision` case (to see which
reviewer route Codex takes), one "should" trigger and one near-miss. Then change
`metadata.codex-check` in `SKILL.md` to `pass` and `status` to `stable`.

**2026-10-28, after the grill merge.** The description now ends "Not for code review, facts or
interviewing the user." and the body names the grill skill. Rerun on Sonnet with grill installed:
`triggers.yaml` 3 of 3 should loaded second-opinion, 3 of 3 near-misses loaded nothing; grill's 4
should-prompts all loaded grill, none loaded second-opinion.
