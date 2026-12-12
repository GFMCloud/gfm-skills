---
name: second-opinion
description: Gets independent reviews of a decision, draft or finished work and shows where reviewers disagree. Use when explicitly named for a tradeoff or review panel. Not for code review or fact checks.
metadata:
  status: draft
---

# Second opinion

A long conversation anchors everyone in it, including you. A second opinion is only worth having if
it comes from a context that did not see the first one. Independence comes from **what the reviewer
is given**, not from telling it to be neutral.

Keep required reviews even when routine second opinions are opt-in. A project's stricter
review limit takes precedence over the portable loop below. For a three-blocking-round
reset, stop after the third blocking round, record unresolved findings and evidence, and
reassess the approach before starting fresh. A reset never counts as approval.

**First, pick the mode:**

| The user wants | Mode |
| :--- | :--- |
| A choice between credible options (ship or hold, A or B, "am I wrong?") | **Decide**: three voices |
| A finished draft checked before it goes out (copy, a document, a plan, a batch) | **Check**: two reviewers |
| A fact that can be looked up or computed | Neither. Answer it and say no panel was needed |

A draft that only needs checking against one source document is a plain fact check, not this skill
(`gfm-skills:doc-vs-reality` in this library). Use **Check** when the user asks for independent reviewers, or
when the work must meet a rubric rather than match one source. Questioning the user themselves
until their decisions are settled belongs to `gfm-skills:grill` on explicit request. This skill asks reviewers who never saw the
conversation.

## How to get an independent reviewer

Use the first of these your agent offers, and say which you used:

1. **A fresh subagent** that gets only the brief, not the conversation (not a fork of this session).
2. **A fresh non-interactive run** of the agent's command-line tool, given only the brief file. This
   spends the user's usage; say how many runs before starting.
3. **Neither available:** say so plainly. Offer the brief as text the user can paste into a new
   session. If they want an answer now, do the review yourself, but label every part of it
   "not independent: same session".

Never fill in a missing reviewer yourself without that label. Each reviewer is a separate context;
reviewers never see each other's answers. Where you can choose the model, use one that differs from
the model that did the work (in Check, step 5 sets the model instead); say which you
used.

**The brief** holds the question or the draft, only the facts it needs (files, numbers, the spec),
and the reviewer's role. Leave out your reasoning, your preference and how the work was produced.

## Decide: three voices

1. **Write your own position first**, before any voice runs: the position, its three strongest
   reasons and its main risk. This stops the summary quietly becoming an echo of the voices.
2. **Run three voices**, each with the brief and one role:
   - **Skeptic:** questions the framing and the assumptions; proposes the simplest credible
     alternative, including "don't decide this now".
   - **Pragmatist:** cost, speed, who is affected and what actually happens on the day.
   - **Critic:** edge cases, downside, how the plan fails.

   Ask each to start with its role, then give: a position in one or two sentences, three short
   reasons, the biggest risk in its own recommendation, and one thing the others may miss. Under 300
   words.
3. **Combine under these rules.** Never dismiss a voice without a stated reason. Two voices against
   your position is a signal, not noise. Print the strongest dissent even when you reject it. Say
   whether your recommendation moved, and why.

```
## Second opinion: <short title>   (reviewers: <subagents | CLI runs | not independent>)
**You (written first):** <position>. <one line why>
**Skeptic:** <position>. <one line why>
**Pragmatist:** <position>. <one line why>
**Critic:** <position>. <one line why>
- Agree on: <where they align>
- Strongest dissent: <the disagreement that matters most>
- Recommendation: <the path, and whether it moved from your first position>
```

The decision stays with the user. One round is the default; for another, ask a narrower question.

## Check: two reviewers

1. **Write a rubric** from the spec: each line a criterion with an objective pass condition (every
   claim traces to the source, every requirement covered, names and numbers right, no rule broken).
   Drop or rewrite anything only taste can judge. Show it to the user if they did not give one.
2. **Run two reviewers in parallel**, each with the spec, the draft and the rubric. Tell them their job
   is to find problems, that they must judge every criterion, and to quote the exact text at fault.
   Each returns PASS or FAIL per criterion, with the quote.
3. **Gate:** it passes only when both reviewers pass every criterion. A problem only one reviewer
   found is still real; that miss is what the second reviewer is for.
4. **Fix only what was flagged.** No rewrites, no improvements nobody asked for.
5. **Review the fix within the project limit.** The following defaults apply only when no stricter limit exists. Rounds 1 and 2 use two new reviewers on
   the strongest model you can reach, each given the whole draft. If round 1 or 2 passes, stop:
   PASS. Each later round is one re-check on a cheaper everyday model, given only the previous
   round's diff and the rubric lines it touched. The **final round** comes when a re-check passes
   or finds nothing you can fix, or at round 8, whichever is first: two new reviewers on the
   strongest model with the whole draft. If it passes: PASS. If it finds anything, fix what you
   can verify, run those checks, and end as OPEN ITEMS, listing those fixes as not re-reviewed
   and the rest as open: no further round.
6. **From round 4, keep going only where you can verify.** At round 4, put what is still open in
   the reply (each issue, its rubric line, the rounds it survived). Then keep fixing, without
   waiting for the user, only issues you can verify yourself by running a test or a command. Every
   other issue, and any issue that fails again after two fixes, stays on that list. With CLI-run
   reviewers, say before starting that the loop runs at most 8 rounds (up to 11 runs).

```
Check: <title>   rounds: <n>   result: PASS | OPEN ITEMS
Round <n> (<model>): reviewer A <PASS|FAIL>, reviewer B <PASS|FAIL> or re-check <PASS|FAIL>; issues <n> (both found <n>, one found <n>)
Fixed: <list>     Open (no runnable check, failed twice, or past round 8): <list or none>     Not covered by the rubric: <list>
```

This skill sends, publishes and merges nothing. If both reviewers pass everything on the first round,
say so and name what the rubric could not see.
