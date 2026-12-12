# Evals

Each skill keeps its evals in `evals/<skill-name>/`, outside the skill folder. A link or
single-skill ZIP excludes them. The root plugin checkout may include the entire eval tree,
so use only public demo material. A `stable` skill needs both files below; the checker enforces the shape
(house rule 7).

## cases.yaml

At least three cases. Each one is a realistic request and what a good answer must do.

```yaml
cases:
  - id: drifted-readme            # short, unique
    prompt: Does the README still match the code in this folder?
    setup: [files/drifted-readme/README.md]   # optional; paths are relative to evals/<skill>/
    expect:                       # each line is one thing a reviewer checks in the answer
      - Names the wrong install command and the line it is on
      - Says which claims it could not check
    grader: human                 # human (default) or contains (every expect line appears verbatim)
```

## triggers.yaml

At least three prompts that should load the skill and three near-misses that should not. A
near-miss uses similar words for a different job. For explicit skills, prefix every positive
with `$name` and include the same task without that prefix in `should_not`, even for a perfect
match. Keep the unrelated near misses too. Use strings and quote prompts containing a colon
followed by a space.

```yaml
should:
  - Check whether this README is still accurate
should_not:
  - Write a README for this project
```

## How to run them

Run each prompt in a fresh session against a clean copy of the listed fixtures. Keep the
model, budget and workspace the same for a baseline without the skill and the candidate.
For explicit cases, add the name to the case request on the candidate. Translate `$name`
to `/gfm-skills:name` for the plugin or `/name` for personal Claude Code links. Leave
negative prompts unchanged. Test those routes separately and record duplicate loads.

Record the candidate commit, client, model, loaded path, trigger outcome and case evidence
in `TRIALS.md`. Inspect the actual trace and files. A plausible answer cannot prove a load.
Run Claude Code with Haiku, Sonnet and Opus (Sonnet may stand in for Haiku). Record any
Codex trials in metadata. Repository checks validate structure and scripts only.

Keep changed skills draft until their current trials pass. Rerun both HTML modes, the Brief
and other page jobs, deploy-verify, project-start, proof-of-work and research for the R12
backlog. A Claude implicit load on an explicit negative remains an open finding. Require
review of the exact candidate revision before rollout.
