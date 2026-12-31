---
title: Matching Model Methodological Review (2026-12-31)
tags: [matching, review, methodology, validation]
updated: 2026-12-31
---

# Matching Model Methodological Review (2026-12-31)

Critical methodological and technical review of the Many-to-Many Stable Matching model, based on the supplied LaTeX model description and the matching code on `MCDM-MATCH` (`app/core/matching/`, `backend/routers/matching.py`). No code was changed.

## Verdict

- **Mathematically valid as an IP:** For strict preferences, C1–C6 are a correct many-to-many stable-matching formulation; the implementation, independent `blocking_pairs` checker, Gale–Shapley solver, and worked examples agree.
- **Not yet representationally valid as a real buyer–supplier system:** the main weaknesses are near-complete acceptability with a positive score floor, treatment of relative MCDM scores as cardinal comparable utilities, zero-filling failed/missing historical gate years, arbitrary uniform capacities/weights/tie-breaking, and synthetic-only validation.
- **Status:** stylized proof-of-concept; not defensible as an empirical buyer–supplier matching model without fixing Critical P1–P2 and addressing Major P3–P8.

## Critical Findings

1. **P1 — Near-complete acceptability + willingness to match at any positive score.** `build_instance` accepts every qualified pair except terminated pairs (`market.py:149`); `satisfaction` clips scores to `1e-4` (`scores.py:54`). All acceptable partners are treated as strictly preferred to being unmatched. In the default Automotive 2023 sample, 71/75 pairs are acceptable. Real matching requires reservation utility, mutual consent, budgets, and minimum quality/contract thresholds; otherwise very poor pairs are forced into the market and can block.
2. **P2 — Historical qualification failure is encoded as zero satisfaction.** `yearly_scores` reindexes each historical year to the final matching-year cohort and fills missing scores with `0.0` (`scores.py:141`), then `satisfaction` takes a weighted average over three years (`scores.py:53`). A company that newly qualified in T is therefore penalized as if it had zero satisfaction in T-2/T-1, not merely missing. Fix: renormalize over available qualified years or define an explicit eligibility horizon; test entrant vs incumbent.

## Major Findings

3. **P3 — Relative MCDM scores are treated as cardinal, interpersonally comparable utilities.** TOPSIS/Fuzzy TOPSIS closeness and VIKOR `1-Q` are yearly relative scores depending on the competitor set, then combined with fixed year weights (0.2/0.3/0.5); `w = ωu + (1−ω)v` adds buyer and supplier scales. In the sample: TOPSIS ranges 0.25–0.85, VIKOR ranges 0.0001–1.0 with saturation and clipping (11/70 acceptable v entries = 1, 5/70 ≤ 1e-4). `Z` is not a cardinal welfare measure and `ω = 0.5` is not neutral across methods.
4. **P4 — Deterministic tie-breaking by entity order is arbitrary and material.** `buyer_rank`/`supplier_rank` use stable `argsort` (`market.py:51-59`), so ties are resolved by ID order (IDs follow generation order). VIKOR saturation produces many ties: the sample 2023 Automotive acceptable matrices have 14 duplicate-valued entries on the v side and 2 on the u side (70 acceptable pairs). Ties can change blocking and the stable matching; this needs tie-aware stability or a justified non-ID rule, plus sensitivity tests.
5. **P5 — Capacities are uncalibrated, uniform, and semantically ambiguous.** `BUYER_PLACES = 4`, `SUPPLIER_PLACES = 2` uniformly (`market.py:14`), not linked to `company_size`; model does not distinguish number of partners from order volume. In the sample, buyer capacity `5×4 = 20` vs. 71 acceptable pairs drives the result (all buyers full at 20 pairs). Capacity meaning, bounds, lower quotas, and empirical calibration are missing.
6. **P6 — Scores are computed on a different set than the acceptable market.** MCDM rankings use all qualified partners each year, including pairs later excluded as terminated; `build_instance` filters terminations only afterward (`market.py:133,149`). Because closeness/VIKOR distances are choice-set dependent, a barred pair still changes scores of other pairs. Recompute over `A` or justify the outside-option set.
7. **P7 — Method comparison confounds method with data source.** TOPSIS/VIKOR use raw workbook ratings, while Fuzzy TOPSIS uses `Fuzzy_TOPSIS_Ratings` (`scores.py:112-136`). Agreement values therefore mix method differences with different inputs (sample buyer Spearman 0.735–0.921; supplier 0.547–0.867). Compare all methods on a common input.
8. **P8 — The 0–1 objective may be inactive in practice and `ω` is unvalidated.** In the default sample, TOPSIS/VIKOR/Fuzzy TOPSIS all give IP = buyer-proposing GS = supplier-proposing GS (20 pairs), so `ω` does not affect the result when the stable matching is unique. The claim "optimal total satisfaction" needs qualification, plus count/multiplicity and `ω` sensitivity analysis.

## Minor Findings

- **P9 — Terminated pairs are excluded forever from `end_year <= T` (or accepted if `end_year > T`);** no cooldown/reactivation and the LaTeX wording "excluding terminated pairs" is ambiguous about future rows.
- **P10 — Matching is restricted to 2020–2023** because three-year scoring requires T-2; 2018–2019 cannot be matched. Requiring at least 2 qualified companies per side in every year (`MIN_COMPANIES`) rejects small/new markets.
- **P11 — Same-industry only and one MCDM method for both sides** are hard implementation restrictions; cross-industry or side-specific method choice may be relevant.

## Missing Information Before Final Conclusions

1. Business units/meaning of `q_b, q_s` and how they should be set (partner slots vs. volume; size dependence; lower quotas).
2. Qualification eligibility horizon: which years must be qualified, and how should historical gate failure be treated?
3. Acceptability/reservation rule: are all qualified non-terminated pairs truly acceptable; what threshold or mutual consent applies?
4. Justification for 3-year window and year weights; treatment of entrants/missing years.
5. Meaning of `Z` and `ω`: is cardinal comparability assumed, or is `ω` only a policy tie-breaker?
6. Tie handling and stability concept (weak/strong/super-stability; tie-break criterion).
7. Intended scope: same-industry, single-period, no quantity/contract terms, termination dynamics.
8. Empirical data/expert elicitation available to calibrate capacities, acceptability, and validate preferences.

## Validation Gaps

- Synthetic data only; no field/expert validation of acceptability, capacities, preferences, or realized matches.
- No sensitivity analysis over `ω`, year weights, capacities, acceptability threshold, tie-break, or MCDM method.
- No temporal/out-of-sample test (match at T vs. actual relationships/terminations at T+1).
- No robustness test for historical gate failures, missing years, or excluded-pair choice-set effects.
- Mathematical tests verify solver correctness, not representational validity; IP/GS mostly coincide in the default sample.

## Deliverable

- LaTeX version with the full review rewritten throughout in plain language (glossary, all six sections, plain explanations for P1–P11, 2–3 options each, validation questions, quick-summary appendix): `matching_model_review.tex` (repo root, untracked; compile with `pdflatex matching_model_review.tex`).

Linked: [[Matching_Model_Notes]], [[Matching_Layer_Audit_2026-12-31]], [[Agenda_And_Status]].
