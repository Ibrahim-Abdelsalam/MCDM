---
name: academic-writing-style
description: >-
  Empirical academic writing style guide distilled from 126 peer-reviewed MCDM,
  rank-validation, and two-sided matching research papers. Use whenever drafting,
  rewriting, polishing, or reviewing thesis chapters, CorTeX/LaTeX sections,
  journal manuscripts, literature reviews, mathematical formulations, or results
  discussions to produce natural, publication-grade scholarly prose free of
  robotic or checklist phrasing.
---

# Academic Writing Style (126-Paper Empirical Guide)

Use this skill to write, rewrite, or audit scholarly prose in the style of top-tier Operations Research, AI, and Supply Chain journals (*Elsevier: ESWA, ASOC, EJOR, JCLP, IJPE, COR*; *Springer: JIM, Soft Computing, ECR*; *IEEE*). Every rule below is empirically derived from a style audit of **126 non-ML PDFs (125 unique works)** (`31` Matching + `23` Rank Validation + `72` Grad 1; `23.pdf` duplicates `Grad1_Papers/72.pdf`).

## Reference Routing (Load Only What You Need)

| Task | Load Reference |
| :--- | :--- |
| Structuring an Abstract, Intro, Lit Review, Method, Data, Results, Discussion, or Conclusion; before/after rewrites | [section_blueprints.md](./references/section_blueprints.md) |
| Choosing natural discourse markers, gap pivots, hedges, or removing robotic/ESL anti-patterns | [phrasebank_and_transitions.md](./references/phrasebank_and_transitions.md) |
| Weaving equations, symbols, optimization constraints, tables, figures, and citations into prose | [math_and_evidence_conventions.md](./references/math_and_evidence_conventions.md) |
| Checking venue statistics, anchor-paper exemplars, and observed quality flaws across the 126-paper corpus | [corpus_style_analysis.md](./references/corpus_style_analysis.md) |

## Core Publication-Grade Principles

1. **Voice & Person (Balanced Scholarly Register)**
   - In the 126-paper corpus, third-person framing (`this paper` / `this study`, 64%) is paired selectively with active `we` (26% explicit `we`-forward; 7% avoid `we` entirely) and passive constructions (27% passive-dominant).
   - **Rule:** Prefer **active, concise verbs** for contributions and design choices (*"We formulate..."*, *"This study integrates..."*) and **measured passive voice** only when the object or mathematical operation deserves focus (*"Each criterion rating is normalized via..."*). Never repeat `"is proposed"` / `"is obtained"` across consecutive sentences.

2. **Tense by Section (Observed in 82% of Corpus)**

| Section / Move | Default Tense | Example Pattern |
| :--- | :--- | :--- |
| Established facts & domain context | Present simple | *"Two-sided markets require both sides to accept the assignment."* |
| Prior studies (general consensus) | Present perfect / Present | *"Recent studies have combined fuzzy weighting with..."* |
| Specific cited study / experiment | Past simple | *"Liu et al. (2024) modeled bilateral matching for..."* |
| Mathematical definitions, model, code | Present simple | *"Equation (4) enforces capacity bounds on each buyer."* |
| Observed case-study / test results | Past simple (or Present for table refs) | *"Table 3 shows that stability reduced total utility by..."* |
| Conclusions & implications | Past (what was done) + Present (what it means) | *"We implemented... The comparison confirms that..."* |

3. **Concrete-to-Abstract Arc & Rhythm**
   - Top-tier papers ground theory early: open with a concrete industrial phenomenon, disruption, or counterexample (51% of corpus; e.g., `253.pdf`, `180.pdf`, `297.pdf`, `Grad1_Papers/78.pdf`), pivot through a crisp tension/gap into the proposed model (83% funnel arc), and alternate short declarative anchors with medium analytical sentences.
   - **Never** write meta-openers (*"This chapter establishes..."*, *"To make the decision problem concrete..."*) or mechanical litanies (*"It is X because... It is Y because..."*).

4. **Thematic Synthesis Over Study Catalogs (91% of Corpus)**
   - Group related citations by methodological stream or unresolved tension rather than writing sequential `"Author A did X. Author B did Y."` paragraphs.
   - Use **parenthetical clusters** (69%) when asserting a shared stream, and **integral citations** (82%) when contrasting or extending a specific paper's assumption, equation, or flaw.

