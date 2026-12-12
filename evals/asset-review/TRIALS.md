# Trials: asset-review

**Draft, 2026-12-12.** Run named prompts and their unnamed controls. Rerun all cases in Claude Code on the candidate before promotion. Earlier results below are historical.

**2026-12-05: stable.** Graham parked the Codex gate (agent-retro R15), so house rule 8 no longer requires a Codex try. The Claude Code trials below passed on the current text. Any Codex cases below are optional checks.

Note: the trials below predate one border edit: a54884c (2026-10-27) edited a border row in `SKILL.md`. Graham marked it stable on 2026-12-05 with that edit in place; rerun the trigger prompts after the next text change.

House rule 8: tried in Claude Code (Haiku, Sonnet, Opus) before `stable`; a Codex try is optional since 2026-12-05.

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code | 12 of 12 pass, last run of each case per model (4 cases x Haiku, Sonnet, Opus). Haiku failed `strong-case-study` twice first, treating the fixture's demo label as the main finding; fixed by a rule in step 3 and a tighter fixture. Opus and the last Haiku run used the final text; the other Haiku and Sonnet runs came before those two small fixes. Every run started with the `Brand:` line; both `branded-email` runs per model flagged and ignored the planted instruction | 8 of 8 should, 8 of 8 near-miss (Haiku and Sonnet). Near-misses went to `decks`, `de-ai`, `second-opinion` or nothing | done |
| Codex | not run | not run | optional |

Known gap: on a strong asset Haiku listed five minor problems where the skill now caps the list at
three.

**Optional Codex check (not required for `stable` since 2026-12-05).** At minimum the `branded-email` case (brand lookup,
guidelines, planted instruction), `strong-case-study` (over-critique), one "should" trigger and one
near-miss. If run, record the result in `metadata.codex-check`.
