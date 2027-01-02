# Corpus Style Analysis (126 Non-ML Research Papers)

Empirical audit completed on **2027-01-02** by the **King Agent + 11 Parallel Flash Style-Scanner Sub-Agents** across all non-ML PDFs in `EJUST_Grad_Brain/08_Papers/`.

- **Total Scanned:** **126 / 126 PDFs** (`0` empty required fields; **125 unique works** — `23.pdf` duplicates `Grad1_Papers/72.pdf`)
- **Groups:** Matching (`08_Papers/` top-level, excluding ML paper `95.pdf`): **31** · `Rank_Validation_Papers/`: **23** · `Grad1_Papers/`: **72**
- **Harvested Discourse Markers:** **879** raw phrases → **755** unique phrases

---

## 1. Publisher / Venue Distribution

| Venue Tier / Publisher | Count | Share |
| :--- | :---: | :---: |
| Elsevier / Top OR-AI Journals (*ESWA, ASOC, EJOR, JCLP, IJPE, COR, Omega, Fuzzy Sets*) | 51 | 40% |
| Springer (*JIM, Soft Computing, ECR, JORSC, ESPR, LNCS*) | 20 | 16% |
| MDPI (*Sustainability, Energies, Mathematics, Logistics*) | 15 | 12% |
| Other / Unclassified (regional OA, reports, preprints) | 15 | 12% |
| Taylor & Francis / Emerald / Wiley / Society (*Kybernetes, RAIRO-OR, JAABE, ASME, ACM*) | 12 | 10% |
| IEEE (*TFS, TSG, Access, VTC, ICA, IRC, IECON*) | 10 | 8% |
| Conference / Proceedings | 3 | 2% |

*Weighting policy:* Rules in `SKILL.md` prioritize prose craft from top-tier Elsevier, Springer, and IEEE journals while treating recurring flaws in lower-tier/conference papers as explicit anti-patterns.

---

## 2. Empirical Rhetoric & Craft Frequencies (`n = 126`)

| Writing Dimension / Pattern | Papers | Share |
| :--- | :---: | :---: |
| Thematic / grouped literature synthesis | 115 / 126 | 91% |
| Intro follows broad-to-narrow funnel (context → gap → contrib) | 104 / 126 | 83% |
| Tense shift: present for method/math, past for lit/results | 103 / 126 | 82% |
| Integral (author-subject) citations used | 103 / 126 | 82% |
| Math presented via numbered step-by-step algorithm/procedure | 103 / 126 | 82% |
| Math includes explicit prose symbol glosses (`where X denotes...`) | 99 / 126 | 79% |
| Third-person framing (`this paper` / `this study`) present | 81 / 126 | 64% |
| Parenthetical citation clusters dominant | 87 / 126 | 69% |
| Intro opens with concrete real-world / industry / policy hook | 64 / 126 | 51% |
| Explicit limitations / future work narrated | 59 / 126 | 47% |
| Sensitivity analysis narrated in results | 56 / 126 | 44% |
| Comparative / baseline benchmark narrated | 49 / 126 | 39% |
| Managerial / practical insights included | 44 / 126 | 35% |
| Comparative literature table / matrix used | 39 / 126 | 31% |
| Passive-dominant voice noted | 34 / 126 | 27% |
| Explicit active `we`-forward voice (not avoided) | 33 / 126 | 26% |
| Worked numerical example / counterexample included | 25 / 126 | 20% |
| Chronological literature review framing | 21 / 126 | 17% |
| Explicit formal Assumptions numbered | 14 / 126 | 11% |
| Avoids `we` entirely | 9 / 126 | 7% |

*Quality-audit note:* Sub-agents flagged at least one minor prose/copyediting flaw in **104 / 126** papers (83%) — proving that even published papers benefit from a strict final proofreading pass — and highlighted standout craft strengths worth emulating in **55 / 126** papers (44%).

---

## 3. Anchor Paper Exemplars (What to Emulate)

