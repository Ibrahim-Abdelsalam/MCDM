# CLAUDE.md — Project Brain Vault (shared with peers)

This folder (`EJUST_Grad_Brain/`) is the shared Obsidian vault / "brain" of the E-JUST graduation project
(Two-Sided Supplier–Buyer Decision Support System, MCDM + Many-to-Many Stable Matching).

It lives **inside the main private Git repo** (`Ibrahim-Abdelsalam/MCDM`), tracked like the rest of the
project — one repo for code, report, and brain. Every collaborator clones the MCDM repo and gets the brain
with it (same path: `<MCDM>/EJUST_Grad_Brain/`).

## Start of every Claude session

1. Run `git pull --rebase` in the MCDM repo root before reading or editing anything, so you have the latest
   edits from the other machine.
2. Read `00_Dashboard/PROJECT_BRAIN_OBSIDIAN.md` first (master index, repo routing table, open decisions).
3. Read `AGENTS.md` in the MCDM repo root (or `CLAUDE.md` there) for project guardrails and the current agenda.

## Brain Update Protocol (standing instruction)

After every user request, before the final answer, check whether the turn produced durable project knowledge
or changed project state (repo/code/commits/tests, data/matching decisions, report progress, new files, resolved
questions). If yes:

- Update the relevant note(s) in this vault (edit existing notes first; create one only when needed).
- Update `updated:` frontmatter dates and any dashboard/index wikilinks.
- Append one dated bullet to `00_Dashboard/Brain_Update_Log.md`.
- Full rules: `00_Dashboard/Brain_Update_Protocol.md`.

If nothing durable changed, do not edit the vault.

## Communication rule for code questions

Whenever the user asks where a specific parameter, variable, score, or term comes from in the code, always answer with:

1. the exact file path and line number from the current working tree,
2. the mathematical equation or definition used at that line, and
3. a concrete worked example using actual numbers, including where each input value comes from.

Never answer with prose or an equation alone. If the code state changed after cleanup/replan, say which branch or working-tree state the line numbers refer to.

## Branch rule (standing instruction, 2027-01-02)

Make every edit directly on the branch the user chose (currently `MCDM-MATCH`), then commit and push there. Do not
create a new branch for the work. If a session cannot push to the chosen branch, stop and tell the user.

## Syncing changes back

After editing notes, commit **only** the paths you touched in the MCDM repo and push the current branch:

```bash
cd <MCDM>
git pull --rebase --autostash
git add EJUST_Grad_Brain/<changed-notes...>
git commit -m "Update brain: <short summary>"
git push
```

Do not stage unrelated code working-tree changes. If a pull reports a conflict, resolve the conflicted note
manually and re-run. There is no separate brain repo or sync script anymore — one `git pull` in the MCDM repo
syncs code and brain together.

## Guardrails

- Never store passwords, API keys, tokens, or credentials in this vault.
- Never modify frozen Excel fixtures in the code repo (`tests/*_validation_*.xlsx`, `tests/syn data corrected 1.xlsx`).
- The Google Drive `Graduation Papers/MCDM/` snapshot is an old pre-cleanup copy; the local MCDM repo is truth.
- Vault edits stay inside `EJUST_Grad_Brain/`; do not edit tracked code/report files only to update the brain.
