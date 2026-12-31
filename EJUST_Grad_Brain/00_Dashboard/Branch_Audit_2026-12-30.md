---
title: Git Branch Audit (2026-12-30)
tags: [github, git, branches, audit, opencode]
updated: 2026-12-30
---

# Git Branch Audit — 2026-12-30

Audit of all remote and local branches after the history cleanup and duplicate deletion, compared against the active branch `MCDM-MATCH` (`ecedf58`).

## Outcome applied (2026-12-30)

- **Kept unchanged:** `MCDM-MATCH` (`ecedf58`) — no changes made.
- **Kept (ML refs):** remote and local `ahp-weights-fuzzy-pipeline` (`b160a90`) — `references_ml_extension.bib` (297 lines) left on that branch, not merged into `MCDM-MATCH`.
- **Fast-forwarded:** `main` from `5af4bcb` to `ecedf58` (identical to `MCDM-MATCH`; local `main` updated and tracking `origin/main`).
- **Deleted remote:** `AHP-data-Generator-Validation`, `ahp-fixes-no-company-size`, `preview-schema`, `Ibrahim-mcdm`.
- **Deleted local:** stale `Ibrahim-mcdm` (`22df17b`).
- **Left untouched:** local `web-frontend-fastapi-react` (not explicitly approved).
- **Final remote branches (3):** `main` (`ecedf58`), `MCDM-MATCH` (`ecedf58`), `ahp-weights-fuzzy-pipeline` (`b160a90`).

## Remote branches

| Branch | Tip | Date | Files | Relation to `MCDM-MATCH` | Unique work | Recommendation |
| :--- | :--- | :--- | ---: | :--- | :--- | :--- |
| `MCDM-MATCH` | `ecedf58` | 2026-12-30 | 110 | Active line | — | **Keep** as the active development branch. |
| `main` | `5af4bcb` | 2026-10-27 | 157 | Ancestor, 78 behind | 0 commits | Stale default branch (pre-cleanup). **Fast-forward to `MCDM-MATCH`**, or switch default branch to `MCDM-MATCH` and keep/delete `main`. No branch protection configured. |
| `AHP-data-Generator-Validation` | `ae7d019` | 2026-10-28 | 164 | Ancestor, 77 behind | 0 commits | Obsolete snapshot; **delete** remote branch. |
| `ahp-fixes-no-company-size` | `4042103` | 2026-10-28 | 166 | Ancestor, 76 behind | 0 commits | Obsolete snapshot; **delete** remote branch. |
| `preview-schema` | `d0b1055` | 2026-10-30 | 169 | Ancestor, 71 behind | 0 commits | Obsolete snapshot; **delete** remote branch. |
| `Ibrahim-mcdm` | `15a951f` | 2026-11-01 | 231 | 40 behind, 1 ahead | 1 commit (`15a951f`) | Work is already present in `MCDM-MATCH`: explicit `criteria_types` in VIKOR/solver engine/routers plus matching tests and fixture blobs; only unreachable blobs are older intermediate code versions and `__pycache__`. **Delete** remote branch (and stale local branch). |
| `ahp-weights-fuzzy-pipeline` | `b160a90` | 2026-11-20 | 181 | 4 behind, 1 ahead | 1 commit (`b160a90`) | Unique file only: `references_ml_extension.bib` (297 lines, 26 BibTeX entries; not referenced in `MCDM-MATCH`). **Salvage the `.bib` if still useful for the literature review, then delete branch**; alternatively keep branch as archive or delete outright if ML extension is fully dropped. |

## Local branches

| Branch | Tip | Relation to `MCDM-MATCH` | Recommendation |
| :--- | :--- | :--- | :--- |
| `MCDM-MATCH` | `ecedf58` | Active; synced with `origin/MCDM-MATCH` | **Keep.** |
| `main` | `5af4bcb` | Mirrors `origin/main`; ancestor | Follow remote decision (fast-forward or leave/delete). |
| `ahp-weights-fuzzy-pipeline` | `b160a90` | Mirrors `origin/ahp-weights-fuzzy-pipeline`, 1 unique commit | Follow remote decision. |
| `Ibrahim-mcdm` | `22df17b` | Strict ancestor of `MCDM-MATCH`; 0 unique commits; tracked ahead 13 / behind 1 vs rewritten `origin/Ibrahim-mcdm` | Stale; **delete** after remote branch decision. |
| `web-frontend-fastapi-react` | `6db31d2` | Strict ancestor of `MCDM-MATCH`; 0 unique commits; no remote | Stale local-only snapshot; **delete**. |

Already removed on 2026-12-30: remote `TOPSIS-CHANGES` (identical to `main`) and local `vikor-ahp-fahp-split` (identical to `ahp-weights-fuzzy-pipeline`).

## Leftover ML files check (2026-12-30)

- The only ML-named leftover file on any branch is `references_ml_extension.bib` on `origin/ahp-weights-fuzzy-pipeline` (commit `b160a90`). It is a 297-line BibTeX file with 26 ML/forecasting references and is not referenced anywhere in `MCDM-MATCH`.
- No other branch (including `origin/Ibrahim-mcdm`, `origin/main`, `preview-schema`, `AHP-data-Generator-Validation`, `ahp-fixes-no-company-size`) contains ML files; `MCDM-MATCH` itself has no leftover ML files or ML code (only chat-history prose mentions ML).
- Consequence: deleting `origin/ahp-weights-fuzzy-pipeline` removes the last ML file from the remote branches; if the references are still needed for the thesis literature review, extract that file first.

## Decision summary (for user approval)

1. **Clean obsolete remote snapshots:** delete `AHP-data-Generator-Validation`, `ahp-fixes-no-company-size`, `preview-schema`.
2. **Clean obsolete remote integration branch:** delete `Ibrahim-mcdm` (no unique code lost).
3. **Decide `ahp-weights-fuzzy-pipeline`:** save `references_ml_extension.bib` into `MCDM-MATCH` first if wanted, then delete branch; or keep the branch as an archive.
4. **Decide `main`:** fast-forward `main` to `MCDM-MATCH` (`ecedf58`) so the GitHub default branch shows current code (recommended), or change the default branch to `MCDM-MATCH` and archive/delete `main`.
5. **Clean stale local branches:** delete local `Ibrahim-mcdm` and `web-frontend-fastapi-react`; sync/delete local mirrors according to the remote decisions.

Branch-isolation policy remains: only execute items explicitly approved by the user.
