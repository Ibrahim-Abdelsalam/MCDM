#!/usr/bin/env python3
import sys
import importlib
from pathlib import Path
import numpy as np
import pandas as pd

REPO_ROOT = Path(".").resolve()
TREE_CCAD = REPO_ROOT / "scratch" / "repo_ccadcd2"
TREE_774C = REPO_ROOT / "scratch" / "repo_774c78a"

class CountingRNG:
    def __init__(self, rng):
        self.rng = rng
        self.draw_count = 0

    def integers(self, *args, **kwargs):
        res = self.rng.integers(*args, **kwargs)
        self.draw_count += int(np.size(res))
        return res

    def normal(self, *args, **kwargs):
        res = self.rng.normal(*args, **kwargs)
        self.draw_count += int(np.size(res))
        return res

    def choice(self, *args, **kwargs):
        res = self.rng.choice(*args, **kwargs)
        self.draw_count += int(np.size(res))
        return res

    def __getattr__(self, name):
        return getattr(self.rng, name)


def run_worktree_trace(tree_path: Path, label: str):
    print("=" * 80)
    print(f"WORKTREE TRACE: {label} ({tree_path.name})")
    print("=" * 80)

    # Clean modules
    for mod in list(sys.modules.keys()):
        if mod.startswith("app"):
            del sys.modules[mod]

    sys.path.insert(0, str(tree_path))

    from app.core.synthetic import config
    from app.core.synthetic.ahp_generator import AHPGenerator

    import inspect
    metrics_code = inspect.getsource(AHPGenerator._compute_ahp_metrics)
    is_clipped = "max(0.0," in metrics_code
    print(f"Commit: {label}")
    print(f"CI/CR clipping in _compute_ahp_metrics: {is_clipped}")
    
    # Check eig(ones((9, 9)))
    eig_ones_val = np.linalg.eig(np.ones((9, 9)))[0].real.max()
    print(f"repr(np.linalg.eig(np.ones((9, 9)))[0].real.max()): {repr(eig_ones_val)}")
    print(f"Difference from 9.0: {repr(eig_ones_val - 9.0)}")

    gen = AHPGenerator(seed=42)
    c_rng = CountingRNG(gen.rng)
    gen.rng = c_rng

    intercepted = {}

    orig_generate_pairwise = gen._generate_pairwise_matrix

    def traced_generate_pairwise(priority_vector, target_cr_min, target_cr_max):
        cur_target = getattr(gen, "_current_target", None)
        log_this = cur_target in [("EXP-00053", 2023), ("EXP-00057", 2023)]

        n = len(priority_vector)
        base_matrix = np.outer(priority_vector, 1.0 / priority_vector)
        noise_std = 0.1 + (target_cr_max * 1.5)

        iter_records = []
        best_matrix_tfn = None
        best_matrix_defuzz = None

        for iteration in range(config.MAX_REPAIR_ITERATIONS):
            # Consumes n*n = 81 draws
            noise = np.exp(gen.rng.normal(0, noise_std, size=(n, n)))
            draws_so_far = c_rng.draw_count

            matrix_tfn = [[(1.0, 1.0, 1.0) for _ in range(n)] for _ in range(n)]
            matrix_defuzz = np.zeros((n, n))

            for i in range(n):
                matrix_defuzz[i, i] = 1.0
                for j in range(i + 1, n):
                    l, m, u = gen._to_tfn(base_matrix[i, j] * noise[i, j])
                    matrix_tfn[i][j] = (l, m, u)
                    matrix_tfn[j][i] = (1.0 / u, 1.0 / m, 1.0 / l)
                    matrix_defuzz[i, j] = (l + 2 * m + u) / 4.0
                    matrix_defuzz[j, i] = (1.0 / u + 2.0 / m + 1.0 / l) / 4.0

            w, l_max, ci, cr = gen._compute_ahp_metrics(matrix_defuzz)

            unique_m = sorted(list(set(matrix_tfn[i][j][1] for i in range(n) for j in range(i + 1, n))))
            is_all_ones = (unique_m == [1.0])

            in_band = bool(target_cr_min <= cr <= target_cr_max)

            rec = {
                "iteration": iteration,
                "draws_consumed_so_far": draws_so_far,
                "noise_std": noise_std,
                "unique_m": unique_m,
                "is_all_ones": is_all_ones,
                "lambda_max": l_max,
                "ci": ci,
                "cr": cr,
                "target_band": (target_cr_min, target_cr_max),
                "accepted": in_band,
            }
            iter_records.append(rec)

            if in_band:
                best_matrix_tfn = matrix_tfn
                best_matrix_defuzz = matrix_defuzz
                break

            if cr < target_cr_min:
                noise_std += 0.05
            elif cr > target_cr_max:
                noise_std = max(0.01, noise_std - 0.05)

        if log_this:
            intercepted[cur_target] = iter_records

        if best_matrix_tfn is None:
            matrix_tfn = [[(1.0, 1.0, 1.0) for _ in range(n)] for _ in range(n)]
            matrix_defuzz = np.zeros((n, n))
            for i in range(n):
                matrix_defuzz[i, i] = 1.0
                for j in range(i + 1, n):
                    l, m, u = gen._to_tfn(base_matrix[i, j])
                    matrix_tfn[i][j] = (l, m, u)
                    matrix_tfn[j][i] = (1.0 / u, 1.0 / m, 1.0 / l)
                    matrix_defuzz[i, j] = (l + 2 * m + u) / 4.0
                    matrix_defuzz[j, i] = (1.0 / u + 2.0 / m + 1.0 / l) / 4.0
            _, _, _, cr = gen._compute_ahp_metrics(matrix_defuzz)
            best_matrix_tfn = matrix_tfn
            best_matrix_defuzz = matrix_defuzz

        return {
            "matrix_tfn": best_matrix_tfn,
            "matrix_defuzz": best_matrix_defuzz,
            "original_cr": iter_records[0]["cr"],
            "final_cr": cr,
            "repaired": len(iter_records) > 1,
            "repair_iterations": len(iter_records) - 1,
        }

    gen._generate_pairwise_matrix = traced_generate_pairwise

    # Run generate_slim with tracking
    experts_df = gen.generate_experts()
    eval_years = list(range(config.DEFAULT_YEAR_START, 2024)) # 2018-2023

    # Instrument generate_slim loop
    # We will subclass or run the exact loop logic from generate_slim
    # To be 100% faithful to the commit's generate_slim implementation,
    # let's call gen.generate_slim(years=eval_years, experts_df=experts_df)
    # but hook _current_target during the loop!
    # In generate_slim:
    #   for year in eval_years:
    #       for _, expert in experts_df.iterrows():
    #           ...
    #           self._generate_pairwise_matrix(...)
    # We can detect the expert/year by inspecting the call stack or patching iterrows!
    
    orig_iterrows = experts_df.iterrows
    current_year_box = [eval_years[0]]

    # Let's patch _generate_pairwise_matrix to deduce expert_id from count
    call_idx = [0]
    expert_list = []
    for y in eval_years:
        for _, exp in experts_df.iterrows():
            expert_list.append((exp["expert_id"], y))

    def hooked_pairwise(priority_vector, target_cr_min, target_cr_max):
        idx = call_idx[0]
        call_idx[0] += 1
        gen._current_target = expert_list[idx]
        return traced_generate_pairwise(priority_vector, target_cr_min, target_cr_max)

    gen._generate_pairwise_matrix = hooked_pairwise

    pack = gen.generate_slim(years=eval_years, experts_df=experts_df)

    # Print trace for EXP-00053 / 2023 and EXP-00057 / 2023
    for target in [("EXP-00053", 2023), ("EXP-00057", 2023)]:
        exp_id, yr = target
        records = intercepted.get(target, [])
        print(f"\n--- Trace for {exp_id} / {yr} ---")
        print(f"Total iterations recorded: {len(records)}")
        for r in records:
            print(f"  Iteration {r['iteration']}:")
            print(f"    Candidate matrix summary: unique comp_vals = {r['unique_m']}, is_all_ones = {r['is_all_ones']}")
            print(f"    Noise std:                {r['noise_std']}")
            print(f"    lambda_max:               {repr(r['lambda_max'])}")
            print(f"    CI:                       {repr(r['ci'])}")
            print(f"    CR:                       {repr(r['cr'])}")
            print(f"    Target band:              {r['target_band']}")
            print(f"    Status:                   {'ACCEPTED' if r['accepted'] else 'REJECTED'}")
            print(f"    RNG draws consumed so far:{r['draws_consumed_so_far']}")

    # Check total all-ones matrices across all 420
    df_pw = pack["AHP_Pairwise"]
    pw_groups = df_pw.groupby(["expert_id", "year"])
    all_ones_in_pack = []
    for (e_id, y), grp in pw_groups:
        if (grp["comparison_value"] == 1.0).all():
            all_ones_in_pack.append(f"{e_id} / {y}")

    print(f"\nTotal all-ones matrices in {label} generated dataset: {len(all_ones_in_pack)}")
    print(f"All-ones matrix IDs: {all_ones_in_pack}")

    sys.path.remove(str(tree_path))
    return pack, intercepted


if __name__ == "__main__":
    pack_ccad, trace_ccad = run_worktree_trace(TREE_CCAD, "ccadcd2 (AHP-data-Generator-Validation)")
    pack_774c, trace_774c = run_worktree_trace(TREE_774C, "774c78a (ahp-validation-fixes)")
