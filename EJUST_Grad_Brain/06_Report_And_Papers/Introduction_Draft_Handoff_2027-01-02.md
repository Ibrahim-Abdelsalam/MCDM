---
title: Introduction Draft Handoff (2027-01-02)
tags: [handoff, report, introduction, cortex, draft]
updated: 2027-01-02
---

# Introduction Draft Handoff — New Chat Prompt (2027-01-02)

Purpose: hand off everything a new OpenCode chat needs to help Ibrahim draft **Chapter 1 — Introduction** of the graduation report while the matching-layer rebuild is paused and the team works on `MCDM-MATCH`.

> **Status update (2027-01-02):** Chapter 1 and its 19-entry bibliography have been written into CorTeX `Final_Draft.tex` (contentRevision 32). See [[CorTeX_Project_Status]] for the applied draft and current next task (Chapter 2 Literature Review).

Companion notes: [[CorTeX_Project_Status]], [[Report_Outline]], [[Duplicates_And_Versions]], [[Matching_Replan_Open_Decisions]], [[PROJECT_BRAIN_OBSIDIAN]].

## Copy-paste prompt for the new chat

> You are **Epsilon (ε)**, my coding and writing assistant for the E-JUST graduation project in `/Users/ibrahim/Documents/GitHub/MCDM`. Read `AGENTS.md` first, then this handoff note (`EJUST_Grad_Brain/06_Report_And_Papers/Introduction_Draft_Handoff_2027-01-02.md`), `EJUST_Grad_Brain/06_Report_And_Papers/CorTeX_Project_Status.md`, `EJUST_Grad_Brain/06_Report_And_Papers/Report_Outline.md`, and `EJUST_Grad_Brain/06_Report_And_Papers/Duplicates_And_Versions.md`.
>
> Task: help me draft **Chapter 1 — Introduction** for the graduation report. Work in the structure of CorTeX `Final_Draft.tex` (Background and Motivation; Problem Context; Problem Statement; Research Objectives; Scope and Main Contributions; Report Outline). Use `Draft_Grad1.tex` only as source/reference and strip its stale ML/RL/blockchain framing and any 20-sheet/Drive claims.
>
> Important constraints:
> - Repo is on branch **`MCDM-MATCH`** (code baseline `9b17680`; local commits `5048bc2`+ are brain-only). The `matching-rebuild` branch has Steps 1–2 matching-input work but is **on hold**; do not switch branches or edit code unless I explicitly ask.
> - Do **not** edit CorTeX, repo files, or vault notes unless I explicitly ask. Help me draft text/paste-ready LaTeX and ask before writing.
> - Do not invent citations, results, or implementation claims. The report currently has 20 undefined citation items from old `Draft_Grad1.tex`; bibliography in `Final_Draft.tex` is still placeholder-only.
> - Distinguish clearly between **Phase 1 (implemented)** and **Phase 2 matching (planned/team-owned/not yet merged on this branch)**. Do not claim solvers exist on `MCDM-MATCH`.
> - Keep the introduction clear and defensible, not padded with technical edge cases. The team asked for "simple", and our position is **simple ≠ shallow**: explain the problem and contribution cleanly without arbitrary/undefensible claims.
> - Ask me to confirm the title-page **academic year** (`2026–2027` currently in `Final_Draft.tex` skeleton vs `2025–2026` in old draft), and any author/supervisor details before final insertion.
> - After any durable change or writing progress, follow `AGENTS.md` §8 (Brain Update Check) and finish with a `Brain: ...` line.

## 1. Project identity and scope

- **Institution:** Egypt-Japan University of Science and Technology (E-JUST), Faculty of Engineering, Department of Industrial Engineering and Systems Management.
- **Supervisor:** Prof. Zakaria Yahia.
- **Authors:** Mohamed Abdelhamid Shamly (`120220056`), Ibrahim Magdy Ibrahim Taha Abdelsalam (`120220077`), Mennatollah Safwat Ibraheem Abdelmonaem (`120220357`).
- **Report title in `Final_Draft.tex`:**
  *“A Two-Sided Supplier–Buyer Decision Support System Integrating Fuzzy MCDM and Stable Many-to-Many Matching”*.
  Old draft title (stale scope): *“An Integrated Fuzzy Approach for Supplier–Buyer Evaluation, Scoring, and Selection”*.