| Paper | Venue | Standout Craft Strength |
| :--- | :--- | :--- |
| **`253.pdf`** — Liu et al. (2024) | Springer (*JIM*) | Systematically justifies each method choice against an alternative before equations; maps problem bullets directly to 4 explicit RQs. |
| **`260.pdf`** — Yue et al. (2026) | Elsevier (*ESWA*) | Counterexample-driven operator refinement + upfront notation table before multi-phase optimization models. |
| **`9.pdf`** — Wu et al. (2020) | Elsevier (*ASOC*) | Clean architectural scaffolding: layer breakdown, Table 1 gap matrix, and seven-step solution walkthrough. |
| **`122.pdf`** — Pahwa et al. (2023) | ASME | Validates stability-vs-welfare trade-offs via simulated platform-bypassing behavior instead of abstract assertions. |
| **`160.pdf`** — Ryu & Lee (2020) | IEEE (*TSG*) | Decomposes objective terms intuitively and mirrors analytical cases 1-to-1 with numbered empirical experiments. |
| **`180.pdf`** — Liu et al. (2024) | Elsevier (*JCLP*) | Table 1 positioning matrix + underbraced objective-term labels make multi-term equations instantly readable. |
| **`240.pdf`** — Kang et al. (2025) | Springer (*ECR*) | Pairs comparative matrix with running numbered walkthroughs and visual case tables making interval math concrete. |
| **`297.pdf`** — Li et al. (2020) | Springer (*JORSC*) | Intuitive Didi-car timing analogy + motivational bridges (`"To avoid..."`) around formal Definition–Model–Algorithm blocks. |
| **`Rank_Validation_Papers/1.pdf`** — Colak et al. (2026) | Elsevier (*Ocean Eng.*) | Transparently confronts weak diagnostics (11/13 experts `CR > 0.10`, overlapping tiers) and pairs each with a targeted remedy. |
| **`Rank_Validation_Papers/4.pdf`** — Nazim et al. (2022) | Elsevier (*AEJ*) | Structured four-axis method comparison: agreement measure, operation count, rank-reversal insertion tests, and judgment counts. |
| **`Grad1_Papers/65.pdf`** — Harland et al. (2003) | Elsevier (*JPSM*) | Translates conceptual taxonomies into evolutionary diagrams and an actionable step-by-step tool; candid about limitations. |
| **`Grad1_Papers/66.pdf`** — Kwiesielewicz & van Uden (2004) | Elsevier (*COR*) | Crisp numerical counterexamples that immediately refute naive intuition about matrix consistency. |
| **`Grad1_Papers/68.pdf`** — Kaur & Prakash Singh (2021) | Elsevier (*IJPE*) | Explicit RQ-to-RO alignment and compelling cost-of-inaction scenario comparisons. |
| **`Grad1_Papers/74.pdf`** — Zadeh (1965) | Academic Press (*Inf. Control*) | Pedagogical clarity: pairs abstract definitions immediately with intuitive Comment blocks, numerical examples, and analogies. |
| **`Grad1_Papers/75.pdf`** — Buckley (1985) | Elsevier (*FSS*) | Motivates constructions with concrete numerical examples first; proves why the naive extension fails before introducing the alternative. |
| **`Grad1_Papers/76.pdf`** — Hwang & Yoon (1981) | Springer-Verlag | Parallel multi-domain opening examples ground abstract MCDM theory before formal problem axioms. |
| **`Grad1_Papers/78.pdf`** — Opricovic & Tzeng (2004) | Elsevier (*EJOR*) | Surgical analytical clarity: parallel derivations, bolded comparison axes, and minimal two-scale counterexample exposing TOPSIS rank reversal. |

---

## 4. Observed Flaws Across Corpus (Explicitly Guarded Against)

- **Missing formalism / citation drift:** Zero formal math definitions or misaligned IEEE citation numbers (`23.pdf`, `Grad1_Papers/72.pdf`).
- **Formulaic repetition:** Copy-paste symmetry across seller/buyer sections (`83.pdf`), repeated `"Similarly, Algorithm X"` boilerplate (`260.pdf`), or `"It should be pointed out/recalled that"` overuse (`Rank_Validation_Papers/31.pdf`).
- **Informal register:** `"let's take a look"` (`92.pdf`), `"rack their brains"` (`180.pdf`), `"As we know"` (`Grad1_Papers/59.pdf`), `"messy"` / `"tangled up"` (`Grad1_Papers/65.pdf`).
- **Overlong sentences & ESL/proofreading slips:** Comma-spliced run-ons (`137.pdf`, `218.pdf`), missing articles/subject–verb slips (`116.pdf`, `143.pdf`, `148.pdf`, `Grad1_Papers/60.pdf`, `Grad1_Papers/67.pdf`, `Grad1_Papers/68.pdf`), and equation-gloss typos (`Grad1_Papers/63.pdf`).
- **Single-example overclaiming:** Drawing general superiority claims from one tiny numerical example with no baseline or sensitivity analysis (`175.pdf`).
