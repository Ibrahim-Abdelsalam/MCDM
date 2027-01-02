# Mathematical, Visual & Citation Conventions

Synthesized from the **126-paper style audit** — highlighting conventions from top-tier OR/AI exemplars (`253.pdf`, `260.pdf`, `9.pdf`, `122.pdf`, `160.pdf`, `180.pdf`, `240.pdf`, `297.pdf`, `Grad1_Papers/66.pdf`, `Grad1_Papers/74.pdf`, `Grad1_Papers/75.pdf`, `Grad1_Papers/78.pdf`, `Rank_Validation_Papers/1.pdf`, `Rank_Validation_Papers/4.pdf`, `Rank_Validation_Papers/14.pdf`).

---

## 1. Prose-to-Equation Integration

- **Never drop a "floating" equation:** Every display equation must be introduced by a motivating sentence explaining *what it computes or enforces* (`297.pdf`, `160.pdf`).
- **Punctuate math as grammar:** End display equations with a comma if followed by `where ... denotes ...`, or a period if the sentence ends.
- **Gloss every symbol once (79% of corpus):** Immediately define indices, parameters, and variables in compact prose (`where $x_{bs} \in \{0,1\}$ equals 1 if buyer $b$ is matched to supplier $s$, and 0 otherwise`) **and** provide an upfront notation table when the symbol count exceeds ~10 (`260.pdf`, `218.pdf`).
- **One notation system per thesis:** Do not reuse $b, s$ for different entities across chapters; keep the locked matching notation ($B$, $S$, $A$, $u_{bs}$, $v_{bs}$, $w_{bs} = \omega u_{bs} + (1-\omega)v_{bs}$, $q_b$, $q_s$, $\omega$) fixed to the codebase.
- **Justify method choices before formulas (`253.pdf`, `Grad1_Papers/75.pdf`):** Briefly state why the chosen method fits the problem better than an obvious alternative (or show a tiny counterexample proving why a naive approach fails, as in `Grad1_Papers/66.pdf` and `Grad1_Papers/75.pdf`).

## 2. Optimization & Stable Matching Formulation Layout

Follow the clean OR structure used in `122.pdf`, `180.pdf`, `240.pdf`, `297.pdf`, and `253.pdf`:

1. **Sets & Indices:** $b \in B$ (buyers), $s \in S$ (suppliers), acceptable pairs $(b,s) \in A \subseteq B \times S$.
2. **Parameters & Domains:** Pair-specific satisfaction scores $u_{bs}, v_{bs} \in (0,1]$, quotas $q_b, q_s \in \mathbb{Z}_{\ge 0}$, binary feasibility mask $F_{bs} \in \{0,1\}$, balance weight $\omega \in [0,1]$ (default $\omega = 0.5$).
3. **Decision Variables:** Declared explicitly with domain ($x_{bs}, y_{bs}, z_{bs} \in \{0,1\}$).
4. **Objective Function:** Single display equation; use short prose or `\underbrace{}` labels (`180.pdf`) when summing multiple economic/satisfaction terms.
5. **Grouped Constraints with Inline Meaning Labels:**
   - Capacity / quota limits (`\text{(C1–C2)}`)
   - Feasibility / qualification mask (`x_{bs} \le F_{bs}`; unacceptable pairs fixed to 0)
   - Blocking-pair stability linearization
   - Integrality / binary domains
6. **Follow-up intuition sentence:** Translate the trickiest constraint (especially stability linearization) into one plain-English sentence right after the block.

## 3. Worked Examples & Minimal Counterexamples

Modeled on `Grad1_Papers/74.pdf`, `Grad1_Papers/75.pdf`, `Grad1_Papers/78.pdf`, `240.pdf`, and `297.pdf`:
- Pair dense multi-step algorithms with a **small 2×2 or 3×3 worked numerical walkthrough** so readers can trace every transformation by hand.
- Use **counterexamples** (`Grad1_Papers/66.pdf`, `Grad1_Papers/78.pdf`, `260.pdf`) when proving a methodological flaw (e.g., why relative min-max normalization can trigger rank reversal, or why identical criteria weights collapse matching into trivial assortative pairing).

## 4. Tables & Figures: Interpretation Rule

- **Golden rule:** Never narrate a table row-by-row. State the **headline pattern**, cite **1–2 concrete anchors** (e.g., highest/lowest or exact gap), and explain **why the exception or divergence occurs** (`Rank_Validation_Papers/1.pdf`, `Rank_Validation_Papers/21.pdf`).
- **Dual-channel clarity (`105.pdf`, `Grad1_Papers/65.pdf`):** Place conceptual/architectural flowcharts *before* dense matrix algebra so the reader already holds the mental map.
- **Standalone captions:** Every table and figure caption should communicate *what is shown, the scenario/year/seed, and the key parameter setting* without forcing the reader to hunt through paragraphs.
- **Confront weak diagnostics:** When a metric reveals overlap, ties, or high inconsistency (e.g., `Rank_Validation_Papers/1.pdf`, `CR > 0.10`), report it candidly and link it to the verification or tie-breaking rule.

## 5. Citation Integration Conventions

- **Non-integral (parenthetical) clusters (69% of corpus):** Use for stream-level claims and consensus statements:
  > *"...two-sided evaluation frameworks explicitly model reciprocal partner preferences (Pan et al., 2020; Liu et al., 2024; Kang et al., 2025)."*
- **Integral (author-as-subject) citations (82% of corpus):** Use when critiquing, extending, or comparing a specific model:
  > *"Opricovic and Tzeng (2004) demonstrated that vector normalization in TOPSIS can reverse rankings under affine rescaling."*
- **Never** write `"Reference [12] showed..."` (`120.pdf`) or stack 8 citations on a trivial truism.
- **Zero broken references:** Confirm every `\cite{}` matches a verified `\bibitem{}` or BibTeX entry **1-to-1** (explicitly guarding against the mismatch flaws seen in `23.pdf` and `Grad1_Papers/72.pdf`).
- **Match tense to citation:** Use **past simple** for specific experiments/models (*"demonstrated"*, *"formulated"*) and **present perfect** for collective trends (*"have explored"*).
