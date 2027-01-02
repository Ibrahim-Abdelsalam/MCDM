# Section Blueprints & Before/After Rewrites

Empirical rhetorical move sequences synthesized from **126 non-ML research PDFs (125 unique works)** (`51` Elsevier/Top OR-AI, `20` Springer, `10` IEEE, `12` T&F/Emerald/Wiley/Society, `15` MDPI, `3` Conference, `15` Other). Anchor exemplars are cited by vault ID.

---

## 1. Abstract (5-Sentence High-Density Arc)

1. **Domain & operational tension:** One sentence stating why the decision problem matters in practice (no vague `"In today's fast-paced world"`).
2. **Gap:** One sentence naming what existing approaches neglect (e.g., one-sided evaluation, single-method rank sensitivity, or missing stability guarantees).
3. **Proposed framework:** One sentence naming the integrated methodology and exact cardinality/scope.
4. **Validation & key quantitative finding:** One sentence stating the testbed/scenario, key comparison, and concrete result.
5. **Implication:** One sentence summarizing the decision-support takeaway without hype.

*Corpus note:* Top Elsevier/Springer abstracts omit citations, undefined acronyms, and speculative future-work promises.

---

## 2. Introduction (Concrete Hook → Tension → Gap → Response)

Observed funnel structure in **83% (104/126)** of corpus papers; **51% (64/126)** open with a concrete real-world, industry, or regulatory hook.

1. **Concrete opening anchor** (`253.pdf`, `180.pdf`, `240.pdf`, `297.pdf`): Begin with an observable industrial episode, quantitative market fact, or tangible operational failure — never a meta-statement about the chapter.
2. **Escalation to the two-sided / multi-criteria tension:** Explain why standard procurement or single-side ranking breaks down under conflicting criteria, capacity limits, and mutual choice.
3. **Focused literature gap:** Bridge smoothly into 2–3 key streams and distill the exact unmet combination (optionally posing 2–4 concise research questions, modeled on `253.pdf`, `240.pdf`, `Grad1_Papers/68.pdf`).
4. **Proposed approach & honest status:** State what the framework integrates and distinguish implemented components from planned extensions in plain terms.
5. **Compact roadmap** (1 short paragraph, optional in thesis chapters): State how remaining sections connect logically rather than reading the Table of Contents word-for-word.

### Before (Robotic) vs. After (Journal-Grade)

> **Before:** *"This chapter establishes the foundation for the thesis. To make the decision problem concrete, consider the supply chain context. It is important because suppliers are scarce. It is also important because buyers compete. First, we address weighting. Second, we address ranking. Third, we address matching."*
>
> **After:** *"When the Ever Given blocked the Suez Canal in March 2021, manufacturers across automotive and consumer-goods networks confronted an immediate sourcing bottleneck: preferred suppliers were overbooked, yet emergency reallocation exposed financial and compliance weaknesses on both sides of the contract. Treating partner selection solely as a buyer-led ranking problem overlooks the fact that qualified suppliers also screen buyers for payment reliability, demand stability, and strategic fit. Bridging independent multi-criteria evaluations with a stable, capacity-aware matching mechanism therefore remains essential for transparent industrial decision support."*

---

## 3. Literature Review & Screening Methodology

Thematic synthesis appears in **91% (115/126)** of papers vs. chronological listing in only **17% (21/126)**; comparative matrices appear in **31% (39/126)**.

1. **Search & screening transparency:** State databases, query logic, inclusion/exclusion rules, and exact screening funnel counts (*use "structured literature search and screening" — omit the `PRISMA` label in this thesis*).
2. **Stream-based thematic synthesis:** Organize into 3–4 logical streams (e.g., *bi-directional evaluation & qualification gates*, *uncertainty-aware weighting & multi-method ranking*, *two-sided stable matching*). Within each stream, synthesize agreements first, then expose the stream's blindspot.
3. **Comparative literature matrix** (modeled on `9.pdf`, `180.pdf`, `240.pdf`): Place a compact feature-coverage table comparing closest benchmarks across structural dimensions (criteria symmetry, gates, uncertainty, multi-method validation, cardinality, stability).
4. **Consolidated gap paragraph:** Narrate the *empty intersection* revealed by the matrix in 1 tight paragraph leading naturally into Methodology.

### Before vs. After

> **Before:** *"Pan et al. (2020) studied R&D resource matching using WSM and Gale–Shapley. Kang et al. (2025) studied used-car matching with equal weights and MILP. Liu et al. (2024) studied remanufacturing matching with Grey BWM and TODIM."*
>
> **After:** *"Recent two-sided matching studies integrate multi-criteria evaluation to construct bilateral preferences, yet each treats scoring and weighting in isolation. Pan et al. (2020) convert fixed-weight sums into Gale–Shapley rankings without accounting for judgment uncertainty or consistency, whereas Kang et al. (2025) enforce blocking-pair stability in an integer program under equal attribute weights. Closer to our setting, Liu et al. (2024) account for uncertain criteria judgments via Grey theory and TODIM, but solve a one-to-one linear assignment lacking explicit stability constraints and cross-method ranking validation."*

---

## 4. Methodology & Mathematical Formulation

Numbered step-by-step procedures appear in **82% (103/126)** of corpus papers; explicit prose symbol glosses appear in **79% (99/126)**.

