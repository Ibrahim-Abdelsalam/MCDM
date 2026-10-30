"""
AHP Generator.

Generates the expert panel, Decision-Maker Direct Weights, crisp Saaty AHP pairwise
matrices, and the principal-eigenvector weights / consistency metrics with step-wise
repair. All metrics are computed from exactly the matrix written to AHP_Pairwise.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

# Starting log-noise std per target band (multiplied by the expert's judgment_noise)
BAND_START_SIGMA: dict[str, float] = {
    "highly_consistent":       0.15,
    "acceptable":              0.45,
    "moderately_inconsistent": 0.80,
    "strongly_inconsistent":   1.20,
}

# Saaty levels: L in -8..8 maps to the value L+1 (L >= 0) or 1/(1-L) (L < 0)
MAX_LEVEL = 8


def level_to_value(level: int) -> float:
    """Stored value of a Saaty level; values below 1 are rounded to 4 decimals."""
    if level >= 0:
        return float(level + 1)
    return round(1.0 / (1 - level), 4)


def snap_to_level(ratio: float) -> int:
    """Snap a positive ratio to the Saaty scale: k = clip(round(v), 1, 9)."""
    if ratio >= 1.0:
        return int(np.clip(round(ratio), 1, 9)) - 1
    return -(int(np.clip(round(1.0 / ratio), 1, 9)) - 1)


def cr_band(cr: float) -> str:
    """Consistency band of a (rounded) CR value."""
    for band, (_, hi) in config.CR_BANDS.items():
        if cr <= hi:
            return band
    return "strongly_inconsistent"


class AHPGenerator:
    """Generates synthetic expert judgments for MCDM scenarios."""

    def __init__(self, seed: int = config.DEFAULT_SEED):
        self.rng = np.random.default_rng(seed)

    def _to_tfn(self, val: float) -> tuple[float, float, float]:
        """Projects a continuous ratio to the TFN linguistic scale."""
        if val >= 1.0:
            k = int(np.clip(round(val), 1, 9))
            if k == 1:
                return (1.0, 1.0, 1.0)
            else:
                return (float(max(1, k - 1)), float(k), float(min(9, k + 1)))
        else:
            inv_val = 1.0 / val
            k = int(np.clip(round(inv_val), 1, 9))
            if k == 1:
                return (1.0, 1.0, 1.0)
            else:
                l = max(1, k - 1)
                u = min(9, k + 1)
                return (1.0 / float(u), 1.0 / float(k), 1.0 / float(l))

    def _compute_ahp_metrics(self, matrix: np.ndarray) -> tuple[np.ndarray, float, float, float]:
        """
        Calculates principal eigenvector, lambda_max, CI, and CR.
        Note on AHP Methods:
        - Consistency metrics (lambda_max, CI, CR) and reference weights generated here are computed strictly via the Principal Eigenvector method (np.linalg.eig).
        - Downstream platform alternative scoring in AHPSolver.solve() uses criteria weights derived via AHPSolver.derive_weights(): if crisp pairwise comparisons are input, crisp Geometric Mean (logarithmic least squares); if fuzzy TFN comparisons are input, Buckley's Fuzzy Geometric Mean with defuzzification. These weights then feed a weighted sum over min-max normalized performance ratings.
        """
        n = matrix.shape[0]

        # Perron-Frobenius theorem guarantees unique positive principal eigenvector
        eigenvalues, eigenvectors = np.linalg.eig(matrix)
        max_idx = np.argmax(np.real(eigenvalues))
        lambda_max = np.real(eigenvalues[max_idx])
        w = np.real(eigenvectors[:, max_idx])

        # Normalize
        if np.sum(w) < 0:
            w = -w
        w = w / np.sum(w)

        # Consistency Index and Ratio
        ci = max(0.0, float((lambda_max - n) / (n - 1)))
        ri = config.SAATY_RI.get(n, 1.45)
        cr = max(0.0, float(ci / ri)) if ri > 0 else 0.0

        return w, lambda_max, ci, cr

    @staticmethod
    def _stored_matrix(levels: np.ndarray) -> np.ndarray:
        """Full matrix exactly as written to AHP_Pairwise (upper levels, reciprocal lower)."""
        n = levels.shape[0]
        matrix = np.ones((n, n), dtype=float)
        for i in range(n):
            for j in range(i + 1, n):
                matrix[i, j] = level_to_value(int(levels[i, j]))
                matrix[j, i] = level_to_value(-int(levels[i, j]))
        return matrix

    def _rounded_cr(self, levels: np.ndarray) -> float:
        return round(self._compute_ahp_metrics(self._stored_matrix(levels))[3], 4)

    def _initial_levels(
        self, priorities: np.ndarray, judgment_noise: float, target_band: str
    ) -> tuple[np.ndarray, float]:
        """
        Draw a crisp Saaty matrix aimed at the target CR band: log-normal noise on the
        priority ratios (std scaled by the expert's judgment_noise), snapped to 1-9.
        The noise std is adapted between attempts; the first matrix in the band is
        returned, otherwise the closest one.
        """
        n = len(priorities)
        log_ratio = np.log(priorities)[:, None] - np.log(priorities)[None, :]
        lo, hi = config.CR_BANDS[target_band]
        sigma = BAND_START_SIGMA[target_band] * judgment_noise
        best: tuple[float, np.ndarray, float] | None = None

        for _ in range(config.MAX_BAND_ATTEMPTS):
            noise = self.rng.normal(0.0, sigma, size=(n, n))
            levels = np.zeros((n, n), dtype=int)
            for i in range(n):
                for j in range(i + 1, n):
                    levels[i, j] = snap_to_level(float(np.exp(log_ratio[i, j] + noise[i, j])))
            cr = self._rounded_cr(levels)
            if cr_band(cr) == target_band:
                return levels, cr
            gap = lo - cr if cr <= lo else cr - hi
            if best is None or gap < best[0]:
                best = (gap, levels, cr)
            sigma = sigma * 1.2 if cr <= lo else sigma * 0.8

        return best[1], best[2]

    def _repair(self, levels: np.ndarray, cr: float) -> tuple[np.ndarray, float, int]:
        """
        Step-wise repair: while CR > 0.10, move the single most inconsistent comparison
        one Saaty step toward the value implied by the current priority vector.
        """
        levels = levels.copy()
        n = levels.shape[0]
        iterations = 0
        while cr > config.CR_THRESHOLD and iterations < config.MAX_REPAIR_ITERATIONS:
            matrix = self._stored_matrix(levels)
            w = self._compute_ahp_metrics(matrix)[0]
            best = None
            for i in range(n):
                for j in range(i + 1, n):
                    implied = np.log(w[i] / w[j])
                    current = np.log(matrix[i, j])
                    step = 1 if implied > current else -1
                    if abs(levels[i, j] + step) > MAX_LEVEL:
                        continue
                    err = abs(current - implied)
                    if best is None or err > best[0]:
                        best = (err, i, j, step)
            if best is None:
                break
            _, i, j, step = best
            levels[i, j] += step
            iterations += 1
            cr = self._rounded_cr(levels)
        return levels, cr, iterations

    def generate_experts(self) -> pd.DataFrame:
        """
        Generates a longitudinal panel of 70 domain experts across 7 industries
        and 2 entity evaluation perspectives with realistic years of experience
        and a per-expert judgment_noise level.
        """
        experts = []
        counter = 1
        noise_lo, noise_hi = config.JUDGMENT_NOISE_RANGE
        for ind in config.INDUSTRY_NAMES:
            for entity_type, org_type, roles in (
                ("supplier", "Buyer", config.SUPPLIER_EVAL_ROLE_NAMES),
                ("buyer", "Supplier", config.BUYER_EVAL_ROLE_NAMES),
            ):
                for role in roles:
                    exp_years = int(self.rng.integers(4, 26))
                    judgment_noise = round(float(self.rng.uniform(noise_lo, noise_hi)), 2)
                    experts.append({
                        "expert_id": f"EXP-{counter:05d}",
                        "industry": ind,
                        "organization_type": org_type,
                        "role": role,
                        "entity_type": entity_type,
                        "years_of_experience": exp_years,
                        "judgment_noise": judgment_noise,
                    })
                    counter += 1

        return pd.DataFrame(experts)

    def generate_panel(
        self,
        years: list[int] | None = None,
        experts_df: pd.DataFrame | None = None,
    ) -> dict[str, pd.DataFrame]:
        """
        Generates longitudinal expert evaluations:
        - Experts (7 cols)
        - Direct_Weights (11 cols)
        - AHP_Pairwise: full 9x9 matrices, 81 rows per expert-year (9 cols)
        - AHP_Weights with consistency and repair bookkeeping (19 cols)
        - Weights_Comparison: direct vs AHP agreement per expert-year (11 cols)
        """
        if experts_df is None:
            experts_df = self.generate_experts()

        eval_years = years or list(range(config.DEFAULT_YEAR_START, config.DEFAULT_YEAR_END + 1))
        bands = list(config.DEFAULT_CR_DISTRIBUTION.keys())
        band_probs = list(config.DEFAULT_CR_DISTRIBUTION.values())

        direct_weights = []
        ahp_pairwise = []
        ahp_weights = []
        comparisons = []

        for year in eval_years:
            for _, expert in experts_df.iterrows():
                expert_id = expert["expert_id"]
                industry = expert["industry"]
                org_type = expert["organization_type"]
                role = expert["role"]
                entity_type = expert["entity_type"]

                scenario_id = f"SCN-{year}-{industry[:3].upper()}"
                key = {
                    "expert_id": expert_id, "industry": industry, "role": role,
                    "entity_type": entity_type, "scenario_id": scenario_id, "year": year,
                }
                criteria_list = config.SUPPLIER_CRITERIA if entity_type == "supplier" else config.BUYER_CRITERIA
                criteria_names = [c["name"] for c in criteria_list]
                n = len(criteria_names)
                tendencies = config.INDUSTRY_PROFILES[industry][f"{entity_type}_weight_tendencies"]
                roles_dict = config.SUPPLIER_EVAL_ROLES if entity_type == "supplier" else config.BUYER_EVAL_ROLES
                role_biases = roles_dict[role]["weight_biases"]

                ideal_priorities = []
                raw_direct_scores = []
                for crit in criteria_names:
                    mean, std = tendencies[crit]
                    bias = role_biases.get(crit, 0.0)
                    true_score = self.rng.normal(mean + bias, std)
                    true_score = np.clip(true_score, 1.0, 10.0)
                    ideal_priorities.append(true_score)
                    raw_direct_scores.append(int(round(true_score)))

                sum_direct = sum(raw_direct_scores)
                direct_norm = np.array([d / sum_direct for d in raw_direct_scores])
                for i, crit in enumerate(criteria_names):
                    d_val = raw_direct_scores[i]
                    direct_weights.append({
                        "expert_id": expert_id,
                        "industry": industry,
                        "organization_type": org_type,
                        "role": role,
                        "entity_type": entity_type,
                        "scenario_id": scenario_id,
                        "year": year,
                        "criterion": crit,
                        "direct_weight": d_val,
                        "interpretation": config.get_weight_interpretation(d_val),
                        "normalized_weight": round(direct_norm[i], 4),
                    })

                # ── AHP matrix: aimed at a target band, repaired if CR > 0.10 ──
                target_band = str(self.rng.choice(bands, p=band_probs))
                levels, original_cr = self._initial_levels(
                    np.array(ideal_priorities), float(expert["judgment_noise"]), target_band
                )
                repaired = original_cr > config.CR_THRESHOLD
                levels, final_cr, repair_iterations = self._repair(levels, original_cr)

                matrix = self._stored_matrix(levels)
                w, l_max, ci, cr = self._compute_ahp_metrics(matrix)
                cr = round(cr, 4)
                status = "consistent" if cr <= config.CR_THRESHOLD else "inconsistent"

                for i in range(n):
                    for j in range(n):
                        ahp_pairwise.append({
                            **key,
                            "criterion_i": criteria_names[i],
                            "criterion_j": criteria_names[j],
                            "comparison_value": float(matrix[i, j]),
                        })

                w_round = np.round(w, 4)
                for i, crit in enumerate(criteria_names):
                    ahp_weights.append({
                        **key,
                        "criterion": crit,
                        "ahp_weight": float(w_round[i]),
                        "lambda_max": round(float(l_max), 4),
                        "CI": round(ci, 4),
                        "RI": config.SAATY_RI.get(n, 1.45),
                        "CR": cr,
                        "consistency_status": status,
                        "original_cr": original_cr,
                        "final_cr": final_cr,
                        "repaired": bool(repaired),
                        "repair_iterations": repair_iterations,
                        "target_band": target_band,
                        "final_band": cr_band(final_cr),
                    })

                comparisons.append({**key, **self._compare_weights(np.round(direct_norm, 4), w_round)})

        return {
            "Experts": experts_df,
            "Direct_Weights": pd.DataFrame(direct_weights),
            "AHP_Pairwise": pd.DataFrame(ahp_pairwise),
            "AHP_Weights": pd.DataFrame(ahp_weights),
            "Weights_Comparison": pd.DataFrame(comparisons),
        }

    @staticmethod
    def _compare_weights(direct: np.ndarray, ahp: np.ndarray) -> dict:
        """Agreement between direct (normalized) and AHP weights of one expert-year."""
        rd = pd.Series(direct).rank()
        ra = pd.Series(ahp).rank()
        # An all-ones matrix gives equal AHP weights: no ranking to agree with, rho = 0
        if rd.nunique() < 2 or ra.nunique() < 2:
            rho = 0.0
        else:
            rho = round(float(rd.corr(ra)), 3)
        diff = np.abs(direct - ahp)
        top_direct = set(np.argsort(-direct, kind="stable")[:3])
        top_ahp = set(np.argsort(-ahp, kind="stable")[:3])
        agreement = "high" if rho >= 0.80 else ("moderate" if rho >= 0.60 else "low")
        return {
            "spearman_rank_corr": rho,
            "mean_abs_weight_diff": round(float(diff.mean()), 4),
            "max_abs_weight_diff": round(float(diff.max()), 4),
            "top3_overlap": len(top_direct & top_ahp),
            "direct_vs_ahp_agreement": agreement,
        }