- **Domain:** supplier–buyer evaluation and matching across **7 industries** — FMCG, Automotive, Industrial Manufacturing, Pharmaceutical, Food & Beverage, Consumer Goods, Packaging — over **2018–2023**.
- **Criteria:** **9 supplier criteria (S1–S9)** and **9 buyer criteria (B1–B9)** evaluated on `1–10`; only supplier `Cost / Price Competitiveness` is a cost criterion (lower raw is better); all other criteria are benefit criteria. **Qualification gates:** supplier `Compliance and Sustainability`, `Flexibility`, `Quality Performance`; buyer `Compliance & Regulatory Standards`, `Financial Stability & Creditworthiness`. A company-year with any gated raw `< 4.0` fails (`is_qualified = False`).
- **Synthetic data:** deterministic seeded generator; default benchmark **seed 42, 15 suppliers, 5 buyers, Automotive**, 17-sheet workbook, 7 RNG streams on `MCDM-MATCH`. Supplier attrition is fixed **3%** (pending literature-backed dynamic range). `Events_Log` overwrites/affects ratings over time; `Country` and `Organization_Type` are present on company sheets.

### Criteria names

Supplier: Quality Performance; Compliance and Sustainability; Cost / Price Competitiveness; Delivery Performance; Experience and Track Record; Financial Stability; Flexibility; Systems Integration; Technical Capability / Process Capability.

Buyer: Compliance & Regulatory Standards; Demand Stability & Predictability; Financial Stability & Creditworthiness; Long-Term Strategic Value; Market Reputation & Brand Impact; Order Volume & Growth Potential; Payment Performance; Responsiveness & Collaboration; Technical Sophistication (Systems).

## 2. What is actually implemented (safe to claim on `MCDM-MATCH`)

- **Phase 1 MCDM:** AHP, Fuzzy AHP, DEMATEL, TOPSIS, Fuzzy TOPSIS, VIKOR (`app/core/ahp.py`, `fuzzy_ahp.py`, `dematel.py`, `topsis.py`, `fuzzy_topsis.py`, `vikor.py`).
- **Company-level expert judgments:** 1 expert per organization; each company has its own AHP/Fuzzy AHP weights and fuzzy ratings; buyer experts judge supplier criteria and supplier experts judge buyer criteria.
- **Partner Rankings:** `app/core/matching/scores.py` computes per-company rankings (buyer→suppliers and supplier→buyers) over 3 years using each company's own weights across TOPSIS, VIKOR, and Fuzzy TOPSIS; exposed by `/api/matching/scores` and `/api/matching/industries` and the **Partner Rankings** page. **No solver layer, no `Matching_Acceptable_Pairs`, no capacities, no `Terminated_Pairs` on `MCDM-MATCH`.**
- **FastAPI backend** (`backend/main.py`, routers: weights, solve, dematel, compare, demo, criteria, companies, generator) and **React/TypeScript frontend** (Data Generation, Criteria Weights, DEMATEL Causal, MCDM Ranking, Method Compare, Partner Rankings). `app/core/gurobi_runtime.py` exists (managed Gurobi context managers + verification tests) but matching does not use it yet.
- **Validation:** `scripts/validate_data.py` independently validates generated workbooks; 5 frozen Excel fixtures in `tests/` (never modify). Full Phase 1 test suite passes on the cleaned baseline (see current test run before citing exact counts).

## 3. Phase 2 matching — confirmed decisions vs current branch status

**Current status:** Phase 2 is **planned / team-owned**. `origin/MCDM-MATCH` last code commit was `9b17680` (2027-01-01 13:31). The team said they will prepare the matching layer for the solver; nothing had been pushed as of 2027-01-02. Separately, branch `matching-rebuild` (paused) contains Step 1 (capacities + 18th consent sheet `Matching_Acceptable_Pairs`, `STREAMS["matching"]=11`) and Step 2 input builder (`app/core/matching/builder.py`: O3a acceptable-set scoring, D1 3-year renormalisation, capacity reading, frozen `MatchingInstance`, R8-1 tie-break, structured L0/L2 low-degree error). **Do not present those as present on `MCDM-MATCH`.**

**Locked design decisions (from `matching-rebuild` brain notes)** — use for scope/future-work wording, not as implemented on current branch:

