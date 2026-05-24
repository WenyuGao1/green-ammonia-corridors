"""Benchmark comparisons for ammonia commodity competitiveness.

The corridor model calculates delivered green ammonia. This module adds the
missing market-context layer: how that delivered cost compares with conventional
grey ammonia, blue ammonia, and carbon-adjusted grey ammonia in the destination
market. The result is not a price forecast; it is an auditable parity screen.
"""

from __future__ import annotations

import pandas as pd

from src.config import EngineeringAssumptions
from src.utils import clip_0_100, inverse_linear_score


def _merge_by_importer(
    corridors: pd.DataFrame,
    benchmarks: pd.DataFrame,
    prefix: str,
) -> pd.DataFrame:
    """Merge benchmark rows by `corridors.importer` -> `benchmarks.market_key`."""

    if benchmarks.empty:
        return corridors.copy()
    renamed = benchmarks.add_prefix(prefix)
    return corridors.merge(
        renamed,
        left_on="importer",
        right_on=f"{prefix}market_key",
        how="left",
    )


def apply_conventional_ammonia_benchmarks(
    corridors: pd.DataFrame,
    conventional_benchmarks: pd.DataFrame,
    assumptions: EngineeringAssumptions,
) -> pd.DataFrame:
    """Attach conventional ammonia benchmarks and calculate green premiums."""

    df = _merge_by_importer(corridors, conventional_benchmarks, "conv_")

    # If a future corridor lacks a benchmark row, fall back to conservative
    # generic values so the dashboard still renders and the missing-data issue
    # remains visible through blank source fields.
    fallback_series = pd.Series(index=df.index, dtype=float)
    df["conv_grey_nh3_delivered_usd_per_tonne"] = pd.to_numeric(
        df.get("conv_grey_nh3_delivered_usd_per_tonne", fallback_series),
        errors="coerce",
    ).fillna(430.0)
    df["conv_blue_nh3_delivered_usd_per_tonne"] = pd.to_numeric(
        df.get("conv_blue_nh3_delivered_usd_per_tonne", fallback_series),
        errors="coerce",
    ).fillna(610.0)
    df["conv_grey_nh3_carbon_intensity_tco2_per_tonne"] = pd.to_numeric(
        df.get("conv_grey_nh3_carbon_intensity_tco2_per_tonne", fallback_series),
        errors="coerce",
    ).fillna(assumptions.conventional_nh3_tco2_per_tonne_nh3)

    # Prefer a market-specific carbon-price proxy from the power benchmark once
    # that table has been joined; otherwise use the global default assumption.
    carbon_price = pd.to_numeric(
        df.get("power_carbon_price_usd_per_tco2", fallback_series),
        errors="coerce",
    ).fillna(assumptions.default_carbon_price_usd_per_tco2)
    df["carbon_price_usd_per_tco2"] = carbon_price

    df["carbon_adjusted_grey_nh3_cost_usd_per_tonne"] = (
        df["conv_grey_nh3_delivered_usd_per_tonne"]
        + carbon_price * df["conv_grey_nh3_carbon_intensity_tco2_per_tonne"]
    )
    df["green_premium_vs_grey_usd_per_tonne"] = (
        df["delivered_cost_usd_per_tonne_nh3"]
        - df["conv_grey_nh3_delivered_usd_per_tonne"]
    )
    df["green_premium_vs_carbon_adjusted_grey_usd_per_tonne"] = (
        df["delivered_cost_usd_per_tonne_nh3"]
        - df["carbon_adjusted_grey_nh3_cost_usd_per_tonne"]
    )
    df["green_premium_vs_blue_usd_per_tonne"] = (
        df["delivered_cost_usd_per_tonne_nh3"]
        - df["conv_blue_nh3_delivered_usd_per_tonne"]
    )
    avoided = df["conv_grey_nh3_carbon_intensity_tco2_per_tonne"].clip(lower=0.01)
    df["carbon_price_required_for_grey_parity_usd_per_tco2"] = (
        df["green_premium_vs_grey_usd_per_tonne"] / avoided
    ).clip(lower=0.0)

    df["commodity_competitiveness_score"] = df[
        "green_premium_vs_carbon_adjusted_grey_usd_per_tonne"
    ].apply(
        lambda value: inverse_linear_score(
            value,
            assumptions.green_premium_score_best_usd_per_tonne_nh3,
            assumptions.green_premium_score_worst_usd_per_tonne_nh3,
        )
    )
    df["commodity_competitiveness_score"] = df["commodity_competitiveness_score"].apply(clip_0_100)
    return df


def benchmark_source_notes(
    conventional_benchmarks: pd.DataFrame,
    power_benchmarks: pd.DataFrame,
) -> list[str]:
    """Summarize unique benchmark sources for dashboard source disclosure."""

    notes: list[str] = []
    for label, frame in (
        ("Conventional ammonia benchmark", conventional_benchmarks),
        ("Import-market power benchmark", power_benchmarks),
    ):
        if frame.empty:
            notes.append(f"{label}: unavailable; generic fallback values were used.")
            continue
        source_rows = (
            frame[["source_name", "source_url", "source_note", "data_quality"]]
            .drop_duplicates()
            .to_dict("records")
        )
        for row in source_rows:
            notes.append(
                f"{label}: {row['source_name']} ({row['data_quality']}) - "
                f"{row['source_note']} Source: {row['source_url']}"
            )
    return notes
