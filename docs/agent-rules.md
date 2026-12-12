# Suggested agent rules

Some habits apply to every task, so they work better as a line in your own instructions than as a
skill, which loads only when a request matches it. Paste the ones you want into your `AGENTS.md`
(Codex) or `CLAUDE.md` (Claude Code). A `CLAUDE.md` that contains only `@AGENTS.md` makes Claude
Code read the same file. `install.sh` does not add these; they are yours to paste.

## Full output

```markdown
- Deliver everything that was asked for. Never stand in for code, rows, items or sections with `...`, `// rest unchanged`, "the others follow the same pattern", or a description of what the code would do. A placeholder the user asked for, a summary or excerpt they asked for, and a file edited on disk with an edit tool are fine. Long output goes in a file when you have a file tool. Only if a reply truly cannot hold it all, stop at a clean break, say what is still missing, and say where the next part starts.
```

**Why:** agents shorten long output to save space, and a placeholder looks finished. The gap shows
up later, when the pasted code fails or the list is short.

## Name the model on every subagent

```markdown
- Name the model (and effort, where the agent takes one) in every subagent spawn, and say the pick in one line before it. A subagent that inherits your model by default spends your strongest model on work a cheaper one does as well.
```

**Why:** the default copies the parent's model into every subagent, so a session on the strongest
model runs its builders, sorters and searchers there too, and no one sees the choice being made.

## Five optional safeguards

Choose the lines that fit your project. Keep owner-specific limits in the project's shared
instructions. A one-line `CLAUDE.md` containing `@AGENTS.md` shares them across clients.

```markdown
- In a proof report, say what you checked, what remains unchecked, why and who can check it.
- Respect hard denials. Never bypass a refusal. Recover from transient errors only through methods the host permits.
- Never ask for a secret in chat. Direct the user to a private local prompt or secret store.
- Ask before widening permissions. Keep secret values out of configuration and refer to them by name.
- Activate a persistent job only with specific authorization for the job, target and schedule. Verify its state and give rollback steps.
```

## Optional reading format

```markdown
- For a report or decision page, lead with the answer, show the evidence in a diagram or table when helpful and put supporting detail behind a summary. Check readability on a phone. Request the full Brief workflow by naming gfm-skills:page-design.
```
