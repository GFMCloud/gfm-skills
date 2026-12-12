# Rulesets A and B

Two rulesets to import on this public repo (Settings, Rules, Rulesets, New ruleset, Import a
ruleset). They add to `agent-permissions-main`, which stays as it is: every merge to `main` still
goes through a pull request with the `check` and `guard` jobs passing.

| File | Applies to | Blocks | Who can still do it |
| :--- | :--- | :--- | :--- |
| `a-main-merges.json` | the default branch | merges without the owner's code-owner Approve on the last push, deletions, force pushes | the repository admin role (Graham) and the `gfmcloud-agents` App, both `exempt` |
| `b-branches.json` | every branch except `factory/*` and `main` | creating, updating and deleting branches | the same two, plus Dependabot |

So the knowledge factory's own App can push only `factory/*` branches and can merge a `factory/*`
PR only at a commit the owner approved (`.github/CODEOWNERS` names `@GFMCloud` for every file, a
new push dismisses the Approve, and merges are squash only). Graham and `app/gfmcloud-agents` merge
as before, and Dependabot keeps opening its update branches.

`exempt` means the rules don't run for that actor and no bypass entry is logged. It is the first
fallback for the iPhone app hiding the bypass merge. If a merge from the iPhone app still fails, the
next fallbacks are mobile Safari, then a one-approval gate.

**Check after import:** the bypass list should read "Repository admin", "gfmcloud-agents" and
"Dependabot". The admin role's ID (5) comes from GitHub's own ruleset export format and has not been
checked on this account; if the list shows another role, pick Repository admin there.
