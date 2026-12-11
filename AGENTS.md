# gfm-skills: rules for agents working in this repo

This is a **private** skill library for Claude (chat, Cowork and Claude Code) and Codex. Keep it as
clean as a public repo anyway: every branch, pull request and installed copy carries its text, and
the house rules below still apply in full.

## Before every commit

0. Once per clone: `sh tools/install-hooks.sh`. The hooks run the checks on every commit and push;
   the pre-push hook needs `~/.config/gfm-skills/deny.txt` (see `docs/house-rules.md`). Pull
   requests from forks never see the CI secret, so these hooks matter.
1. Run the checks: `uv run tools/check_skills.py` and `uv run tests/run_fixtures.py`. Both must pass.
2. Never commit anything under `skills/*/local/`. That folder holds a user's own brand material.
3. Never write employer names, work repo names, work tool names, home-folder paths or personal
   details into this repo. Describe them by type.
4. Text borrowed from another project keeps its licence file in the skill's folder and gets a row in
   `THIRD_PARTY_NOTICES.md`.

## Writing a skill

Follow `docs/house-rules.md`. In short: one folder per skill under `skills/`, a `SKILL.md` with
`name` and `description` frontmatter only (plus `license`, `compatibility`, `metadata` when needed),
a description of at most about 250 characters in the third person that says what the skill does,
when to use it and what it is not for, and a body under 500 lines. A skill is `draft` until it has
evals in `evals/<name>/` and has passed its Claude Code trials; a Codex try is optional (house rule 8).

Before adding a new skill, decide whether it belongs in one that exists. For a skill from another
pack, run `intake`; for an idea, follow agent-setup's "Before writing" check. If an existing skill
produces the same kind of output, fold the new job into it or improve its description instead of
adding a competitor. A new skill merges as `draft`; house rule 8 decides when it is `stable`.

Refer to another library skill by its plugin name, `gfm-skills:<name>` (house rule 13): a bare
`/<name>` stops working once skills load through the plugin.

## How skills load

- **Claude:** this repo is a plugin marketplace (`.claude-plugin/marketplace.json`) with one plugin,
  `gfm-skills`, whose `source` is the repo root. claude.ai syncs it to chat, Cowork and Claude Code,
  where each skill is `/gfm-skills:<name>`. The plugin has no `version`, so every commit on `main`
  is a new version.
- **Never add a root `commands/`, `agents/`, `hooks/`, `bin/`, `monitors/`, `output-styles/`,
  `themes/`, `workflows/`, `.mcp.json` or `.lsp.json`.** With the plugin at the repo root, any of
  them would load or run in every Claude Code session.
- **Codex:** `sh install.sh --codex` links the skills into `~/.agents/skills`.
- **`factory/*` branches** come from the knowledge factory's GitHub App, which can push only those
  and can't merge (rulesets A and B in `docs/rulesets/`). Review their PRs like any other; the
  "what changes" section is written by a script from the diff, and model text is in code spans.

## After merging to main

Claude picks up a merge through the marketplace sync; there is no step for it. For Codex, run
`sh install.sh --codex` and then `sh install.sh --check --codex` from the main checkout.

Until Graham confirms the marketplace sync test, the old Claude route also stays: run `sh install.sh`
and `sh install.sh --check`, and if the skills are also uploaded to claude.ai, run
`python3 tools/check_uploads.py <synced plugins folder>` (usually
`~/.claude/plugins/synced/<account id>/`) and re-upload any skill it lists as DRIFT. Once the sync
test passes, the uploaded copies and the Claude links from `install.sh` go, so each skill is listed
once, and this paragraph goes with them.