- **D1:** configurable multi-year satisfaction window, default 3 years `T-2, T-1, T` with weights `[0.2, 0.3, 0.5]`; average only qualified years and renormalise (no zero-fill).
- **D2:** company-registered capacities `q_b` (buyer places) and `q_s` (supplier places); `capacity` column on `Buyers`/`Suppliers`; isolated `STREAMS["matching"] = 11`.
- **D3 = C + O3a:** explicit mutual-consent acceptable pairs; each judge is scored only over its mutually acceptable qualified partners; low-degree case raises a structured L2 error rather than silently repairing.
- **D4:** no `Terminated_Pairs`; consent set defines acceptability.
- **D5:** use existing company-level pair-specific satisfaction (`u`, `v`) as-is.
- **D6:** solve matching separately for TOPSIS, VIKOR, and Fuzzy TOPSIS and compare; `weight_source` selectable default `fuzzy_ahp`; VIKOR `v` default `0.5`; `omega` default `0.5`; `score_floor=1e-4`; same-industry scope fixed; native method inputs primary with P7 caveat (harmonised sensitivity planned).
- **Solver plan:** 0–1 IP via Gurobi (`app/core/gurobi_runtime.py`) with automatic HiGHS fallback and distinct `MODEL_INFEASIBLE` vs `SOLVER_ERROR`; shared `MatchingSolver` interface and stability verifier; Gale–Shapley baseline deferred but planned for comparison. Solver time limit default 300 s; exact MIP gap default 0.
- **Tie handling (R8):** data-driven tie-break for equal primary scores; three-stage `Z → matched pairs → distinct matched companies` for equal optima.
- **Optional/future:** satisfaction-threshold (`min_u`/`min_v`) sensitivity, tie-refinement sensitivity, harmonised-input M2 sensitivity (scope with team; team pushed back on perceived complexity — do not put optional sensitivity in the baseline introduction).

## 4. Writing state and materials

- **CorTeX project:** `Graduation 2`, project ID `prj_8fa28e409c00416aa4b7ff85d2488b6c` (access via Google sign-in in the in-app browser; no credentials in vault). See [[CorTeX_Project_Status]].
- **`Final_Draft.tex`:** new 7-chapter skeleton (Introduction, Literature Review, Methodology, Data Generation and Validation, System Architecture and Implementation, Results and Analysis, Conclusion and Future Work + References + Appendices A–E). **Mostly `[Text Here]` placeholders**; bibliography placeholder only.
- **`Draft_Grad1.tex`:** old full draft. Local reference copy: `/Users/ibrahim/Desktop/My Stuff/Prism/Grad 1/Draft_Grad1.tex` (180.5 KB). It contains old intro content but must be cleaned:
  - Remove/rewrite ML, reinforcement learning, blockchain, unverifiable-data/learning-feedback framing — not part of the cleaned repo.
  - Do not reference removed `Business_Vars` / `Relationships` sheets or 20-sheet Drive snapshot.
  - Avoid stale claims that all methods use industry-level weights; current code is company-level (1 expert per company).
- **Old intro structure** in `Draft_Grad1.tex` lines 133–190: `Background`, `Problem Context`, `Problem Statement` (+ objectives). Its useful motivation core: supply-chain disruption losses (McKinsey figures/diagrams in CorTeX assets), supplier failure evidence, bilateral/stable matching argument (Gale–Shapley), dynamic performance over time, expert judgment and data integrity. Reuse the strong bilateral/dynamic motivation; drop ML/blockchain claims.
- **New intro sections to fill in `Final_Draft.tex`:** Background and Motivation; Problem Context; Problem Statement; Research Objectives; Scope and Main Contributions; Report Outline.
- **Figures available in CorTeX:** `Mckinsey Report Figure 1.jpg`, `Mckinsey Report Figure 2.jpg`, `Arch.png`, `AHP_Figure.png.jpeg`, `Fuzzy_AHP_Figure.png.jpeg`, `TOPSIS.drawio.png`, `VIKOR Diagram.drawio.png`, `logo(2).png`.
- **Bibliography issues:** 20 undefined citation items in old `Draft_Grad1.tex` (19 keys: `jain2018supplier`, `tavana2016hybrid`, `cavalcante2019supervised`, `harris2020array`, `oneill2014pcg`, `ec2003sme`, `kraljic1983purchasing`, `yahia2025framework`, `dickson1966analysis`, `ho2010multi`, `hald2009towards`, `huttinger2012drivers`, `pulles2016impact`, `hwang1981multiple`, `deboer2001review`, `tang2006perspectives`, `jassbi2014dynamic`, `jimenez2017multiperiod`, `mckinsey2020risk`). Do not add a citation unless the reference is real and verified.
- **Local literature for Phase 2 motivation:** `EJUST_Grad_Brain/08_Papers/Paper_Catalog.md` (32 PDFs) and [[Elicit_Paper_Summaries]] (metadata unverified — check before citing). Closest papers: `23.pdf` (Yahia et al. 2025, E-JUST bidirectional supplier-buyer framework — same supervisor, closest overlap), `207.pdf` (bipolar fuzzy MCDM two-sided matching), `122.pdf` (stable matching with contracts), `218.pdf`/`240.pdf` (stable seller-buyer matching), `282.pdf`, `295.pdf`, `137.pdf`, `260.pdf`.
- **Unconfirmed items to ask user:** academic year (`2026–2027` in skeleton vs `2025–2026` in old draft); whether to mention matching-rebuild Steps 1–2 as team work-in-progress or keep Phase 2 purely as planned methodology; target length/level of detail for Chapter 1.

