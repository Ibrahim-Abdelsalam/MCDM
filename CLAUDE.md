# CLAUDE.md — Epsilon (ε) project instructions for Claude

The authoritative project instructions live in `AGENTS.md` in this repo (read it first).
@AGENTS.md

Additional Claude-specific pointers:

- **Shared brain vault:** `EJUST_Grad_Brain/` is tracked inside this single private repo (no separate repo or sync script; sync with normal `git pull`/`commit`/`push`). Read `EJUST_Grad_Brain/CLAUDE.md` and
  `EJUST_Grad_Brain/00_Dashboard/PROJECT_BRAIN_OBSIDIAN.md` before starting work, and follow the
  Brain Update Protocol (append to `00_Dashboard/Brain_Update_Log.md`) after durable changes.
- **Assistant name:** Epsilon (ε).
- **Guardrails:** never modify the frozen Excel fixtures in `tests/`, never alter existing RNG stream IDs,
  never break `Config!$B$2` / the seed-42 Consumer Goods 2023 test without approval, always use
  `app/core/gurobi_runtime.py` for Gurobi models, and run targeted `pytest` tests after edits.
