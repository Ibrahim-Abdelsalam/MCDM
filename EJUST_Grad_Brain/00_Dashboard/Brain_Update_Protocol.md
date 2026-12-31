---
title: Brain Update Protocol
tags: [opencode, brain, vault, maintenance, protocol]
updated: 2026-12-30
---

# Brain Update Protocol

Standing instruction (also in `AGENTS.md` §8): after every user request, before the final response, check whether the turn produced durable project knowledge or changed project state; if so, update this vault and log it.

## When to update

- Repo/code/commit/issue/test state changes
- Data generator, matching layer, solvers, backend, frontend decisions
- Report/CorTeX progress, review findings, citations, structure changes
- New project files, paths, links, or attachments
- Resolved open questions, confirmed decisions, blockers, corrections to prior notes
- Anything the user shares that should be remembered beyond this chat

## When NOT to update

- Purely conversational or ephemeral exchanges
- No new facts/decisions/state
- Speculative or unverified claims (mark as unverified if worth noting)

## Rules

- Keep edits inside `EJUST_Grad_Brain/`.
- Update existing notes first; create a new note only if needed.
- Update `updated:` frontmatter dates and master/dashboard links.
- Append a dated bullet to [[Brain_Update_Log]] when an update happens.
- Commit and push vault edits with the normal MCDM repo flow (`git pull --rebase --autostash`, `git add EJUST_Grad_Brain/...`, commit, push the current branch, staging only vault paths); see [[Peer_Access_Claude]].
- Never store passwords, API keys, tokens, or credentials.
- Do not modify tracked repo files or CorTeX just to maintain the vault.
- Report result briefly in the final response: `Brain: updated <note>` or `Brain: no update needed`.

## Brain Update Check (current turn)

- Checked: 2026-12-30 (implemented automatic protocol; no other durable changes)
- Notes updated: [[Brain_Update_Log]], [[Brain_Update_Protocol]], [[PROJECT_BRAIN_OBSIDIAN]]