## 5. Suggested opening direction (for drafting, not final text)

1. **Background & Motivation:** supply-chain disruptions and dependence on partner performance; procurement choices are bilateral, dynamic, and multi-criteria; one-sided supplier evaluation misses supplier selectivity and mutual compatibility; MCDM helps evaluate but does not produce a mutually stable assignment → motivates an integrated two-sided DSS.
2. **Problem Context:** current practice/tools are fragmented (scoring separate from partner assignment; static/single-sided views; synthetic validation needed due to data constraints); E-JUST project context; seven industries / 2018–2023 / 9+9 criteria.
3. **Problem Statement:** given qualified buyers and suppliers, each with company-owned weights/ratings over multiple years, determine mutually acceptable pairs and a many-to-many stable matching respecting capacities and satisfaction, with reproducible comparison across MCDM methods; secondary issues: data quality/qualification gates, transparency, decision support interface.
4. **Research Objectives:** build a reproducible synthetic data platform; implement and compare fuzzy MCDM evaluation methods; construct pair-specific satisfaction/preferences over multi-year data; formulate and solve a many-to-many stable matching model (0–1 IP) and compare with a Gale–Shapley baseline; integrate everything in an explainable DSS.
5. **Scope & Main Contributions:** Phase 1 implemented MCDM + qualification gates + data generator + web DSS; Phase 2 contribution is the matching formulation, shared `MatchingInstance`/stability verification, solver comparison, and decision-support workflow (with current implementation status stated honestly; team-owned matching work noted).
6. **Report Outline:** one concise paragraph per chapter (7 chapters + appendices).

## 5b. Direction update (2027-01-02, later)

- **Draft rejected:** the first generic Chapter 1 draft (reusing the old `Draft_Grad1.tex` "disruption → bilateral selection → MCDM gap" wording) was rejected.
- **Confirmed direction:** keep the six `Final_Draft.tex` subsections; use a **more concrete relevant real-world story** for the *disruption → bilateral buyer–supplier selection → MCDM and matching gap* narrative; write in detailed technical/research style.
- **New clean source index:** `/Users/ibrahim/Downloads/Graduation Papers` is cataloged in [[Graduation_Papers_Index]] (`08_Papers/Graduation_Papers_Index.md`). Key copied docs live in `EJUST_Grad_Brain/08_Papers/Graduation_Papers_Reference/`: `Thesis (2025 Graduation).pdf` (prior E-JUST thesis, practitioner context: Nissan Auto Egypt, Nestlé, El-Ahram, Natpack), `Search.pdf`, and `supply_chain_matching_final_v2.xlsx` (screening audit workbook v7; use "structured literature search and screening" wording in report — avoid the PRISMA label per team preference).
- **Still open:** choose the concrete real disruption episode/case; confirm academic year (`2026–2027` vs `2025–2026`), citation handling, target length, and author/supervisor details.

## 6. Guardrails / brain maintenance

- Never modify the 5 frozen `.xlsx` fixtures in `tests/`.
- Never alter existing RNG stream IDs (`entities=1, events=2, raw=3, ahp=5, dematel=6, ratings=7, matrix=10` on `MCDM-MATCH`).
- Keep `Config!$B$2` anchor and seed-42 Consumer Goods 2023 test intact.
- Check [[Duplicates_And_Versions]] before editing any thesis draft/PDF; CorTeX is the live writing copy, local Prism files are references.
- Update `Brain_Update_Log.md` and relevant report/status notes (and push only vault paths) after durable writing decisions.
