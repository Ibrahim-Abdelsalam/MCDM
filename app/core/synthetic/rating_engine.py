"""
Rating and Temporal Engine.

Generates multi-year, seasonal criterion scores based on latent factors,
incorporating persistence, drift, shocks, and seasonal patterns.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


class RatingEngine:
    """Generates time-series criterion ratings and qualification gates."""

    def __init__(self, seed: int = config.DEFAULT_SEED):
        self.rng = np.random.default_rng(seed)
        self.yoy_capped = 0

    def _get_base_score(self, entity: dict, criterion: str, entity_type: str) -> float:
        """Calculate the latent-driven base score for a criterion."""
        industry = entity["industry"]
        industry_profile = config.INDUSTRY_PROFILES[industry]

        # Determine latent factor contribution
        contribution = 0.0
        factors_map = config.SUPPLIER_LATENT_FACTORS if entity_type == "supplier" else config.BUYER_LATENT_FACTORS

        for factor_name, loadings in factors_map.items():
            if criterion in loadings:
                loading = loadings[criterion]
                factor_val = entity.get(factor_name, 0.0)
                contribution += loading * factor_val

        # Get industry tendencies
        tendencies = industry_profile[f"{entity_type}_weight_tendencies"].get(criterion, (5.5, 1.0))
        base_mean, _ = tendencies

        # Apply industry score adjustments
        adjustment = industry_profile.get("score_adjustments", {}).get(criterion, 0.0)

        # Check criterion type (invert contribution for cost so high capability = low cost)
        criteria_list = config.SUPPLIER_CRITERIA if entity_type == "supplier" else config.BUYER_CRITERIA
        crit_def = next(c for c in criteria_list if c["name"] == criterion)

        if crit_def["type"] == "cost":
            contribution = -contribution

        raw_base = base_mean + (contribution * 1.5) + adjustment
        return np.clip(raw_base, config.SCORE_MIN, config.SCORE_MAX)

    def generate(
        self,
        entities_df: pd.DataFrame,
        entity_type: str,
        start_year: int = config.DEFAULT_YEAR_START,
        end_year: int = config.DEFAULT_YEAR_END,
        granularity: str = config.GRANULARITY,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """
        Generate criterion ratings for entities over time.

        Returns:
            ratings_df: DataFrame of ratings (granular, before yearly aggregation).
            events_df: DataFrame of shock events (Events_Log schema).
        """
        criteria_list = config.SUPPLIER_CRITERIA if entity_type == "supplier" else config.BUYER_CRITERIA
        criteria_names = [c["name"] for c in criteria_list]
        crit_types = {c["name"]: c["type"] for c in criteria_list}
        event_criteria = (
            config.SUPPLIER_EVENT_CRITERIA if entity_type == "supplier" else config.BUYER_EVENT_CRITERIA
        )

        ratings = []
        events = []

        periods = [1]
        if granularity == "quarterly":
            periods = [1, 2, 3, 4]
        elif granularity == "monthly":
            periods = list(range(1, 13))

        for _, entity in entities_df.iterrows():
            entity_id = entity["entity_id"]
            industry = entity["industry"]
            industry_profile = config.INDUSTRY_PROFILES[industry]
            peak_quarters = industry_profile.get("seasonal_peak_quarters", [])
            seasonal_pattern_key = config.get_seasonal_pattern(peak_quarters)
            seasonal_mults = config.SEASONAL_PATTERNS[seasonal_pattern_key]
            seasonal_amp = industry_profile.get("seasonal_amplitude", 0.0)

            # Base values per criterion
            base_scores = {c: self._get_base_score(entity, c, entity_type) for c in criteria_names}
            current_scores = base_scores.copy()

            ent_start = max(start_year, int(entity["creation_year"]))
            deact = entity.get("deactivation_year")
            ent_end = end_year if pd.isna(deact) or deact is None else int(deact)

            for year in range(ent_start, ent_end + 1):
                scenario_id = f"SCN-{year}-{industry[:3].upper()}"

                # Shocks: each criterion's shock_prob triggers an event; the event type is
                # drawn first and the affected criterion only from that type's criteria.
                raw_shifts = dict.fromkeys(criteria_names, 0.0)
                for crit in criteria_names:
                    if self.rng.random() >= config.TEMPORAL_PARAMS[crit]["shock_prob"]:
                        continue
                    event_type = str(self.rng.choice(config.SHOCK_EVENT_TYPES))
                    affected = str(self.rng.choice(event_criteria[event_type]))
                    s_min, s_max = config.TEMPORAL_PARAMS[affected]["shock_mag"]
                    shock_val = self.rng.uniform(s_min, s_max)

                    # impact_magnitude = effect on PERFORMANCE: harmful <= 0, beneficial >= 0;
                    # merger_acquisition / management_change keep their random sign
                    if event_type in config.HARM_EVENTS:
                        shock_val = -abs(shock_val)
                    elif event_type in config.BENE_EVENTS:
                        shock_val = abs(shock_val)
                    impact = round(float(shock_val), 2) + 0.0  # + 0.0 turns -0.0 into 0.0

                    # Better performance on a cost criterion means a LOWER raw value
                    raw_shift = (-impact if crit_types[affected] == "cost" else impact) + 0.0
                    raw_shifts[affected] += raw_shift
                    events.append({
                        "entity_id": entity_id,
                        "year": year,
                        "event_type": event_type,
                        "impact_magnitude": impact,
                        "affected_criterion": affected,
                        "raw_value_shift": raw_shift,
                        "impact_magnitude_original": impact,
                    })

                # Advance annual state
                for crit in criteria_names:
                    params = config.TEMPORAL_PARAMS[crit]
                    persistence = params["persistence"]
                    drift_std = params["drift_std"] * industry_profile.get("risk_volatility", 1.0)

                    # Mean-reverting random walk plus this year's event shifts
                    val_next = (current_scores[crit] * persistence) + (base_scores[crit] * (1 - persistence))
                    val_next += self.rng.normal(0, drift_std)
                    val_next += raw_shifts[crit]
                    current_scores[crit] = np.clip(val_next, config.SCORE_MIN, config.SCORE_MAX)

                # Generate periods
                for p in periods:
                    for crit in criteria_names:
                        val = current_scores[crit]

                        # Apply seasonality if applicable
                        if crit in config.SEASONAL_CRITERIA[entity_type] and granularity == "quarterly":
                            val += (seasonal_mults[p-1] * seasonal_amp * 10)

                        # Small period noise
                        val += self.rng.normal(0, 0.15)
                        val = np.clip(val, config.SCORE_MIN, config.SCORE_MAX)

                        ratings.append({
                            "entity_id": entity_id,
                            "year": year,
                            "period": p,
                            "criterion": crit,
                            "raw_value": val,
                            "rating_scale": f"{config.SCORE_MIN}-{config.SCORE_MAX}",
                            "data_source": self.rng.choice(config.DATA_SOURCES),
                            "scenario_id": scenario_id,
                        })

        ratings_df = pd.DataFrame(ratings)
        events_df = pd.DataFrame(events, columns=[
            "entity_id", "year", "event_type", "impact_magnitude", "affected_criterion",
            "raw_value_shift", "impact_magnitude_original",
        ])
        return ratings_df, events_df

    def aggregate_yearly(self, ratings_df: pd.DataFrame, entity_type: str) -> pd.DataFrame:
        """
        Aggregates sub-annual ratings into the yearly rating sheet (9 rows per entity-year)
        and derives every dependent column from the final yearly raw_value:
        year-over-year cap, normalized_rating, gate_status and is_qualified.
        """
        columns = [
            "entity_id", "year", "criterion", "rating_scale", "scenario_id", "raw_value",
            "normalized_rating", "gate_status", "data_source", "is_qualified",
        ]
        if ratings_df.empty:
            return pd.DataFrame(columns=columns)

        criteria_list = config.SUPPLIER_CRITERIA if entity_type == "supplier" else config.BUYER_CRITERIA
        crit_types = {c["name"]: c["type"] for c in criteria_list}
        gates = config.SUPPLIER_GATES if entity_type == "supplier" else config.BUYER_GATES
        gated = {g["linked_criterion"] for g in gates}

        group_cols = ["entity_id", "year", "criterion", "rating_scale", "scenario_id"]

        # Mode function for categorical columns
        def get_mode(x):
            modes = x.dropna().mode()
            return modes.iloc[0] if not modes.empty else None

        yearly_df = ratings_df.groupby(group_cols, dropna=False).agg(
            raw_value=("raw_value", "mean"),
            data_source=("data_source", get_mode),
        ).reset_index()
        yearly_df["raw_value"] = yearly_df["raw_value"].round(2)

        # Year-over-year change capped at MAX_YOY_RATING_CHANGE points
        cap = config.MAX_YOY_RATING_CHANGE
        yearly_df = yearly_df.sort_values(["entity_id", "criterion", "year"]).reset_index(drop=True)
        raw = yearly_df["raw_value"].to_numpy(dtype=float)
        same_series = (
            (yearly_df["entity_id"] == yearly_df["entity_id"].shift())
            & (yearly_df["criterion"] == yearly_df["criterion"].shift())
        ).to_numpy()
        for k in range(1, len(raw)):
            if same_series[k] and abs(raw[k] - raw[k - 1]) > cap:
                raw[k] = round(raw[k - 1] + np.sign(raw[k] - raw[k - 1]) * cap, 2)
                self.yoy_capped += 1
        yearly_df["raw_value"] = raw

        span = config.SCORE_MAX - config.SCORE_MIN
        is_cost = yearly_df["criterion"].map(crit_types).eq("cost")
        yearly_df["normalized_rating"] = np.where(
            is_cost,
            (config.SCORE_MAX - yearly_df["raw_value"]) / span,
            (yearly_df["raw_value"] - config.SCORE_MIN) / span,
        ).round(4)

        # Gate fails exactly when raw < 4.0; blank for non-gated criteria
        is_gated = yearly_df["criterion"].isin(gated)
        fails = is_gated & (yearly_df["raw_value"] < config.GATE_PASS_THRESHOLD)
        yearly_df["gate_status"] = np.where(fails, "fail", np.where(is_gated, "pass", None))

        # An entity-year is qualified only if none of its gated criteria fails
        any_fail = fails.groupby([yearly_df["entity_id"], yearly_df["year"]]).transform("any")
        yearly_df["is_qualified"] = ~any_fail

        return yearly_df.sort_values(["entity_id", "year", "criterion"])[columns].reset_index(drop=True)