1. **Architectural overview + flowchart:** One brief paragraph linking inputs → qualification gates → weighting/ranking → matching, referencing a clean diagram (`9.pdf`, `105.pdf`, `218.pdf`).
2. **Method justification (why this, not X?):** Modeled on `253.pdf` and `Grad1_Papers/75.pdf`, justify each modeling choice briefly against an alternative (e.g., Fuzzy AHP vs. crisp AHP; 0–1 stable IP vs. proposer-optimal Gale–Shapley).
3. **Formal sets, parameters & upfront assumptions:** Present notation in a compact table (`260.pdf`, `218.pdf`) and state simplifying assumptions explicitly (`180.pdf`).
4. **Numbered algorithmic/model blocks:** Sequence steps cleanly (`Step 1`…`Step N`), grouping optimization equations into Objective → Quota constraints → Feasibility mask → Stability constraints → Integrality domains.
5. **Minimal worked example** (`Grad1_Papers/74.pdf`, `Grad1_Papers/75.pdf`, `Grad1_Papers/78.pdf`, `240.pdf`, `297.pdf`): Walk through a tiny numerical instance (or counterexample showing why a naive approach fails) before scaling to full experiments.

---

## 5. Data Generation & Experimental Design

1. **Rationale for synthetic / benchmark testbed:** Explain transparently why real bilateral industrial datasets with both-sided ratings and expert matrices are unavailable or confidential.
2. **Reproducibility & structural realism:** Document fixed RNG seeds, separated random streams (`17-sheet / 7-stream` schema), ranges, and causal/operational relationships (avoid claiming "real-world empirical data").
3. **Validation checks:** State independent verification checks (e.g., consistency ratios, gate monotonicity, zero-bias checks) before presenting downstream results.
4. **Experimental protocol:** Define baseline comparisons, parameter sweep grids (e.g., VIKOR `v` or bilateral balance `ω`), and compute/solver environment (e.g., Gurobi version, timeout, optimality gap).

---

## 6. Results, Comparative & Sensitivity Analysis

Observed across the corpus: sensitivity analysis (**44%**), comparative/baseline benchmarks (**39%**).

1. **Headline pattern first:** Open every results subsection with the primary finding, not `"Table 4 shows the results."`
2. **Quantitative grounding:** Cite exact deltas, correlations, or optimality gaps pointing concisely to the relevant table/figure.
3. **Confront anomalies transparently** (`Rank_Validation_Papers/1.pdf`): Highlight ties, overlapping closeness tiers, rank reversals, or high individual CRs directly and explain their mechanism.
4. **Comparative & sensitivity sweeps** (`Rank_Validation_Papers/4.pdf`, `Rank_Validation_Papers/12.pdf`, `Rank_Validation_Papers/14.pdf`, `Rank_Validation_Papers/21.pdf`, `122.pdf`, `160.pdf`): Vary key parameters systematically (e.g., VIKOR `v`, matching `ω`, quota tightness) and test cross-method rank overlap (`Spearman`, `Kendall`, `WS`) and matching Jaccard overlap.

### Before vs. After

> **Before:** *"Table 5 shows the buyer scores and supplier scores. Pair (B1, S1) has 0.88. Pair (B1, S2) has 0.67. Model B has Z = 1.55. Gale–Shapley has Z = 1.48. This proves Model B is better."*
>
> **After:** *"Enforcing bilateral stability incurs a modest welfare trade-off relative to the unconstrained optimum while eliminating proposer bias. As Table 5 indicates, the stability-constrained 0–1 IP achieves a total satisfaction of 1.55 with zero blocking pairs, narrowing the fairness gap compared with buyer-proposing Gale–Shapley without sacrificing feasibility under strict quotas."*

---

## 7. Discussion & Managerial Insights

Managerial/practical implications appear in **35% (44/126)** of papers (`Grad1_Papers/65.pdf`, `Grad1_Papers/68.pdf`, `240.pdf`, `253.pdf`).

1. **Mechanism explanation:** Explain *why* a shift happened (e.g., why VIKOR penalizes a single disastrous criterion shortfall whereas TOPSIS allows compensation).
2. **Actionable trade-offs:** Frame insights around concrete decisions a procurement/platform manager actually makes (e.g., tightening qualification gates vs. risking unfilled buyer slots; choosing egalitarian `ω = 0.5` vs. buyer- or supplier-leaning weights).
3. **Boundary conditions:** State plainly under what conditions a recommendation breaks down (e.g., identical weights collapsing matching into trivial assortative pairing).

---

## 8. Conclusion, Limitations & Future Work

Explicit limitations/future work appear in **47% (59/126)** of corpus papers.

1. **Synthesized takeaway (do NOT copy-paste the Abstract):** Restate the integrated answer to the research problem in fresh, past-tense summary prose.
2. **Key quantitative/structural findings:** 2–3 crisp sentences tying Phase 1 MCDM validation directly to Phase 2 matching performance.
3. **Candid scope limitations:** Acknowledge synthetic data assumptions, static annual snapshots, deterministic weights, or unmodeled contract dynamics (e.g., pricing negotiation, lead-time stochasticity).
4. **Specific, verifiable extensions:** Propose concrete next steps tied directly to stated limitations (not generic *"apply AI/big data in the future"*).
