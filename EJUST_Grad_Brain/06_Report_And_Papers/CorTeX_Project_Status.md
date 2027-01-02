---
title: CorTeX Writing Workspace Status
tags: [cortex, latex, report, writing, progress]
updated: 2027-01-02
---

# CorTeX Writing Workspace Status

- **Platform:** [CorTeX](https://cortex.corca.ai) — browser-based LaTeX collaboration.
- **Project:** `Graduation 2`
- **Project ID:** `prj_8fa28e409c00416aa4b7ff85d2488b6c`
- **Share link:** <https://cortex.corca.ai/share#TX-RDBevADOi11fT52rINzRcWRXqLYLiH-rT0sMdAW4>
- **Access:** link redirects to Google sign-in; the user signs in in the OpenCode in-app browser, then the project is visible. No credentials/tokens should be stored in this vault.
- **Claude cloud sessions (2027-01-02):** they cannot sign in through the share link. CorTeX has an MCP server (`https://cortex.corca.ai/mcp`), but connecting was refused for the user's account: "Remote access requires Standard or Pro and an active account." Free route: **Project actions → Export ZIP**, attach the ZIP to the chat, then paste the edited text back into the live file (Import ZIP adds a new folder and replaces nothing).
- **Last edited:** 2027-01-02 — Chapter 1 Introduction rewritten in natural scholarly prose and polished against the `academic-writing-style` skill (rev 36: tightened paragraphs/sentences, removed ML/RL/blockchain mention, corrected six→five MCDM methods, thematic contributions, compact outline); DEMATEL mentions removed; 19-entry References intact.

## Draft vs repo check (2027-01-02, read only, no CorTeX edit made)

Read `Final_Draft.tex` in the built-in browser against `MCDM-MATCH` at `d7794df`. Edits are **proposed and waiting for the user's approval**.

- **State:** Chapter 1 written, 19 cited keys = 19 `\bibitem`; 52 `[Text Here]` placeholders left (front matter 4, Ch. 2 6, Ch. 3 12, Ch. 4 7, Ch. 5 7, Ch. 6 7, Ch. 7 4, appendices 5).
- **Files:** the signed-in account sees only `Final_Draft.tex`. `Draft_Grad1.tex` and the images listed below are not visible, and the title page logo fails to compile (all 5 review items are `logo(2).png` not found). Cause unknown.
- **Chapter 1 statements that no longer match the code:**
  - Says the matching layer is still being completed: the Gurobi 0-1 IP, stability check, API, page and run history exist (`app/core/gurobi_matching/`). Gale-Shapley does not exist.
  - Says failed years are renormalized: `app/core/matching/scores.py:140` scores them 0.
  - Says a three-year window, Fuzzy AHP and all three ranking methods feed matching: `inputs.py:64-65` uses the matching year, crisp AHP and TOPSIS only.
  - Says capacities are company-registered: one `q_b` and one `q_s` per run, default 2.
  - Says pairs need explicit mutual consent: every qualified same-industry pair is acceptable except generated 5% terminated pairs.
  - Says weights were "elicited" from experts: they are generated.
  - Says the 28-study corpus covers MCDM evaluation research: the screening workbook covers two-sided matching literature.
- **For Chapters 4 and 6:** the default workbook (seed 42, 15 suppliers / 5 Automotive buyers) has no failed gate and no inactive supplier (3% of 15 rounds to 0). The 100/25 all-industry workbook has 74 failed company-years and 3 inactive suppliers.

## Project files

- `Final_Draft.tex` — active document (new report skeleton)
- `Draft_Grad1.tex` — previous full Grad 1 draft (source content; review diagnostics target this file)
- Images: `AHP_Figure.png.jpeg`, `Fuzzy_AHP_Figure.png.jpeg`, `Arch.png`, `Mckinsey Report Figure 1.jpg`, `Mckinsey Report Figure 2.jpg`, `TOPSIS.drawio.png`, `VIKOR Diagram.drawio.png`, `logo(2).png`

## Current writing state (2027-01-02)

- **`Final_Draft.tex` is a restructured skeleton with Chapter 1 now drafted** (contentRevision 36; tone revised at rev 34 and polished against the 126-paper writing skill at rev 36; DEMATEL omitted at this stage because it is not yet integrated).
  - Title updated to: **"A Two-Sided Supplier–Buyer Decision Support System Integrating Fuzzy MCDM and Stable Many-to-Many Matching"**
  - Title page, front matter, 7 main chapters, references, and Appendices A–E are defined.
  - **Chapter 1 — Introduction is written** across the six existing subsections (Background and Motivation; Problem Context; Problem Statement; Research Objectives; Scope and Main Contributions; Report Outline): disruption → bilateral selection → MCDM/matching gap; illustrative automotive assembler explicitly marked as a constructed composite grounded in public 2021 events; Phase 1 implemented vs Phase 2 planned/team-owned wording; six subsections contain no `[Text Here]`. **Tone revised (rev 34, 2027-01-02):** rewritten in natural research-paper prose after feedback that the earlier draft was robotic (starts directly with the Ever Given episode instead of a meta-opener; signposting and transitions modeled on the research papers in `08_Papers/`; less checklist-style repetition). **Skill polish (rev 36, 2027-01-02):** applied the `academic-writing-style` skill — split long sentences/paragraphs, removed explicit ML/RL/blockchain scope exclusion per skill guardrail, corrected "six MCDM methods" to **five** (AHP, Fuzzy AHP, TOPSIS, Fuzzy TOPSIS, VIKOR), rewrote main contributions thematically instead of "the first/second/third", condensed Report Outline into one logical roadmap paragraph, and improved thematic synthesis in the gap paragraph; 19 citations ↔ 19 bib entries verified. **Team preferences (2027-01-02):** avoid the PRISMA label in the report — use "structured literature search and screening" wording instead (applied to Chapter 1 and Chapter 2 heading, rev 33); **do not mention DEMATEL in the report at this stage** because it is not yet integrated — removed from Chapter 1 and the skeleton headings "Criteria Weighting (AHP and Fuzzy AHP)" and "Criteria Weights and Consistency" (rev 35).
  - Chapters 2–7 and appendices still contain `[Text Here]` placeholders.
  - **References rebuilt for Chapter 1:** 19 `\cite` commands ↔ 19 `\bibitem` entries, no missing/unused keys, placeholder `ref1` removed. Additional chapters will need new verified entries.
  - Academic year on title page is `2026–2027` with a source comment to change back to `2025–2026` if required — **still needs confirmation**.
  - Browser preview shows the Introduction rendered with resolved numeric citations; CorTeX review diagnostics still showing undefined citations belong to `Draft_Grad1.tex`, not `Final_Draft.tex`.
- **`Draft_Grad1.tex` still holds the old full draft content** (pre-cleanup framing: includes ML/RL/blockchain and removed `Business_Vars` / `Relationships` material).

## Writing style guidance (2027-01-02)

- **Reusable workspace skill (126-paper empirical audit, 2027-01-02):** `.agents/skills/academic-writing-style/SKILL.md` (plus `references/` for section blueprints, phrasebank/anti-patterns, math/citation conventions, and full 126-paper corpus statistics). Activate when drafting or polishing Chapters 2–7. **Reviewed and aligned 2027-01-02:** locked matching notation (`b`/`s`, `q_b`/`q_s`, `u_bs`/`v_bs`, `ω`, `x_bs`/`y_bs`/`z_bs` instead of `i`/`j`/`λ`), corrected paper paths relative to `EJUST_Grad_Brain/08_Papers/` (all 40 referenced PDFs verified), clarified corpus as 126 PDFs / 125 unique works (`23.pdf` = `Grad1_Papers/72.pdf`), and added the locked-notation guardrail.
- **Learn from the paper library in the brain** (`08_Papers/`, especially the introductions of Liu et al. 2024 `253.pdf`, Wu et al. 2020 `9.pdf`, Wang & Liang 2023 `83.pdf`, Gao et al. 2024 `137.pdf`, Yue et al. 2026 `260.pdf`, and Yahia et al. 2025 `23.pdf`):
  - Open with a concrete phenomenon or event, then move from context to tension/gap and finally to the proposed response.
  - Use natural transitions ("However", "In practice", "Taken together", "The literature points to the same gap") rather than meta-openers such as "This chapter establishes..." or "To make the decision problem concrete...".
  - Avoid mechanical litanies ("It is X because... It is Y because...") and excessive "First/Second/Third" scaffolding; keep prose flowing while retaining technical precision.
  - Vary sentence length and paragraph rhythm; use lists only for research questions, objectives, or genuinely enumerable items.
  - Keep detailed technical content and verified citations, but keep contribution/status statements plain and tied to what exists.

## Final_Draft.tex outline

- Front matter: Acknowledgement, Abstract, Table of Contents/List of Figures/Tables, Abbreviations, Nomenclature
- **1 Introduction:** Background and Motivation; Problem Context; Problem Statement; Research Objectives; Scope and Main Contributions; Report Outline
- **2 Literature Review:** Review Methodology and Screening; Supplier and Buyer Evaluation; MCDM Methods; Two-Sided and Stable Matching Approaches; Comparative Literature Matrix; Consolidated Research Gaps
- **3 Methodology:** End-to-End Framework Overview; Qualification Gates and Acceptable Pairs; Criteria Definition and Operationalization; Criteria Weighting (AHP and Fuzzy AHP); Entity Evaluation and Ranking (TOPSIS, Fuzzy TOPSIS, VIKOR); Multi-Year Aggregation and Pairwise Preference Construction; Many-to-Many Stable Matching Model (0–1 IP) — sets/parameters/variables, mathematical formulation, illustrative worked example; Gale–Shapley Baseline Algorithms; Post-Matching Stability and Feasibility Verification; Comparative Analysis Framework
- **4 Data Generation and Validation:** Why Synthetic Data and Platform Requirements; Generator Overview, Seeds, and Workbook Schema; Companies, Criteria, and Qualification Gates; Yearly Performance Scores, Dynamics, and Events; Business Variables, Expert Judgments, and Relationships; Matching Input Data (Capacities, Compatibility, and Exclusions); Data Validation Checks and Modelling Assumptions
- **5 System Architecture and Implementation:** System Architecture Overview; Core Computation Modules; Matching Solver Integration (Gurobi IP and Gale–Shapley); Backend API Design; Frontend User Interface; Error Handling, Robustness, and Fallbacks; Software Testing and Solver Verification
- **6 Results and Analysis:** Criteria Weights and Consistency; Supplier and Buyer Ranking Comparison; Matching Results: Gurobi IP vs. Gale–Shapley; Sensitivity and Ablation Analysis; Computational Performance and Scalability; Method Selection Guidelines and Parameter Recommendations; Managerial Insights and Trade-Offs
- **7 Conclusion and Future Work:** Summary of Findings (Phase 1 Fuzzy MCDM; Phase 2 Matching, Solver Integration, Validation); Limitations; Future Work
- **References**
- **Appendices:** A Workbook Data Dictionary; B Complete AHP Pairwise Matrices and Expert Profiles; C Extended Mathematical Proofs and Examples; D Additional User Interface Screenshots; E Validation and Test Summary

## CorTeX review diagnostics (on Draft_Grad1.tex)

- **20 items to review** shown, all **undefined citations**; **199 advisories** collapsed.
- Unique missing citation keys (19 keys, 20 occurrences):
  - `jain2018supplier` (line 1104)
  - `tavana2016hybrid` (1106)
  - `cavalcante2019supervised` (1131)
  - `harris2020array` (1157)
  - `oneill2014pcg` (1194)
  - `ec2003sme` (1547)
  - `kraljic1983purchasing` (1571)
  - `yahia2025framework` (1612)
  - `dickson1966analysis` (1615)
  - `ho2010multi` (1615)
  - `hald2009towards` (1618)
  - `huttinger2012drivers` (1618)
  - `pulles2016impact` (1618)
  - `hwang1981multiple` (1684)
  - `deboer2001review` (1707)
  - `tang2006perspectives` (1796 and 2019)
  - `jassbi2014dynamic` (1798)
  - `jimenez2017multiperiod` (1798)
  - `mckinsey2020risk` (2017)

## Issues to fix in the writing

1. **Migrate content** from `Draft_Grad1.tex` into `Final_Draft.tex` section by section — Chapter 1 is done; Chapters 2–7 still mostly `[Text Here]`.
2. **Rewrite §4.5** — still titled "Business Variables, Expert Judgments, and Relationships", but `Business_Vars` / `Relationships` sheets were removed from the cleaned repo. Replace with actual 17-sheet generator content (entities, ratings, Events_Log, experts, AHP/fuzzy ratings); omit DEMATEL from report wording for now because it is not integrated.
3. **Extend bibliography** — Chapter 1 bibliography is in place (19 verified entries); add/verify entries as Chapters 2–7 are written. Old `Draft_Grad1.tex` still has its own 20 undefined-citation review items.
4. **Confirm academic year** (`2026–2027` vs `2025–2026`) on title page.
5. **Sync Phase 2 sections after implementation** — §3.7–3.10, §4.6, §5.3, §6.3 depend on matching builder/IP/Gale–Shapley (#28, #7, #34, #36, #39); write methodology now but results only after code/tests exist.
6. Keep all numbers consistent with cleaned repo (**17 sheets / 7 RNG streams**), not old Drive 20-sheet snapshot or old ML content.

## Next writing actions

> **Introduction handoff (2027-01-02):** a paste-ready new-chat prompt and full project/writing context for drafting Chapter 1 is in [[Introduction_Draft_Handoff_2027-01-02]]. Start there; matching rebuild is paused and the team owns `MCDM-MATCH` matching work (no new commits as of 2027-01-02).

- [x] Port/rewrite **Chapter 1 Introduction** in `Final_Draft.tex` (2027-01-02): concrete disruption story → bilateral selection → MCDM/matching gap; illustrative composite disclosed; Phase 1 vs Phase 2 status; 19 verified citations.
- [ ] **Chapter 2 Literature Review (next):** structured literature search and screening methodology (299 screened, 28 included, 14 core, 2 maybe, 269 excluded, 11 full-text reviewed; **do not use the PRISMA label** per team preference), supplier/buyer evaluation, MCDM, two-sided/stable matching, comparative matrix, consolidated gaps; strip ML/RL/blockchain framing.
- [ ] Port/rewrite Methodology chapters (criteria, weighting, TOPSIS/Fuzzy TOPSIS/VIKOR).
- [ ] Rewrite Data Generation chapter for the 17-sheet / 7-stream generator.
- [ ] Extend verified bibliography beyond Chapter 1; old `Draft_Grad1.tex` undefined citations remain unresolved in that file.
- [ ] Fill System Architecture and implementation sections from actual repo modules/routes/pages.
- [ ] Leave Results/Phase 2 sections ready for real matching outputs.

## Links

- [[Report_Outline]]
- [[Duplicates_And_Versions]]
- [[Prism_LaTeX_Catalog]]
- [[Agenda_And_Status]]
- [[Introduction_Draft_Handoff_2027-01-02]]
