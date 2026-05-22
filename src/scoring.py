"""Corridor feasibility scoring model."""

from __future__ import annotations

import pandas as pd

from src.config import EngineeringAssumptions, ScoreWeights
from src.utils import clip_0_100, inverse_linear_score


def feasibility_band(score: float) -> str:
    """Convert the numeric composite score into a readable screening label."""

    if score >= 80:
        return "High"
    if score >= 65:
        return "Competitive"
    if score >= 50:
        return "Watchlist"
    return "Early-stage"


def calculate_feasibility_scores(
    corridors: pd.DataFrame,
    assumptions: EngineeringAssumptions,
    weights: ScoreWeights,
) -> pd.DataFrame:
    """Calculate a transparent 0-100 corridor feasibility score.

    The score deliberately combines modeled economics with structured screening
    assumptions. It is useful for relative corridor comparison, not as a
    substitute for project-specific engineering diligence.
    """

    df = corridors.copy()

    # Delivered cost and distance are "lower is better" metrics, so the inverse
    # score helper maps them onto the same 0-100 direction as readiness scores.
    df["delivered_cost_score"] = df["delivered_cost_usd_per_tonne_nh3"].apply(
        lambda value: inverse_linear_score(
            value,
            assumptions.delivered_cost_score_best_usd_per_tonne_nh3,
            assumptions.delivered_cost_score_worst_usd_per_tonne_nh3,
        )
    )
    distance_column = (
        "effective_shipping_distance_km"
        if "effective_shipping_distance_km" in df.columns
        else "shipping_distance_km"
    )
    df["distance_score"] = df[distance_column].apply(
        lambda value: inverse_linear_score(
            value,
            assumptions.distance_score_best_km,
            assumptions.distance_score_worst_km,
        )
    )
    df["water_availability_score"] = df["water_stress_penalty"].apply(
        lambda penalty: clip_0_100(100.0 - float(penalty))
    )

    # Curated scores may later come from wider datasets. Clip them at the
    # scoring boundary so an upstream typo cannot distort a weighted score.
    for column in [
        "renewable_resource_score",
        "port_readiness_score",
        "demand_market_score",
        "policy_infrastructure_score",
    ]:
        df[column] = df[column].apply(clip_0_100)

    weight_map = weights.as_dict()
    total_weight = sum(weight_map.values())
    if abs(total_weight - 1.0) > 1e-9:
        raise ValueError(f"Score weights must sum to 1.0, got {total_weight:.4f}")

    # The composite score is the dashboard ranking metric. The three sub-scores
    # below keep the result explainable by separating economics, implementation
    # readiness, and strategic market/resource fit.
    df["feasibility_score"] = sum(
        df[column] * weight for column, weight in weight_map.items()
    )
    df["feasibility_score"] = df["feasibility_score"].round(1)
    df["economic_score"] = (
        0.70 * df["delivered_cost_score"] + 0.30 * df["distance_score"]
    ).round(1)
    df["readiness_score"] = (
        0.40 * df["port_readiness_score"]
        + 0.35 * df["policy_infrastructure_score"]
        + 0.25 * df["water_availability_score"]
    ).round(1)
    df["strategic_score"] = (
        0.55 * df["demand_market_score"]
        + 0.45 * df["renewable_resource_score"]
    ).round(1)
    df["feasibility_band"] = df["feasibility_score"].apply(feasibility_band)

    return df
