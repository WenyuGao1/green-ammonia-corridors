"""Break-even and end-use viability calculations.

The corridor score says whether a route is attractive relative to other routes.
This module asks a harder question: under the current benchmark assumptions,
what has to change before green ammonia can compete as a commodity or as an
energy carrier?
"""

from __future__ import annotations

import pandas as pd

from src.config import EngineeringAssumptions
from src.cost_model import electrolyser_capex_contribution_usd_per_kg_h2
from src.scoring import feasibility_band
from src.utils import clip_0_100, inverse_linear_score


def _break_even_power_price(
    target_delivered_cost: pd.Series,
    corridors: pd.DataFrame,
    assumptions: EngineeringAssumptions,
) -> pd.Series:
    """Solve the delivered-cost equation for renewable electricity price."""

    h2 = assumptions.h2_kg_per_tonne_nh3
    kwh = assumptions.electrolyser_kwh_per_kg_h2
    capex_plus_om = (
        electrolyser_capex_contribution_usd_per_kg_h2(assumptions)
        + assumptions.water_and_om_usd_per_kg_h2
    )
    non_electric_cost = (
        h2 * capex_plus_om
        + corridors["haber_bosch_cost_usd_per_tonne_nh3"]
        + corridors["storage_loading_cost_usd_per_tonne_nh3"]
        + corridors["shipping_cost_usd_per_tonne_nh3"]
        + corridors["import_terminal_cost_usd_per_tonne_nh3"]
    )
    electric_cost_per_tonne_target = target_delivered_cost - non_electric_cost
    return (electric_cost_per_tonne_target / h2) * 1000.0 / kwh


def calculate_break_even_metrics(
    corridors: pd.DataFrame,
    assumptions: EngineeringAssumptions,
) -> pd.DataFrame:
    """Add break-even electricity and carbon-price indicators."""

    df = corridors.copy()
    df["break_even_power_price_for_grey_parity_usd_per_mwh"] = _break_even_power_price(
        df["carbon_adjusted_grey_nh3_cost_usd_per_tonne"],
        df,
        assumptions,
    )
    df["break_even_power_price_for_power_parity_usd_per_mwh"] = _break_even_power_price(
        df["break_even_delivered_nh3_for_power_parity_usd_per_tonne"],
        df,
        assumptions,
    )
    df["break_even_power_price_for_grey_parity_usd_per_mwh"] = df[
        "break_even_power_price_for_grey_parity_usd_per_mwh"
    ].clip(lower=0.0)
    df["break_even_power_price_for_power_parity_usd_per_mwh"] = df[
        "break_even_power_price_for_power_parity_usd_per_mwh"
    ].clip(lower=0.0)

    cracked_h2_score = df["delivered_h2_after_cracking_usd_per_kg_h2"].apply(
        lambda value: inverse_linear_score(value, 3.0, 7.0)
    )
    marine_score = (
        0.45 * df["commodity_competitiveness_score"]
        + 0.25 * df["port_readiness_score"]
        + 0.30 * df["policy_infrastructure_score"]
    )
    df["fertiliser_viability_score"] = (
        0.55 * df["commodity_competitiveness_score"]
        + 0.25 * df["demand_market_score"]
        + 0.20 * df["port_readiness_score"]
    ).apply(clip_0_100)
    df["marine_fuel_viability_score"] = marine_score.apply(clip_0_100)
    df["power_viability_score"] = (
        0.60 * df["power_competitiveness_score"]
        + 0.25 * df["policy_infrastructure_score"]
        + 0.15 * df["demand_market_score"]
    ).apply(clip_0_100)
    df["hydrogen_carrier_viability_score"] = (
        0.60 * cracked_h2_score
        + 0.25 * df["policy_infrastructure_score"]
        + 0.15 * df["demand_market_score"]
    ).apply(clip_0_100)
    df["energy_carrier_viability_score"] = (
        0.45 * df["commodity_competitiveness_score"]
        + 0.40 * df["power_competitiveness_score"]
        + 0.15 * df["policy_infrastructure_score"]
    ).round(1)
    df["energy_carrier_viability_band"] = df["energy_carrier_viability_score"].apply(
        feasibility_band
    )
    df["best_fit_end_use"] = df[
        [
            "fertiliser_viability_score",
            "marine_fuel_viability_score",
            "power_viability_score",
            "hydrogen_carrier_viability_score",
        ]
    ].idxmax(axis=1).map(
        {
            "fertiliser_viability_score": "Fertiliser / chemicals",
            "marine_fuel_viability_score": "Marine fuel",
            "power_viability_score": "Power generation",
            "hydrogen_carrier_viability_score": "Hydrogen carrier",
        }
    )
    return df
