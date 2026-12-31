---
title: Peer Access & Claude Desktop Sync
tags: [opencode, brain, sync, github, claude, collaboration]
updated: 2026-12-31
---

# Peer Access & Claude Desktop Sync

How a peer connects to this brain from their own machine on Claude (Desktop), with two-way sync.

## Architecture (single repo — since 2026-12-31)

- **One private repo:** `https://github.com/Ibrahim-Abdelsalam/MCDM` — code, tests, report, **and this brain** (`EJUST_Grad_Brain/`).
- The vault is tracked directly by the MCDM repo; there is no nested repo, no separate `MCDM-Brain` repo, and no sync script.
- **Sync:** normal `git pull --rebase` / `commit` / `push` in the MCDM repo root on the shared branch (`MCDM-MATCH`). Pull before editing; commit only the files you changed (`EJUST_Grad_Brain/...`) and push.
- **Claude instructions:** `EJUST_Grad_Brain/CLAUDE.md` (and MCDM-root `CLAUDE.md`) tell Claude Desktop (and Claude Code) to pull first, follow [[Brain_Update_Protocol]], and commit/push only vault paths after edits.
- **Not tracked:** `.obsidian/workspace*.json`, `.DS_Store`, `*.sync-conflict*` (see `EJUST_Grad_Brain/.gitignore`).

## Access status

- `MennaElsobky` — collaborator with push access on **MCDM** (username `MennaElsobky`).
- `mohamdshamlyy` — collaborator with push access on **MCDM**.
- Both get the brain automatically through the MCDM repo.

## FAQ: Claude account is different from the GitHub account

That is fine — **the Claude/Anthropic account and the GitHub account never need to match**.
Only GitHub is used to clone/sync the folder; Claude Desktop only reads local files on the machine.

- Do **not** use Claude's built-in GitHub connector/app for this private repo. Disconnect or ignore it.
- Accept the GitHub invite in a browser logged in as the GitHub user, then clone in a terminal
  (Git asks for that GitHub login or a token in the credential helper).
- In Claude Desktop, open the local `MCDM` folder as a project / Filesystem connector — any Claude account works.
- Alternative access without changing accounts: a repo **deploy key** (Settings → Deploy keys, write access)
  generated on the Mac (`ssh-keygen`), or a fine-grained PAT stored locally.

## Peer setup (Claude Desktop)

1. Clone the MCDM repo (brain is inside it):
   ```bash
   mkdir -p ~/Documents/GitHub && cd ~/Documents/GitHub
   git clone https://github.com/Ibrahim-Abdelsalam/MCDM.git
   ```
2. In Claude Desktop, add the folder `~/Documents/GitHub/MCDM` as a project / Filesystem connector.
   Claude reads `CLAUDE.md` (repo root) and `EJUST_Grad_Brain/CLAUDE.md` automatically.
3. Before work: `cd ~/Documents/GitHub/MCDM && git pull --rebase --autostash`.
4. After editing notes:
   ```bash
   git add EJUST_Grad_Brain/<changed-notes>
   git commit -m "Update brain: <summary>"
   git push
   ```
   Do not stage unrelated code working-tree changes.
5. If Claude Desktop has no terminal access, ask it to read `CLAUDE.md` and remind you to run the pull/commit/push commands.

## Notes

- If you previously had a separate `MCDM-Brain` clone, it is retired/removed; delete your old clone and use the MCDM repo's `EJUST_Grad_Brain/`.
- Conflicts are rare if you pull before editing; resolve conflicted notes manually if one occurs.
- GitHub credentials live in each machine's credential store / Keychain (never in the vault).
