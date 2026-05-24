"""End-use power competitiveness calculations for delivered ammonia.

This module asks whether imported green ammonia can credibly act as a renewable
energy carrier after delivery. It converts USD/tNH3 into USD/MWh of electricity
using a thermal-energy and power-plant efficiency assumption, then compares the
result with local wholesale, LNG-to-power, and clean-firm benchmarks.
"""

from __future__ import annotations

import pandas as pd

from src.config import EngineeringAssumptions
from src.utils import clip_0_100, inverse_linear_score


def apply_power_benchmarks(
    corridors: pd.DataFrame,
    power_benchmarks: pd.DataFrame,
) -> pd.DataFrame:
    """Attach destination-market power benchmarks by importer name."""

    df = corridors.copy()
    if power_benchmarks.empty:
        return df
    power = power_benchmarks.add_prefix("power_")
    return df.merge(
        power,
        left_on="importer",
        right_on="power_market_key",
        how="left",
    )


def calculate_ammonia_power_competitiveness(
    corridors: pd.DataFrame,
    assumptions: EngineeringAssumptions,
) -> pd.DataFrame:
    """Convert delivered NH3 cost into implied power cost and parity gaps."""

    df = corridors.copy()
    lhv = assumptions.nh3_lhv_mwh_per_tonne
    efficiency = assumptions.ammonia_power_generation_efficiency
    generation_adder = (
        assumptions.ammonia_power_variable_om_usd_per_mwh
        + assumptions.ammonia_power_nox_retrofit_adder_usd_per_mwh
    )

    for column, fallback in (
        ("power_wholesale_power_usd_per_mwh", 100.0),
        ("power_industrial_power_usd_per_mwh", 135.0),
        ("power_lng_power_benchmark_usd_per_mwh", 115.0),
        ("power_clean_firm_power_benchmark_usd_per_mwh", 165.0),
        ("power_carbon_price_usd_per_tco2", assumptions.default_carbon_price_usd_per_tco2),
    ):
        fallback_series = pd.Series(index=df.index, dtype=float)
        df[column] = pd.to_numeric(df.get(column, fallback_series), errors="coerce").fillna(fallback)

    mwh_e_per_tonne = max(lhv * efficiency, 0.01)
    df["nh3_lhv_mwh_per_tonne"] = lhv
    df["ammonia_power_efficiency"] = efficiency
    df["ammonia_power_mwh_e_per_tonne"] = mwh_e_per_tonne
    df["ammonia_power_generation_adder_usd_per_mwh"] = generation_adder
    df["ammonia_to_power_cost_usd_per_mwh"] = (
        df["delivered_cost_usd_per_tonne_nh3"] / mwh_e_per_tonne
        + generation_adder
    )
    df["power_gap_vs_clean_firm_usd_per_mwh"] = (
        df["ammonia_to_power_cost_usd_per_mwh"]
        - df["power_clean_firm_power_benchmark_usd_per_mwh"]
    )
    df["power_gap_vs_lng_usd_per_mwh"] = (
        df["ammonia_to_power_cost_usd_per_mwh"]
        - df["power_lng_power_benchmark_usd_per_mwh"]
    )
    df["break_even_delivered_nh3_for_power_parity_usd_per_tonne"] = (
        (
            df["power_clean_firm_power_benchmark_usd_per_mwh"]
            - generation_adder
        ).clip(lower=0.0)
        * mwh_e_per_tonne
    )
    df["power_competitiveness_score"] = df["power_gap_vs_clean_firm_usd_per_mwh"].apply(
        lambda value: inverse_linear_score(
            value,
            assumptions.power_gap_score_best_usd_per_mwh,
            assumptions.power_gap_score_worst_usd_per_mwh,
        )
    )
    df["power_competitiveness_score"] = df["power_competitiveness_score"].apply(clip_0_100)
    return df