5. **Claim Calibration & Transparency**
   - Calibrate claims to verified evidence (modeled after `Rank_Validation_Papers/1.pdf` and `Grad1_Papers/65.pdf`). Name weak diagnostics, parameter assumptions, and scope limits directly rather than hiding behind inflated adjectives (*"revolutionary"*, *"optimal in all cases"*, *"seamless"*).

## Project-Specific Guardrails (MCDM + Two-Sided Matching Thesis)

When drafting or editing `Final_Draft.tex` (CorTeX `Graduation 2`) or any thesis artifact in this repository, enforce these non-negotiable constraints:

- **No ML phase:** The machine-learning layer was permanently dropped; frame the pipeline strictly as `Qualification Gates -> Bi-Directional MCDM -> Two-Sided Matching`.
- **No DEMATEL mentions yet:** Omit DEMATEL from report prose, abstracts, and chapter headings until it is actually integrated into the pipeline (2027-01-02 team decision).
- **Avoid the `PRISMA` label:** Describe Chapter 2 screening as *"structured literature search and screening"* rather than PRISMA (2027-01-02 team decision).
- **Canonical data architecture:** Cite the cleaned **17-sheet / 7-RNG-stream** generator (never the stale 20-sheet Drive snapshot or removed `Business_Vars` / `Relationships` sheets).
- **Verified citations only:** Do not copy unverified entries from `Elicit_Paper_Summaries.md` or leave broken citation keys. Verify every `\cite{}` against `Paper_Catalog.md` or the source PDF.
- **Locked matching notation:** Use buyers $b \in B$, suppliers $s \in S$, acceptable pairs $A \subseteq B \times S$, capacities $q_b, q_s$, satisfaction $u_{bs}, v_{bs}$, combined weight $w_{bs} = \omega u_{bs} + (1-\omega)v_{bs}$, and balance weight $\omega$ (default $0.5$). Do not use $\lambda$ or $i/j$ for matching.
- **Natural flowing prose:** Keep `First / Second / Third` lists strictly for genuine enumerable items (e.g., research questions, objectives, or algorithmic steps); write transitions organically (*"However"*, *"In practice"*, *"Taken together"*).

## 5-Step Drafting & De-Robotizing Procedure

1. **Confirm Move Sequence & Scope:** Identify the target section type in [section_blueprints.md](./references/section_blueprints.md) and verify all numbers, citations, and project guardrails before writing prose.
2. **Draft Core Argument First:** Write the claim → mechanism → evidence spine for each paragraph (one central idea per paragraph, ~80–160 words in journal prose).
3. **Integrate Math, Tables & Citations:** Apply [math_and_evidence_conventions.md](./references/math_and_evidence_conventions.md) — define every symbol, motivate method choices against alternatives, and interpret table patterns/anomalies instead of reading every cell aloud.
4. **Apply Natural Transitions & Hedging:** Use [phrasebank_and_transitions.md](./references/phrasebank_and_transitions.md) to replace abrupt jumps, robotic scaffolds, and overstated claims.
5. **Run the Anti-Robotic Audit & Proofread Pass:** Eliminate all banned phrases, sentence fragments, missing articles, subject–verb slips, symbol mismatches, and duplicate transition openers (`"It should be noted that"` max once per section).

## Pre-Submission Quality Gate

Before finalizing any drafted or rewritten academic text, verify:

- [ ] **No meta-openers or checklist litanies:** Opening paragraph starts directly with the domain phenomenon, operational tension, or key result.
- [ ] **Tense consistency:** Past for cited studies and completed runs; present for definitions, equations, and general truths.
- [ ] **Equation hygiene:** Every symbol glossed before/right after the equation; display math punctuated as part of the surrounding sentence.
- [ ] **Table/Figure rule:** Prose synthesizes the *trend, trade-off, or anomaly* rather than repeating raw table cells verbatim.
- [ ] **Project guardrails clean:** Zero mentions of ML phase, DEMATEL (until integrated), `PRISMA` label, or stale 20-sheet claims.
- [ ] **Citations & grammar audited:** Zero undefined/misaligned citations, zero unproofread typos (`"Shapely"`, `"E-commence"`, `"To our acknowledge"` — real errors flagged in the 126-paper audit), and no sentence exceeds ~35–40 words without clear subordination.
