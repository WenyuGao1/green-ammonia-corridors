"""Screening-level green ammonia techno-economic cost model."""

from __future__ import annotations

import pandas as pd

from src.config import EngineeringAssumptions


def capital_recovery_factor(wacc: float, lifetime_years: int) -> float:
    """Convert upfront CAPEX into an equivalent annual payment factor."""

    if lifetime_years <= 0:
        raise ValueError("Project lifetime must be positive.")
    if abs(wacc) < 1e-12:
        return 1.0 / lifetime_years
    return wacc * (1.0 + wacc) ** lifetime_years / ((1.0 + wacc) ** lifetime_years - 1.0)


def electrolyser_capex_contribution_usd_per_kg_h2(
    assumptions: EngineeringAssumptions,
) -> float:
    """Financialized electrolyser CAPEX contribution in USD/kgH2.

    One kW of electrolyser capacity produces:
        capacity_factor * 8,760 kWh/year / kWh_per_kgH2

    Annualized CAPEX and fixed O&M are then divided by that annual hydrogen
    output. A small stack-replacement adder is kept as a screening-level
    simplification.
    """

    annual_h2_kg_per_kw = (
        assumptions.electrolyser_capacity_factor
        * 8760.0
        / assumptions.electrolyser_kwh_per_kg_h2
    )
    if annual_h2_kg_per_kw <= 0:
        raise ValueError("Electrolyser annual hydrogen output must be positive.")

    crf = capital_recovery_factor(
        assumptions.project_wacc,
        assumptions.project_lifetime_years,
    )
    annualized_capex_usd_per_kw_year = assumptions.electrolyser_capex_usd_per_kw * crf
    fixed_om_usd_per_kw_year = (
        assumptions.electrolyser_capex_usd_per_kw
        * assumptions.electrolyser_fixed_om_pct_capex_per_year
    )
    return (
        annualized_capex_usd_per_kw_year + fixed_om_usd_per_kw_year
    ) / annual_h2_kg_per_kw + assumptions.electrolyser_stack_replacement_usd_per_kg_h2


def calculate_costs(corridors: pd.DataFrame, assumptions: EngineeringAssumptions) -> pd.DataFrame:
    """Calculate LCOH, ammonia production cost, shipping cost, and delivered cost.

    Core units:
    - Renewable electricity price: USD/MWh
    - Electrolyser efficiency: kWh/kgH2
    - LCOH: USD/kgH2
    - Ammonia costs: USD/tNH3
    - 1 tonne NH3 contains 176.5 kg H2 equivalent
    """

    df = corridors.copy()

    df["electricity_cost_usd_per_kg_h2"] = (
        df["renewable_electricity_usd_per_mwh"]
        * assumptions.electrolyser_kwh_per_kg_h2
        / 1000.0
    )
    df["electrolyser_cost_usd_per_kg_h2"] = electrolyser_capex_contribution_usd_per_kg_h2(
        assumptions
    )
    df["water_and_om_usd_per_kg_h2"] = assumptions.water_and_om_usd_per_kg_h2

    df["lcoh_usd_per_kg_h2"] = (
        df["electricity_cost_usd_per_kg_h2"]
        + df["electrolyser_cost_usd_per_kg_h2"]
        + df["water_and_om_usd_per_kg_h2"]
    )

    df["h2_input_cost_usd_per_tonne_nh3"] = (
        df["lcoh_usd_per_kg_h2"] * assumptions.h2_kg_per_tonne_nh3
    )
    df["haber_bosch_cost_usd_per_tonne_nh3"] = (
        assumptions.haber_bosch_usd_per_tonne_nh3
    )
    df["storage_loading_cost_usd_per_tonne_nh3"] = (
        assumptions.ammonia_storage_loading_usd_per_tonne_nh3
    )
    df["production_cost_usd_per_tonne_nh3"] = (
        df["h2_input_cost_usd_per_tonne_nh3"]
        + df["haber_bosch_cost_usd_per_tonne_nh3"]
        + df["storage_loading_cost_usd_per_tonne_nh3"]
    )

    if "route_multiplier" not in df.columns:
        df["route_multiplier"] = 1.0

    # Prefer explicit representative sea-route distance when available. This
    # keeps Haversine as an auditable baseline, but prevents the model from
    # treating straight-line distance as the actual cost-driving logistics path.
    if "sea_distance_km" in df.columns:
        df["effective_shipping_distance_km"] = df["sea_distance_km"].where(
            df["sea_distance_km"].notna(),
            df["shipping_distance_km"] * df["route_multiplier"],
        )
    else:
        df["effective_shipping_distance_km"] = (
            df["shipping_distance_km"] * df["route_multiplier"]
        )
    df["shipping_cost_usd_per_tonne_nh3"] = (
        df["effective_shipping_distance_km"]
        / 1000.0
        * assumptions.shipping_usd_per_tonne_nh3_per_1000km
    )
    df["import_terminal_cost_usd_per_tonne_nh3"] = (
        assumptions.import_terminal_usd_per_tonne_nh3
    )

    df["delivered_cost_usd_per_tonne_nh3"] = (
        df["production_cost_usd_per_tonne_nh3"]
        + df["shipping_cost_usd_per_tonne_nh3"]
        + df["import_terminal_cost_usd_per_tonne_nh3"]
    )

    df["delivered_cost_usd_per_kg_h2_equivalent"] = (
        df["delivered_cost_usd_per_tonne_nh3"] / assumptions.h2_kg_per_tonne_nh3
    )
    df["delivered_h2_after_cracking_usd_per_kg_h2"] = (
        df["delivered_cost_usd_per_kg_h2_equivalent"]
        + assumptions.cracking_cost_usd_per_kg_h2
    )
    df["avoided_tco2_per_tonne_nh3"] = assumptions.conventional_nh3_tco2_per_tonne_nh3

    return df
