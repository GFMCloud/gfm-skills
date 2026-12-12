# Trials: second-opinion

**Draft, 2026-12-12.** Run named prompts and their unnamed controls. Rerun all cases in Claude Code on the candidate before promotion. Earlier results below are historical.

**2026-12-05: still draft.** A Codex try is no longer required (house rule 8, Graham, agent-retro R15), and the trials below were ready for `stable`, but PR #3 then rewrote the Check job's review loop (steps 5 and 6, the report lines) and added "advisor" to the description, with only a listing probe after it. Open before `stable`: rerun the Check-job cases on Haiku (or Sonnet) and Opus on the current text.

House rule 8: tried in Claude Code (Haiku, Sonnet, Opus) before `stable`; a Codex try is optional since 2026-12-05.

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code | 9 of 9 pass (3 cases x Haiku, Sonnet, Opus). The first wording of `announcement-check` went to `doc-vs-reality`; the prompt now asks for independent reviewers and the skill names the boundary | 6 of 6 should, 6 of 6 near-miss. Haiku first answered "are you just agreeing?" without the skill because the test machine's own instructions cover that phrase; rerun with those instructions left out, it loaded the skill | done |
| Codex | not run | not run | optional |

Subagents could start subagents in these runs, so the voices and reviewers were real fresh contexts,
mostly on a different model from the caller. The skill's fallback (no subagents) was not exercised.

**Optional Codex check (not required for `stable` since 2026-12-05).** At minimum the `db-decision` case (to see which
reviewer route Codex takes), one "should" trigger and one near-miss. If run, record the result in
`metadata.codex-check`.

**2026-10-28, after the grill merge.** The description now ends "Not for code review, facts or
interviewing the user." and the body names the grill skill. Rerun on Sonnet with grill installed:
`triggers.yaml` 3 of 3 should loaded second-opinion, 3 of 3 near-misses loaded nothing; grill's 4
should-prompts all loaded grill, none loaded second-opinion.

**2026-12-05, "advisor" added to the description.** Users ask for an "advisor review" more often
than a "second opinion". Probe on Sonnet, one fresh subagent per listing, each shown only the names
and descriptions of this library plus a private pack, asked which skill it would load for 8
prompts (the two new should-prompts, one more advisor request, one old should, the two new
near-misses, a skill-pack "advisor review" request and the code-review near-miss). Old and new
description gave the same answers: 4 of 4 should loaded second-opinion, the model question went to
model-choice, the financial advisor to none, the skill-pack request to the pack's own skill, code
review to none. So the listing probe shows no routing gain; the change stands for the wording the
user really uses. Not measured: whether a full session answers an advisor request with an ad-hoc
subagent instead of loading any skill, which is the miss the usage logs suggested.
