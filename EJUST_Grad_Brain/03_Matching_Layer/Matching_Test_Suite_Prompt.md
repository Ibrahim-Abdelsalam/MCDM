---
title: Matching Test Suite Prompt
tags: [matching, gurobi, testing, prompt]
updated: 2027-01-02
---

# Matching Test Suite Prompt

For Ibrahim: open Claude Code in the MCDM folder and paste everything below the line. Related notes: [[Matching_Model_Notes]], [[Matching_Replan_Open_Decisions]].

---

Build and run a full test suite for the many-to-many stable matching model in this repository. It must check two things: that the software works, and that the mathematics is correct. Run everything on this machine.

## Before you write tests

1. Check `git status`. If there is uncommitted work, stop and ask me. Otherwise switch to `MCDM-MATCH`, run `git pull`, and work directly on it. Do not create a new branch.
2. Read `AGENTS.md`, `CLAUDE.md`, `EJUST_Grad_Brain/03_Matching_Layer/Model.pdf`, and the matching review and notes in the same folder. Where the notes and the code disagree, trust the code and tell me.
3. Read the code under test:
   - `app/core/gurobi_matching/` (`solver.py`, `inputs.py`, `runner.py`, `history.py`)
   - `app/core/matching/scores.py`
   - `app/core/gurobi_runtime.py`
   - `backend/routers/gurobi_matching.py` and `backend/routers/matching.py`
4. Read `tests/test_gurobi_matching.py`, `tests/test_matching.py`, `tests/test_matching_api.py` and `tests/test_gurobi_runtime.py`. Extend what they cover and don't repeat it.
5. Install `requirements.txt`. Report the Gurobi version and whether the license is full or size-limited (2,000 variables and 2,000 constraints). Run the existing tests once and record the result as the baseline.

## The model

For each acceptable pair (b, s) in A, u and v are the buyer's and supplier's satisfaction, both in (0, 1], and w = ω·u + (1 − ω)·v. The variables x, y and z are binary.

Maximize Z = Σ w·x, subject to:

- **C1:** each buyer has at most q_b suppliers.
- **C2:** each supplier has at most q_s buyers.
- **C3:** h_b(s) ≥ q_b·y, where h_b(s) counts the matched suppliers that b prefers to s.
- **C4:** h_s(b) ≥ q_s·z, where h_s(b) counts the matched buyers that s prefers to b.
- **C5:** x + y + z ≥ 1, so there is no blocking pair.
- **C6:** x, y and z are 0 or 1.

Two tie rules are not in the PDF:

- **Tie A, equal scores in one company's ranking:** the partner that scores this company higher comes first, then company ID.
- **Tie B, several stable matchings with the same best Z:** choose the highest total u, then company ID, and report the others.

## Part A: mathematical tests

1. **PDF example.** The result is {(B1,S1), (B1,S2)} with Z = 1.55. The matching {(B1,S1), (B1,S3)} is rejected, with blocking pairs (B1,S2) and (B2,S2). Check all five rows of Table 3.
2. **Each constraint separately.** For C1 to C5, fix x to a matching that breaks only that rule and confirm that the model is infeasible. Confirm that y or z cannot be 1 when the company is not full with better partners.
3. **Independent oracle.** Write a brute-force solver in the test code that uses neither Gurobi nor the project's `check_matching`. On at least 300 small random markets with fixed seeds, compare the best Z, the chosen pairs and the full list of tied optimal matchings. Include unequal capacities, missing pairs, coarse scores that create many ties, and ω in {0, 0.3, 0.5, 0.7, 1}.
4. **The checker itself.** Compare `check_matching` with the independent checker on both stable and unstable matchings.
5. **Gale–Shapley.** Write buyer-proposing and supplier-proposing deferred acceptance as test helpers. Both results must be stable, and the Gurobi Z must be at least as high as each. With ω = 1, total u must equal the buyer-proposing result. With ω = 0, total v must equal the supplier-proposing result.
6. **Properties that must always hold:**
   - Every company has the same number of partners in all stable matchings of a market.
   - Changing the input order does not change the result.
   - Swapping buyers with suppliers and ω with 1 − ω gives the same Z.
   - Raising ω never lowers total u and never raises total v in the optimal matching.
   - When only one stable matching exists, ω changes Z but not the pairs.
7. **Ties.** Test Tie A and Tie B separately and together, including scores that differ by less than the solver tolerance.
8. **Edge cases.** Cover no acceptable pairs, one buyer and one supplier, capacity larger than the number of partners, all scores equal, and a market where every pair is terminated. Invalid values (ω outside 0 to 1, capacity below 1, scores outside (0, 1], NaN) must be refused with a clear message.

## Part B: functional tests

1. **Scores.** Recalculate u and v by hand for one small industry with TOPSIS, VIKOR and Fuzzy TOPSIS, and compare them with `scores.py`. Check the year weights, the 0.0001 floor, and that each company uses its own experts.
2. **Inputs.** Companies that fail a gate never appear. Terminated pairs are never matched from their end year onward. The same seed gives the same inputs.
3. **API.** Test every matching endpoint with valid, invalid and missing data, and check status codes and messages.
4. **History.** Solved and failed runs are both saved with their data. Notes, export, a damaged file and an unknown run ID all behave correctly. Tests must use a temporary folder and never touch `app/data/matching_runs`.
5. **Gurobi failures.** Cover a missing package, a missing or size-limited license, and a time limit. A matching stopped by the time limit must never be reported as proven optimal.
6. **End to end.** Generate the default data, solve every industry and year that the app allows, and verify each result with the independent checker. Industries refused for too few companies must give a clear message.

## Part C: scale and sensitivity

Mark these tests `slow` so that the normal run stays quick.

1. **Scale:** if the license is full, solve markets of 20×40, 40×80 and 60×120 and record the time, model size and optimality gap. Otherwise, skip the ones that exceed the limit and say so.
2. **Sensitivity:** on the default data, vary ω from 0 to 1 in steps of 0.1, capacities from 1 to 5, the share of terminated pairs (0, 5, 10, 20%) and the three ranking methods. Record Z, the number of pairs, average partner rank, unmatched companies, and the percentage of pairs that stay the same. This is a report, not a pass or fail test.

## Rules

- Do not change the model or app code to make a test pass. If a test shows a bug, keep the test, give me the smallest example that reproduces it, and ask before fixing it.
- Never weaken or skip a test to hide a failure.
- Do not modify the Excel fixtures in `tests/`, the existing random stream IDs, or `Config!$B$2`.
- Use `app/core/gurobi_runtime.py` for every Gurobi model.
- Capacity 2 and the generated terminated pairs are assumptions. Do not describe them as real data.
- Use fixed seeds, and compare decimals with a stated tolerance.
- Do not push or merge until I approve.

## What to give me

1. New test files in `tests/`, separated into mathematical, functional and slow tests, with the commands to run each group.
2. `matching_test_report.md` with:
   - the machine, Gurobi version and license type
   - passed, failed and skipped counts, compared with the baseline
   - a table linking each of C1 to C6, the objective and both tie rules to the tests that cover it
   - the scale and sensitivity results
   - every bug found, with its smallest example
   - what the tests do not prove. They can show that the solver is correct, but not that the scores and capacities reflect real companies.
3. A short summary that says whether the model is mathematically correct, whether the software works, and what must be fixed before the defense on January 24.
