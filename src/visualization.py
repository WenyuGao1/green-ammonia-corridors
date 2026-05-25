"""Standalone fullscreen map UI for the green ammonia corridor simulator.

This module intentionally keeps all presentation generation in one place. The
rest of the project produces a clean analytical table; this file converts that
table into a self-contained HTML application with:

1. An immediately visible full-screen interactive world map.
2. A left-side information panel patterned after the reference scotland-wind
   project: map-first layout, accordion panels, layer buttons, collapse control,
   bottom legend, and status readout.
3. A horizontally expandable analysis mode. When the user asks for deeper route
   details, the sidebar widens and shows richer cost and scoring breakdowns.

The map uses Leaflet and the same tiled-basemap pattern as the reference
scotland-wind project. The generated HTML still opens directly as a local file,
but the high-quality basemap tiles and Leaflet runtime are loaded from public
CDNs when the browser has internet access. A small in-page fallback message is
shown if Leaflet cannot load.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import EngineeringAssumptions
from src.utils import format_usd


FONT_STACK = 'Inter, "Segoe UI", Roboto, Arial, sans-serif'


def _safe_float(row: pd.Series, column: str) -> float | None:
    """Return a JSON-safe float from an optional DataFrame column."""

    if column not in row or pd.isna(row[column]):
        return None
    return float(row[column])


def _safe_int(row: pd.Series, column: str) -> int | None:
    """Return a JSON-safe integer from an optional DataFrame column."""

    if column not in row or pd.isna(row[column]):
        return None
    return int(row[column])


def _safe_route_waypoints(row: pd.Series) -> list[list[float]]:
    """Return validated route waypoints from the optional JSON string column."""

    raw_value = row.get("route_waypoints", "[]")
    if not isinstance(raw_value, str):
        return []
    try:
        payload = json.loads(raw_value)
    except json.JSONDecodeError:
        return []
    waypoints: list[list[float]] = []
    for point in payload:
        if not isinstance(point, (list, tuple)) or len(point) != 2:
            continue
        try:
            waypoints.append([float(point[0]), float(point[1])])
        except (TypeError, ValueError):
            continue
    return waypoints


def _mode_tags(row: pd.Series, median_cost: float) -> list[str]:
    """Derive lightweight UI filter tags from corridor metrics.

    The analytical model remains in Python columns. These tags are purely a
    presentation layer convenience so the browser can filter corridors without
    re-running Python.
    """

    importer = str(row["importer"]).lower()
    end_use = str(row["main_end_use_option"]).lower()
    tags = ["all"]

    if float(row["delivered_cost_usd_per_tonne_nh3"]) <= median_cost:
        tags.append("low-cost")
    if float(row["feasibility_score"]) >= 75.0:
        tags.append("high-score")
    if any(token in importer for token in ("japan", "korea", "china", "singapore")):
        tags.append("asia-demand")
    if any(token in importer for token in ("europe", "germany", "netherlands", "rotterdam")):
        tags.append("europe-demand")
    if "hydrogen carrier" in end_use:
        tags.append("h2-carrier")
    if float(row["water_stress_penalty"]) >= 60.0:
        tags.append("water-risk")
    return tags


def _build_app_data(
    corridors: pd.DataFrame,
    export_regions: pd.DataFrame,
    assumptions: EngineeringAssumptions,
    source_notes: list[str],
    data_lineage: dict[str, Any] | None,
) -> dict[str, Any]:
    """Convert model outputs into a compact JSON payload for the HTML app."""

    median_cost = float(corridors["delivered_cost_usd_per_tonne_nh3"].median())

    corridor_records: list[dict[str, Any]] = []
    for _, row in corridors.iterrows():
        # Keep the JSON schema explicit. Future maintainers can add columns here
        # without searching through the HTML template for implicit DataFrame use.
        corridor_records.append(
            {
                "id": str(row["corridor_id"]),
                "name": str(row["corridor_name"]),
                "exporter": str(row["exporter"]),
                "exporterShort": str(row["exporter_short"]),
                "importer": str(row["importer"]),
                "importerShort": str(row["importer_short"]),
                "exportPort": str(row["export_port"]),
                "importPort": str(row["import_port"]),
                "exportLat": float(row["export_lat"]),
                "exportLon": float(row["export_lon"]),
                "importLat": float(row["import_lat"]),
                "importLon": float(row["import_lon"]),
                "electricityPrice": float(row["renewable_electricity_usd_per_mwh"]),
                "distanceKm": float(row["shipping_distance_km"]),
                "haversineDistanceKm": float(row.get("haversine_distance_km", row["shipping_distance_km"])),
                "seaDistanceKm": _safe_float(row, "sea_distance_km"),
                "seaDistanceNm": _safe_float(row, "sea_distance_nm"),
                "shippingDistanceBasis": str(row.get("shipping_distance_basis", "haversine_with_default_multiplier")),
                "routeGeometryBasis": str(row.get("route_geometry_basis", "start_end_fallback")),
                "routeWaypoints": _safe_route_waypoints(row),
                "routeMultiplierDefault": float(row.get("route_multiplier", 1.0)),
                "routeMultiplierNote": str(row.get("route_multiplier_note", "")),
                "effectiveDistanceKm": float(row.get("effective_shipping_distance_km", row["shipping_distance_km"])),
                "shippingRoute": {
                    "routeType": str(row.get("route_type", "")),
                    "canalUsed": str(row.get("canal_used", "")),
                    "estimatedDaysAt13kn": _safe_float(row, "estimated_days_at_13kn"),
                    "vesselSpeedKnots": _safe_float(row, "vessel_speed_knots"),
                    "confidence": str(row.get("shipping_route_confidence", "")),
                    "sourceName": str(row.get("shipping_route_source_name", "")),
                    "sourceUrl": str(row.get("shipping_route_source_url", "")),
                    "notes": str(row.get("shipping_route_notes", "")),
                },
                "lcoh": float(row["lcoh_usd_per_kg_h2"]),
                "deliveredCost": float(row["delivered_cost_usd_per_tonne_nh3"]),
                "h2EquivalentCost": float(row["delivered_cost_usd_per_kg_h2_equivalent"]),
                "h2AfterCracking": float(row["delivered_h2_after_cracking_usd_per_kg_h2"]),
                "commodityBenchmarks": {
                    "greyNh3Delivered": _safe_float(row, "conv_grey_nh3_delivered_usd_per_tonne"),
                    "blueNh3Delivered": _safe_float(row, "conv_blue_nh3_delivered_usd_per_tonne"),
                    "carbonAdjustedGrey": _safe_float(row, "carbon_adjusted_grey_nh3_cost_usd_per_tonne"),
                    "greyCarbonIntensity": _safe_float(row, "conv_grey_nh3_carbon_intensity_tco2_per_tonne"),
                    "greenPremiumVsGrey": _safe_float(row, "green_premium_vs_grey_usd_per_tonne"),
                    "greenPremiumVsCarbonAdjustedGrey": _safe_float(row, "green_premium_vs_carbon_adjusted_grey_usd_per_tonne"),
                    "greenPremiumVsBlue": _safe_float(row, "green_premium_vs_blue_usd_per_tonne"),
                    "carbonPriceRequiredForGreyParity": _safe_float(row, "carbon_price_required_for_grey_parity_usd_per_tco2"),
                    "marketLabel": str(row.get("conv_market_label", row.get("importer", ""))),
                    "sourceName": str(row.get("conv_source_name", "")),
                    "sourceUrl": str(row.get("conv_source_url", "")),
                    "sourceNote": str(row.get("conv_source_note", "")),
                    "dataQuality": str(row.get("conv_data_quality", "")),
                },
                "powerBenchmarks": {
                    "wholesalePower": _safe_float(row, "power_wholesale_power_usd_per_mwh"),
                    "industrialPower": _safe_float(row, "power_industrial_power_usd_per_mwh"),
                    "lngPower": _safe_float(row, "power_lng_power_benchmark_usd_per_mwh"),
                    "cleanFirmPower": _safe_float(row, "power_clean_firm_power_benchmark_usd_per_mwh"),
                    "marketCarbonPrice": _safe_float(row, "power_carbon_price_usd_per_tco2"),
                    "ammoniaPowerCost": _safe_float(row, "ammonia_to_power_cost_usd_per_mwh"),
                    "powerGapVsCleanFirm": _safe_float(row, "power_gap_vs_clean_firm_usd_per_mwh"),
                    "powerGapVsLng": _safe_float(row, "power_gap_vs_lng_usd_per_mwh"),
                    "breakEvenDeliveredNh3ForPowerParity": _safe_float(row, "break_even_delivered_nh3_for_power_parity_usd_per_tonne"),
                    "breakEvenPowerPriceForPowerParity": _safe_float(row, "break_even_power_price_for_power_parity_usd_per_mwh"),
                    "breakEvenPowerPriceForGreyParity": _safe_float(row, "break_even_power_price_for_grey_parity_usd_per_mwh"),
                    "marketLabel": str(row.get("power_market_label", row.get("importer", ""))),
                    "sourceName": str(row.get("power_source_name", "")),
                    "sourceUrl": str(row.get("power_source_url", "")),
                    "sourceNote": str(row.get("power_source_note", "")),
                    "dataQuality": str(row.get("power_data_quality", "")),
                },
                "viability": {
                    "energyCarrierScore": _safe_float(row, "energy_carrier_viability_score"),
                    "energyCarrierBand": str(row.get("energy_carrier_viability_band", "")),
                    "commodityScore": _safe_float(row, "commodity_competitiveness_score"),
                    "powerScore": _safe_float(row, "power_competitiveness_score"),
                    "fertiliserScore": _safe_float(row, "fertiliser_viability_score"),
                    "marineFuelScore": _safe_float(row, "marine_fuel_viability_score"),
                    "powerGenerationScore": _safe_float(row, "power_viability_score"),
                    "hydrogenCarrierScore": _safe_float(row, "hydrogen_carrier_viability_score"),
                    "bestFitEndUse": str(row.get("best_fit_end_use", "")),
                },
                "feasibilityScore": float(row["feasibility_score"]),
                "feasibilityBand": str(row["feasibility_band"]),
                "mainEndUse": str(row["main_end_use_option"]),
                "notes": str(row.get("notes", "")),
                "onlineDataStatus": str(row.get("online_data_status", "fallback only")),
                "onlineIndicators": {
                    "exporterIso3": str(row.get("exporter_iso3", "")),
                    "importerIso3": str(row.get("importer_iso3", "")),
                    "waterStressPct": _safe_float(row, "wb_export_water_stress_pct"),
                    "waterStressYear": _safe_int(row, "wb_export_water_stress_year"),
                    "renewableElectricityPct": _safe_float(row, "wb_export_renewable_electricity_pct"),
                    "renewableElectricityYear": _safe_int(row, "wb_export_renewable_electricity_year"),
                    "importerGdpUsd": _safe_float(row, "wb_import_gdp_current_usd"),
                    "importerGdpYear": _safe_int(row, "wb_import_gdp_year"),
                },
                "tags": _mode_tags(row, median_cost),
                "costs": {
                    "h2Input": float(row["h2_input_cost_usd_per_tonne_nh3"]),
                    "haberBosch": float(row["haber_bosch_cost_usd_per_tonne_nh3"]),
                    "storageLoading": float(row["storage_loading_cost_usd_per_tonne_nh3"]),
                    "shipping": float(row["shipping_cost_usd_per_tonne_nh3"]),
                    "importTerminal": float(row["import_terminal_cost_usd_per_tonne_nh3"]),
                },
                "components": {
                    "renewableResource": float(row["renewable_resource_score"]),
                    "deliveredCost": float(row["delivered_cost_score"]),
                    "portReadiness": float(row["port_readiness_score"]),
                    "demandMarket": float(row["demand_market_score"]),
                    "policyInfrastructure": float(row["policy_infrastructure_score"]),
                    "waterAvailability": float(row["water_availability_score"]),
                    "distance": float(row["distance_score"]),
                },
                "scoreGroups": {
                    "economic": float(row.get("economic_score", 0.0)),
                    "readiness": float(row.get("readiness_score", 0.0)),
                    "strategic": float(row.get("strategic_score", 0.0)),
                },
            }
        )

    export_records: list[dict[str, Any]] = []
    if not export_regions.empty:
        for _, row in export_regions.iterrows():
            export_records.append(
                {
                    "region": str(row["region"]),
                    "resource": str(row["primary_resource"]),
                    "powerPrice": float(row["indicative_power_price_usd_per_mwh"]),
                    "resourceScore": float(row["renewable_resource_score"]),
                    "portReadiness": float(row["port_readiness_score"]),
                    "waterStressPenalty": float(row["water_stress_penalty"]),
                    "policyInfrastructure": float(row["policy_infrastructure_score"]),
                    "notes": str(row.get("notes", "")),
                }
            )

    return {
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "corridors": corridor_records,
        "exportRegions": export_records,
        "assumptions": {
            "h2KgPerTonneNh3": assumptions.h2_kg_per_tonne_nh3,
            "electrolyserKwhPerKgH2": assumptions.electrolyser_kwh_per_kg_h2,
            "electrolyserCapexUsdPerKw": assumptions.electrolyser_capex_usd_per_kw,
            "electrolyserFixedOmPctCapexPerYear": assumptions.electrolyser_fixed_om_pct_capex_per_year,
            "electrolyserStackReplacementUsdPerKgH2": assumptions.electrolyser_stack_replacement_usd_per_kg_h2,
            "electrolyserCapacityFactor": assumptions.electrolyser_capacity_factor,
            "projectWacc": assumptions.project_wacc,
            "projectLifetimeYears": assumptions.project_lifetime_years,
            "electrolyserCapexUsdPerKgH2": assumptions.electrolyser_capex_usd_per_kg_h2,
            "waterAndOmUsdPerKgH2": assumptions.water_and_om_usd_per_kg_h2,
            "haberBoschUsdPerTonneNh3": assumptions.haber_bosch_usd_per_tonne_nh3,
            "storageLoadingUsdPerTonneNh3": assumptions.ammonia_storage_loading_usd_per_tonne_nh3,
            "shippingUsdPerTonneNh3Per1000km": assumptions.shipping_usd_per_tonne_nh3_per_1000km,
            "importTerminalUsdPerTonneNh3": assumptions.import_terminal_usd_per_tonne_nh3,
            "crackingUsdPerKgH2": assumptions.cracking_cost_usd_per_kg_h2,
            "nh3LhvMwhPerTonne": assumptions.nh3_lhv_mwh_per_tonne,
            "ammoniaPowerGenerationEfficiency": assumptions.ammonia_power_generation_efficiency,
            "ammoniaPowerVariableOmUsdPerMwh": assumptions.ammonia_power_variable_om_usd_per_mwh,
            "ammoniaPowerNoxRetrofitAdderUsdPerMwh": assumptions.ammonia_power_nox_retrofit_adder_usd_per_mwh,
            "defaultCarbonPriceUsdPerTco2": assumptions.default_carbon_price_usd_per_tco2,
            "greenPremiumScoreBestUsdPerTonneNh3": assumptions.green_premium_score_best_usd_per_tonne_nh3,
            "greenPremiumScoreWorstUsdPerTonneNh3": assumptions.green_premium_score_worst_usd_per_tonne_nh3,
            "powerGapScoreBestUsdPerMwh": assumptions.power_gap_score_best_usd_per_mwh,
            "powerGapScoreWorstUsdPerMwh": assumptions.power_gap_score_worst_usd_per_mwh,
            "deliveredCostScoreBestUsdPerTonneNh3": assumptions.delivered_cost_score_best_usd_per_tonne_nh3,
            "deliveredCostScoreWorstUsdPerTonneNh3": assumptions.delivered_cost_score_worst_usd_per_tonne_nh3,
            "distanceScoreBestKm": assumptions.distance_score_best_km,
            "distanceScoreWorstKm": assumptions.distance_score_worst_km,
            "defaultEndUseScenario": assumptions.default_end_use_scenario,
        },
        "weights": [
            {
                "key": "renewableResource",
                "label": "Renewable resource",
                "weight": 11.25,
                "description": "Solar, wind, hydro, or hybrid renewable quality for low-cost green hydrogen production.",
                "color": "#2e7d5b",
            },
            {
                "key": "deliveredCost",
                "label": "Delivered cost",
                "weight": 31.5,
                "description": "Higher score for lower delivered green ammonia cost at the import terminal.",
                "color": "#2f8c8d",
            },
            {
                "key": "portReadiness",
                "label": "Port readiness",
                "weight": 12,
                "description": "Bulk liquid handling, ammonia experience, maritime access, and export/import terminal maturity.",
                "color": "#3f6f9f",
            },
            {
                "key": "demandMarket",
                "label": "Demand market",
                "weight": 13.75,
                "description": "Depth of import demand across fertiliser, chemicals, power, shipping fuel, and hydrogen carriers.",
                "color": "#b67918",
            },
            {
                "key": "policyInfrastructure",
                "label": "Policy and infrastructure",
                "weight": 10.5,
                "description": "Policy alignment, hydrogen strategy maturity, certification readiness, and supporting infrastructure.",
                "color": "#7463a5",
            },
            {
                "key": "waterAvailability",
                "label": "Water availability",
                "weight": 7.5,
                "description": "Penalty-adjusted water availability for electrolysis and cooling, including desalination burden.",
                "color": "#5c8b6a",
            },
            {
                "key": "distance",
                "label": "Distance",
                "weight": 13.5,
                "description": "Higher score for shorter representative port-to-port shipping distance.",
                "color": "#b55346",
            },
        ],
        "sourceNotes": source_notes,
        "dataLineage": data_lineage or {},
        "methodology": [
            "This is a screening-level techno-economic model for testing whether delivered green ammonia can become a credible renewable-energy trade carrier.",
            "Shipping distance starts from a Haversine great-circle approximation, then uses representative sea-route distances where route rows are available.",
            "Delivered cost combines financialized H2 input, Haber-Bosch conversion, storage/loading, route-adjusted shipping, and import terminal cost.",
            "Commodity parity compares delivered green ammonia with grey ammonia, blue ammonia, and carbon-adjusted grey ammonia benchmark ranges for the destination market.",
            "Power-use parity converts delivered NH3 into USD/MWh using NH3 lower heating value and a power-plant efficiency assumption, then compares it with local electricity benchmarks.",
            "The carrier viability score blends commodity competitiveness, power-use competitiveness, and policy/infrastructure readiness; the route-readiness score remains visible as a supporting diagnostic.",
            "Routes are representative maritime waypoints for screening visualization, not AIS-derived vessel tracks or navigational routes.",
            "The model is not investment advice and does not replace engineering, shipping, safety, permitting, or finance diligence.",
        ],
    }


def _json_for_script(payload: dict[str, Any]) -> str:
    """Serialize JSON safely for direct insertion into a <script> tag."""

    return json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")


def write_dashboard_html(
    corridors: pd.DataFrame,
    export_regions: pd.DataFrame,
    assumptions: EngineeringAssumptions,
    source_notes: list[str],
    data_lineage: dict[str, Any] | None,
    output_path: Path,
) -> None:
    """Create the standalone interactive HTML file.

    The generated document uses Leaflet for the map and custom browser
    JavaScript for the left panel. This keeps the UX close to the scotland-wind
    reference project while preserving the "open local HTML directly" workflow.
    """

    app_data = _build_app_data(
        corridors,
        export_regions,
        assumptions,
        source_notes,
        data_lineage,
    )
    app_json = _json_for_script(app_data)
    best_premium = corridors.loc[
        corridors["green_premium_vs_carbon_adjusted_grey_usd_per_tonne"].idxmin()
    ]
    best_power_gap = corridors.loc[corridors["power_gap_vs_clean_firm_usd_per_mwh"].idxmin()]
    best_premium_value = float(best_premium["green_premium_vs_carbon_adjusted_grey_usd_per_tonne"])
    best_power_gap_value = float(best_power_gap["power_gap_vs_clean_firm_usd_per_mwh"])
    best_premium_label = (
        f"-{format_usd(abs(best_premium_value), 0)}"
        if best_premium_value < 0
        else format_usd(best_premium_value, 0)
    )
    best_power_gap_label = (
        f"-{format_usd(abs(best_power_gap_value), 0)}"
        if best_power_gap_value < 0
        else format_usd(best_power_gap_value, 0)
    )

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Green Ammonia Trade Corridor Simulator</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
  <style>
    :root {{
      --ink: #172322;
      --muted: #5d6c69;
      --line: rgba(27, 40, 38, 0.16);
      --panel: rgba(255, 255, 255, 0.93);
      --panel-strong: #ffffff;
      --map-ui: #f7f9f7;
      --dark: #13211f;
      --green: #2e7d5b;
      --teal: #2f8c8d;
      --blue: #3f6f9f;
      --amber: #b67918;
      --red: #b55346;
      --violet: #7463a5;
      --shadow: 0 18px 45px rgba(21, 32, 30, 0.16);
      --sidebar-width: clamp(460px, 31vw, 620px);
      --sidebar-analysis-width: clamp(940px, 68vw, 1180px);
      --sidebar-gap: 18px;
      font-family: {FONT_STACK};
    }}

    * {{ box-sizing: border-box; }}

    html,
    body {{
      margin: 0;
      width: 100%;
      height: 100%;
      overflow: hidden;
      color: var(--ink);
      background: #dbe9ee;
    }}

    body,
    button,
    select,
    input {{
      font: 13px/1.45 {FONT_STACK};
      letter-spacing: 0;
    }}

    button,
    select {{
      color: inherit;
    }}

    button {{
      appearance: none;
      border: 1px solid var(--line);
      background: var(--panel-strong);
      cursor: pointer;
    }}

    button:focus-visible,
    select:focus-visible,
    input:focus-visible {{
      outline: 2px solid rgba(46, 125, 91, 0.32);
      outline-offset: 2px;
    }}

    #map {{
      position: fixed;
      inset: 0;
      z-index: 1;
      width: 100vw;
      height: 100vh;
      background: #dbe9ee;
    }}

    .map-fallback {{
      position: absolute;
      inset: 0;
      display: grid;
      place-items: center;
      padding: 24px;
      color: var(--ink);
      background: linear-gradient(180deg, #d7ecef, #e6efe5);
      text-align: center;
    }}

    .leaflet-container {{
      font-family: {FONT_STACK};
      background: #dbe9ee;
    }}

    .leaflet-control-attribution {{
      display: none;
    }}

    .leaflet-popup-content-wrapper {{
      border-radius: 8px;
      box-shadow: 0 18px 45px rgba(21, 32, 30, 0.22);
    }}

    .leaflet-popup-content {{
      margin: 11px 13px;
      color: var(--ink);
      font-size: 12px;
      line-height: 1.42;
    }}

    .leaflet-tooltip.corridor-tooltip {{
      border: 1px solid rgba(23, 35, 34, 0.14);
      border-left: 4px solid var(--tooltip-color);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.95);
      box-shadow: 0 9px 24px rgba(21, 32, 30, 0.16);
      color: var(--ink);
      font-size: 11px;
      font-weight: 850;
      line-height: 1.25;
    }}

    .app-shell {{
      pointer-events: none;
      position: fixed;
      inset: 0;
      z-index: 500;
      display: grid;
      grid-template-columns: var(--sidebar-width) minmax(0, 1fr);
      gap: 14px;
      padding: 14px;
      transition: grid-template-columns 180ms ease, padding-left 180ms ease;
    }}

    body.analysis-open .app-shell {{
      grid-template-columns: var(--sidebar-analysis-width) minmax(0, 1fr);
    }}

    body.sidebar-collapsed .app-shell {{
      grid-template-columns: 0 1fr;
      padding-left: 0;
    }}

    .sidebar,
    .top-tools,
    .legend,
    .statusbar,
    .zoom-slider-control {{
      pointer-events: auto;
      background: var(--panel);
      backdrop-filter: blur(16px);
      -webkit-backdrop-filter: blur(16px);
      border: 1px solid var(--line);
      box-shadow: var(--shadow);
      border-radius: 8px;
    }}

    .sidebar {{
      min-height: 0;
      max-height: calc(100vh - 28px);
      overflow-x: hidden;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      transition: transform 180ms ease, opacity 180ms ease;
      will-change: transform;
      scrollbar-width: auto;
      scrollbar-color: rgba(46, 125, 91, 0.7) rgba(23, 35, 34, 0.08);
    }}

    .sidebar::-webkit-scrollbar {{
      width: 18px;
    }}

    .sidebar::-webkit-scrollbar-track {{
      border-left: 1px solid rgba(23, 35, 34, 0.08);
      border-radius: 999px;
      background: rgba(23, 35, 34, 0.06);
      box-shadow: inset 0 0 0 4px rgba(255, 255, 255, 0.52);
    }}

    .sidebar::-webkit-scrollbar-thumb {{
      border: 4px solid rgba(255, 255, 255, 0.72);
      border-radius: 999px;
      background: linear-gradient(180deg, rgba(46, 125, 91, 0.88), rgba(47, 140, 141, 0.78));
      min-height: 90px;
    }}

    .sidebar::-webkit-scrollbar-thumb:hover {{
      background: linear-gradient(180deg, rgba(31, 105, 82, 0.95), rgba(38, 124, 126, 0.9));
    }}

    body.sidebar-collapsed .sidebar {{
      opacity: 0;
      pointer-events: none;
      transform: translateX(calc(-100% - 24px));
    }}

    .sidebar-toggle {{
      position: fixed;
      top: 50%;
      left: calc(14px + var(--sidebar-width));
      z-index: 720;
      width: 32px;
      height: 74px;
      min-height: 74px;
      padding: 0;
      border-radius: 0 8px 8px 0;
      justify-content: center;
      background: rgba(255, 255, 255, 0.94);
      box-shadow: 0 12px 30px rgba(21, 32, 30, 0.18);
      transform: translateY(-50%);
      font-weight: 900;
      transition: left 180ms ease;
    }}

    body.analysis-open .sidebar-toggle {{ left: calc(14px + var(--sidebar-analysis-width)); }}
    body.sidebar-collapsed .sidebar-toggle {{ left: 0; }}

    .brand {{
      flex: 0 0 auto;
      padding: 18px 18px 16px;
      border-bottom: 1px solid var(--line);
      background: linear-gradient(180deg, rgba(255, 255, 255, 0.99), rgba(255, 255, 255, 0.78));
    }}

    .brand-row {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: start;
      gap: 12px;
      margin-bottom: 7px;
    }}

    .eyebrow {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      color: var(--muted);
      font-size: 12px;
      font-weight: 900;
      text-transform: uppercase;
    }}

    .pulse {{
      width: 18px;
      height: 18px;
      border-radius: 50%;
      background: rgba(46, 125, 91, 0.16);
      position: relative;
    }}

    .pulse::after {{
      content: "";
      position: absolute;
      inset: 5px;
      border-radius: 50%;
      background: var(--green);
    }}

    h1 {{
      margin: 0;
      font-size: 22px;
      line-height: 1.08;
      letter-spacing: 0;
      overflow-wrap: anywhere;
    }}

    .brand-metrics {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-top: 13px;
    }}

    .metric-chip {{
      min-height: 58px;
      padding: 9px 10px;
      border: 1px solid rgba(23, 35, 34, 0.1);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.64);
    }}

    .metric-chip span {{
      display: block;
      color: var(--muted);
      font-size: 10px;
      font-weight: 850;
      text-transform: uppercase;
    }}

    .metric-chip strong {{
      display: block;
      margin-top: 4px;
      color: var(--ink);
      font-size: 15px;
      line-height: 1.1;
    }}

    .language-control,
    .map-style-control,
    .marker-mode-control {{
      flex: 0 0 auto;
      min-height: 62px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 12px 14px 0;
      color: var(--muted);
      font-size: 12px;
      font-weight: 800;
    }}

    .brand-actions {{
      display: flex;
      align-items: center;
      justify-content: end;
      gap: 8px;
      min-width: 0;
    }}

    .language-switch {{
      padding: 0;
      white-space: nowrap;
    }}

    .language-switch span {{
      color: var(--muted);
      font-size: 12px;
      font-weight: 800;
    }}

    .language-switch select {{
      width: 92px;
      height: 32px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.82);
      padding: 0 8px;
      font-weight: 760;
    }}

    .map-style-control select,
    .marker-mode-control select {{
      min-width: 0;
      width: min(320px, 58%);
      min-width: 220px;
      max-width: 360px;
      flex: 1;
      height: 38px;
      min-height: 38px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.82);
      padding: 0 12px;
      font-weight: 760;
    }}

    /*
      Keep the corridor visibility mode as internal state while the visible
      dashboard focuses on the corridor ranking and selected-corridor detail.
    */
    .marker-mode-control {{
      display: none;
    }}

    .panel-main {{
      flex: 0 0 auto;
      min-height: auto;
      overflow: visible;
      padding: 12px;
      display: grid;
      align-content: start;
      gap: 10px;
    }}

    .section {{
      min-height: 56px;
      min-width: 0;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.72);
      overflow: hidden;
    }}

    .section .accordion-summary,
    .footer summary {{
      list-style: none;
      cursor: pointer;
      user-select: none;
    }}

    .footer summary::-webkit-details-marker {{
      display: none;
    }}

    .accordion-summary,
    .footer summary {{
      min-height: 56px;
      display: grid;
      grid-template-columns: minmax(180px, 1fr) minmax(72px, auto) 34px;
      align-items: center;
      gap: 10px;
      padding: 12px 14px;
      font-weight: 900;
    }}

    .section .accordion-summary {{
      appearance: none;
      width: 100%;
      border: 0;
      border-radius: 0;
      background: transparent;
      color: inherit;
      text-align: left;
    }}

    .accordion-title {{
      min-width: 0;
      overflow-wrap: normal;
      white-space: normal;
    }}

    .accordion-content {{
      display: none;
    }}

    .section.is-open > .accordion-content {{
      display: block;
    }}

    .accordion-value,
    .footer-compact {{
      color: var(--muted);
      font-size: 12px;
      font-weight: 800;
      white-space: nowrap;
    }}

    .accordion-chevron {{
      width: 34px;
      height: 34px;
      display: grid;
      place-items: center;
      border-radius: 8px;
      background: rgba(23, 35, 34, 0.06);
      color: var(--muted);
      font-weight: 900;
      transition: transform 150ms ease;
    }}

    .section.is-open > .accordion-summary .accordion-chevron,
    .footer details[open] > summary .accordion-chevron {{
      transform: rotate(180deg);
    }}

    .criteria-list,
    .source-list,
    .quality-list,
    .method-list {{
      margin: 0;
      padding: 0 14px 14px 30px;
      color: var(--muted);
      font-size: 12px;
    }}

    .criteria-list li,
    .quality-list li,
    .method-list li {{
      margin: 7px 0;
    }}

    .other-content {{
      display: grid;
      gap: 12px;
      padding: 0 14px 14px;
    }}

    .other-block {{
      min-width: 0;
      padding-top: 12px;
      border-top: 1px solid rgba(23, 35, 34, 0.09);
    }}

    .other-block:first-child {{
      padding-top: 0;
      border-top: 0;
    }}

    .other-block h4 {{
      margin: 0 0 8px;
      color: var(--ink);
      font-size: 13px;
      line-height: 1.2;
    }}

    .other-block .criteria-list,
    .other-block .quality-list,
    .other-block .method-list {{
      padding: 0 0 0 18px;
    }}

    .other-block .source-list {{
      padding: 0;
    }}

    .other-block .footer-description,
    .other-block .generated-line {{
      padding: 0;
    }}

    .other-block .export-actions {{
      padding: 0;
      margin-top: 10px;
    }}

    .corridor-list {{
      margin: 0;
      padding: 0 12px 12px;
      list-style: none;
      display: grid;
      gap: 8px;
    }}

    .corridor-card {{
      width: 100%;
      min-height: 78px;
      display: grid;
      grid-template-columns: 28px minmax(0, 1fr) minmax(96px, auto);
      gap: 10px;
      align-items: center;
      padding: 10px;
      border-radius: 8px;
      background: #ffffff;
      text-align: left;
    }}

    .corridor-card.active {{
      border-color: rgba(46, 125, 91, 0.45);
      box-shadow: 0 0 0 3px rgba(46, 125, 91, 0.1);
    }}

    .corridor-card:disabled {{
      opacity: 0.46;
      cursor: not-allowed;
    }}

    .rank {{
      width: 24px;
      height: 24px;
      display: grid;
      place-items: center;
      border-radius: 999px;
      background: rgba(23, 35, 34, 0.08);
      color: var(--muted);
      font-size: 11px;
      font-weight: 900;
    }}

    .corridor-card strong {{
      display: block;
      margin-bottom: 2px;
      font-size: 13px;
      line-height: 1.18;
    }}

    .corridor-card span {{
      color: var(--muted);
      font-size: 11px;
    }}

    .corridor-card-main {{
      min-width: 0;
      display: grid;
      gap: 5px;
    }}

    .corridor-meta {{
      display: block;
      color: var(--muted);
      font-size: 11px;
      font-weight: 850;
      line-height: 1.18;
    }}

    .corridor-cost-bar {{
      width: 100%;
      height: 9px;
      overflow: hidden;
      border-radius: 999px;
      background: rgba(23, 35, 34, 0.08);
      box-shadow: inset 0 0 0 1px rgba(23, 35, 34, 0.04);
    }}

    .corridor-cost-bar span {{
      display: block;
      width: var(--value);
      height: 100%;
      border-radius: inherit;
      background: var(--bar-color);
    }}

    .corridor-score {{
      justify-self: end;
    }}

    .status-badge {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-width: 92px;
      max-width: 132px;
      min-height: 28px;
      padding: 5px 8px;
      border-radius: 999px;
      background: rgba(23, 35, 34, 0.08);
      color: var(--muted);
      font-size: 10px;
      font-weight: 950;
      line-height: 1.1;
      text-align: center;
      white-space: normal;
    }}

    .status-badge.good {{
      background: rgba(46, 125, 91, 0.14);
      color: #1e6f55;
    }}

    .status-badge.near {{
      background: rgba(47, 140, 141, 0.14);
      color: #176b6e;
    }}

    .status-badge.watch {{
      background: rgba(182, 121, 24, 0.14);
      color: #7d5413;
    }}

    .status-badge.risk {{
      background: rgba(181, 83, 70, 0.14);
      color: #8d3e35;
    }}

    .selected-corridor {{
      display: grid;
      gap: 10px;
      padding: 0 14px 14px;
      color: var(--muted);
      font-size: 12px;
    }}

    .selected-corridor h3 {{
      margin: 0;
      color: var(--ink);
      font-size: 15px;
      line-height: 1.2;
    }}

    .selected-corridor p {{
      margin: 0;
    }}

    .risk-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }}

    .risk-chip {{
      padding: 4px 8px;
      border-radius: 999px;
      background: rgba(23, 35, 34, 0.06);
      color: var(--muted);
      font-size: 10px;
      font-weight: 850;
    }}

    .risk-chip.good {{
      background: rgba(46, 125, 91, 0.12);
      color: #1e6f55;
    }}

    .risk-chip.watch {{
      background: rgba(182, 121, 24, 0.13);
      color: #7d5413;
    }}

    .risk-chip.risk {{
      background: rgba(181, 83, 70, 0.13);
      color: #8d3e35;
    }}

    .selected-actions {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }}

    .export-actions {{
      display: grid;
      grid-template-columns: 1fr 1fr 1fr;
      gap: 8px;
    }}

    .selected-actions button,
    .export-actions button {{
      min-height: 34px;
      border-radius: 8px;
      font-size: 12px;
      font-weight: 900;
    }}

    .selected-actions button.primary {{
      background: #172322;
      border-color: #172322;
      color: #ffffff;
    }}

    .metric-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
    }}

    .mini-metric {{
      min-height: 62px;
      padding: 9px;
      border: 1px solid rgba(23, 35, 34, 0.1);
      border-radius: 8px;
      background: #ffffff;
    }}

    .mini-metric strong {{
      display: block;
      color: var(--ink);
      font-size: 17px;
      line-height: 1;
    }}

    .mini-metric span {{
      display: block;
      margin-top: 5px;
      color: var(--muted);
      font-size: 10px;
      font-weight: 800;
      text-transform: uppercase;
    }}

    .analysis-workbench {{
      display: grid;
      gap: 12px;
      padding: 0 14px 14px;
    }}

    .analysis-workbench > .selected-corridor,
    .scenario-workbench .scenario-controls {{
      padding: 0;
    }}

    .analysis-body {{
      min-width: 0;
      display: grid;
      align-content: start;
      gap: 12px;
    }}

    .analysis-panel {{
      display: grid;
      gap: 12px;
    }}

    .scenario-workbench {{
      min-width: 0;
      display: grid;
      align-content: start;
      gap: 10px;
      border: 1px solid rgba(23, 35, 34, 0.1);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.74);
      padding: 12px;
    }}

    .scenario-workbench-header {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 10px;
      align-items: center;
    }}

    .scenario-workbench-header h4 {{
      margin: 0;
      font-size: 13px;
      line-height: 1.15;
    }}

    .scenario-workbench-header span {{
      color: var(--muted);
      font-size: 11px;
      font-weight: 900;
      white-space: nowrap;
    }}

    body.analysis-open .analysis-body {{
      grid-template-columns: minmax(520px, 640px) minmax(320px, 360px);
      align-items: start;
      justify-content: start;
    }}

    body.analysis-open .metric-grid {{
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }}

    body.analysis-open .analysis-panel {{
      grid-template-columns: 1fr;
    }}

    body.analysis-open .scenario-workbench {{
      position: sticky;
      top: 12px;
    }}

    body.analysis-open .scenario-workbench .scenario-row {{
      grid-template-columns: 1fr;
      gap: 7px;
    }}

    body.analysis-open .scenario-workbench .scenario-actions {{
      grid-template-columns: 1fr;
    }}

    body.analysis-open .scenario-workbench .scenario-actions button {{
      justify-self: end;
    }}

    .analysis-card {{
      border: 1px solid rgba(23, 35, 34, 0.1);
      border-radius: 8px;
      background: #ffffff;
      padding: 12px;
      min-width: 0;
    }}

    .analysis-card h4 {{
      margin: 0 0 10px;
      font-size: 13px;
      line-height: 1.15;
    }}

    .analysis-card .note {{
      margin: 8px 0 0;
      color: var(--muted);
      font-size: 11px;
      line-height: 1.35;
    }}

    .benchmark-list {{
      display: grid;
      gap: 8px;
    }}

    .benchmark-row {{
      display: grid;
      grid-template-columns: minmax(170px, 1fr) minmax(130px, 0.9fr) minmax(92px, max-content);
      gap: 10px;
      align-items: center;
      color: var(--muted);
      font-size: 11px;
      font-weight: 850;
    }}

    .benchmark-row > span:first-child {{
      min-width: 0;
      overflow-wrap: anywhere;
      line-height: 1.25;
    }}

    .benchmark-row strong {{
      min-width: 92px;
      color: var(--ink);
      font-size: 12px;
      line-height: 1.15;
      justify-self: end;
      text-align: right;
      white-space: nowrap;
    }}

    .benchmark-row .bar-track {{
      height: 11px;
      min-width: 130px;
      background: rgba(23, 35, 34, 0.08);
    }}

    .benchmark-row.negative strong {{
      color: #1e6f55;
    }}

    .benchmark-row.positive strong {{
      color: #8d3e35;
    }}

    .end-use-grid {{
      display: grid;
      gap: 8px;
    }}

    .bar-list {{
      display: grid;
      gap: 7px;
    }}

    .bar-row {{
      display: grid;
      grid-template-columns: 132px 1fr 42px;
      gap: 8px;
      align-items: center;
      color: var(--muted);
      font-size: 11px;
      font-weight: 800;
    }}

    .bar-track {{
      height: 8px;
      border-radius: 999px;
      background: rgba(23, 35, 34, 0.1);
      overflow: hidden;
    }}

    .bar-fill {{
      display: block;
      height: 100%;
      width: var(--value);
      border-radius: inherit;
      background: var(--bar-color);
    }}

    .score-group-list {{
      display: grid;
      gap: 8px;
      margin-bottom: 12px;
      padding-bottom: 12px;
      border-bottom: 1px solid rgba(23, 35, 34, 0.08);
    }}

    .score-group-row {{
      display: grid;
      grid-template-columns: 92px 1fr 42px;
      gap: 8px;
      align-items: center;
      color: var(--muted);
      font-size: 11px;
      font-weight: 900;
    }}

    .stacked-cost {{
      height: 22px;
      display: flex;
      overflow: hidden;
      border-radius: 999px;
      border: 1px solid rgba(23, 35, 34, 0.12);
      background: rgba(23, 35, 34, 0.06);
    }}

    .stack-segment {{
      width: var(--share);
      background: var(--segment);
    }}

    .cost-legend {{
      display: grid;
      gap: 6px;
      margin-top: 10px;
      color: var(--muted);
      font-size: 11px;
      font-weight: 800;
    }}

    .cost-legend div {{
      display: grid;
      grid-template-columns: 10px 1fr auto;
      gap: 8px;
      align-items: center;
    }}

    .cost-swatch {{
      width: 10px;
      height: 10px;
      border-radius: 999px;
      background: var(--segment);
    }}

    .model-controls {{
      display: grid;
      gap: 10px;
      padding: 0 14px 14px;
    }}

    .weight-row {{
      display: grid;
      grid-template-columns: minmax(132px, 1fr) minmax(132px, 1.15fr) 46px;
      gap: 8px;
      align-items: center;
      color: var(--muted);
      font-size: 12px;
      font-weight: 850;
    }}

    .weight-row input[type="range"] {{
      width: 100%;
      min-width: 132px;
      accent-color: var(--green);
    }}

    .weight-row output {{
      color: var(--ink);
      text-align: right;
      font-weight: 900;
    }}

    .scenario-controls {{
      display: grid;
      gap: 10px;
      padding: 0 14px 14px;
      overflow-x: hidden;
    }}

    .end-use-control {{
      min-height: 52px;
      display: grid;
      grid-template-columns: minmax(132px, 1fr) minmax(180px, 1.2fr);
      gap: 8px;
      align-items: center;
      padding: 9px;
      border: 1px solid rgba(23, 35, 34, 0.09);
      border-radius: 8px;
      background: #ffffff;
      color: var(--muted);
      font-size: 12px;
      font-weight: 850;
    }}

    .end-use-control strong {{
      display: block;
      color: var(--ink);
      font-size: 12px;
    }}

    .end-use-control small {{
      display: block;
      margin-top: 2px;
      color: var(--muted);
      font-size: 10px;
      font-weight: 760;
      line-height: 1.2;
    }}

    .end-use-control select {{
      width: 100%;
      min-width: 180px;
      height: 36px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.82);
      padding: 0 10px;
      font-weight: 800;
    }}

    .scenario-row {{
      min-height: 54px;
      display: grid;
      grid-template-columns: minmax(132px, 1fr) minmax(132px, 1.15fr) 62px;
      gap: 8px;
      align-items: center;
      padding: 9px;
      border: 1px solid rgba(23, 35, 34, 0.09);
      border-radius: 8px;
      background: #ffffff;
      color: var(--muted);
      font-size: 12px;
      font-weight: 850;
    }}

    .scenario-row strong {{
      display: block;
      color: var(--ink);
      font-size: 12px;
      line-height: 1.18;
    }}

    .scenario-row small {{
      display: block;
      margin-top: 2px;
      color: var(--muted);
      font-size: 10px;
      font-weight: 760;
      line-height: 1.2;
    }}

    .scenario-row input[type="range"] {{
      width: 100%;
      min-width: 132px;
      accent-color: var(--teal);
    }}

    .scenario-row output {{
      min-width: 58px;
      color: var(--ink);
      text-align: right;
      font-weight: 950;
      white-space: nowrap;
    }}

    .scenario-actions {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 10px;
      align-items: end;
    }}

    .scenario-actions button {{
      min-height: 34px;
      min-width: 78px;
      border-radius: 8px;
      font-weight: 900;
    }}

    .model-note,
    .scenario-note {{
      margin: 4px 0 0;
      color: var(--muted);
      font-size: 12px;
      line-height: 1.35;
    }}

    .assumption-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
    }}

    .assumption-table td {{
      padding: 8px 0;
      border-top: 1px solid rgba(23, 35, 34, 0.08);
      color: var(--muted);
    }}

    .assumption-table td:last-child {{
      color: var(--ink);
      font-weight: 850;
      text-align: right;
    }}

    .footer {{
      flex: 0 0 auto;
      display: grid;
      gap: 8px;
      padding: 10px 14px 14px;
      border-top: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.54);
    }}

    .footer details {{
      border: 1px solid var(--line);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.72);
      overflow: hidden;
    }}

    .footer-description,
    .generated-line {{
      margin: 0;
      padding: 0 12px 12px;
      color: var(--muted);
      font-size: 12px;
    }}

    .source-list {{
      list-style: none;
      padding: 0 12px 12px;
    }}

    .source-list li {{
      display: grid;
      gap: 3px;
      padding: 8px 0;
      border-top: 1px solid rgba(23, 35, 34, 0.08);
    }}

    .source-list span {{
      color: var(--muted);
      font-size: 11px;
    }}

    .source-list a {{
      color: #145f5a;
      font-weight: 850;
      overflow-wrap: anywhere;
    }}

    .lineage-table {{
      display: grid;
      gap: 7px;
      color: var(--muted);
      font-size: 11px;
    }}

    .lineage-row {{
      display: grid;
      grid-template-columns: minmax(120px, 1fr) minmax(88px, auto);
      gap: 8px;
      padding: 8px 0;
      border-top: 1px solid rgba(23, 35, 34, 0.08);
    }}

    .lineage-row strong {{
      display: block;
      color: var(--ink);
      font-size: 12px;
      line-height: 1.2;
    }}

    .lineage-row span {{
      overflow-wrap: anywhere;
    }}

    .lineage-row em {{
      color: var(--green);
      font-style: normal;
      font-weight: 900;
      text-align: right;
    }}

    .lineage-row a {{
      color: #145f5a;
      font-weight: 850;
    }}

    .floating {{
      pointer-events: none;
      position: relative;
      min-width: 0;
    }}

    .top-tools {{
      pointer-events: auto;
      position: fixed;
      top: 18px;
      left: calc(14px + var(--sidebar-width) + var(--sidebar-gap));
      z-index: 640;
      width: clamp(320px, 30vw, 430px);
      min-height: 54px;
      display: grid;
      grid-template-columns: 1fr auto;
      align-items: center;
      gap: 12px;
      padding: 12px 14px;
      transform: none;
      transition: left 180ms ease, width 180ms ease;
    }}

    body.analysis-open .top-tools {{
      left: calc(14px + var(--sidebar-analysis-width) + var(--sidebar-gap));
      width: min(320px, max(220px, calc(100vw - var(--sidebar-analysis-width) - 52px)));
    }}

    body.sidebar-collapsed .top-tools {{
      left: 50%;
      width: min(430px, calc(100vw - 48px));
      transform: translateX(-50%);
    }}

    .search-title {{
      display: grid;
      gap: 3px;
      min-width: 0;
    }}

    .search-title strong {{
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      font-size: 14px;
    }}

    .search-title span {{
      color: var(--muted);
      font-size: 11px;
    }}

    .view-actions {{
      display: flex;
      gap: 7px;
    }}

    .icon-button {{
      width: auto;
      min-width: 48px;
      height: 34px;
      min-height: 34px;
      border-radius: 8px;
      padding: 0 10px;
      justify-content: center;
      font-size: 11px;
      font-weight: 850;
    }}

    .icon-button.active {{
      border-color: rgba(46, 125, 91, 0.42);
      background: rgba(46, 125, 91, 0.12);
      color: #145f5a;
    }}

    .bottom-stack {{
      pointer-events: none;
      position: fixed;
      right: 72px;
      bottom: 18px;
      z-index: 640;
      display: grid;
      justify-items: end;
      gap: 7px;
      width: min(330px, calc(100vw - var(--sidebar-width) - 108px));
      transition: width 180ms ease, right 180ms ease, transform 180ms ease;
    }}

    body.analysis-open .bottom-stack {{
      width: min(310px, max(220px, calc(100vw - var(--sidebar-analysis-width) - 108px)));
    }}

    body.sidebar-collapsed .bottom-stack {{
      width: min(330px, calc(100vw - 124px));
    }}

    body.legend-collapsed .bottom-stack {{
      width: 44px;
    }}

    .legend {{
      pointer-events: auto;
      position: relative;
      z-index: 660;
      width: 100%;
      padding: 10px 11px;
      display: grid;
      gap: 6px;
      transition: padding 180ms ease, min-height 180ms ease;
    }}

    .legend-header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }}

    .legend h3 {{
      margin: 0;
      font-size: 13px;
      line-height: 1.1;
    }}

    .legend-title-group {{
      display: flex;
      align-items: center;
      gap: 8px;
      min-width: 0;
    }}

    .north-arrow {{
      width: 24px;
      min-width: 24px;
      height: 32px;
      display: grid;
      justify-items: center;
      align-content: center;
      gap: 0;
      color: var(--ink);
      font-weight: 950;
      line-height: 1;
    }}

    .north-arrow span {{
      font-size: 9px;
      letter-spacing: 0;
    }}

    .north-arrow::after {{
      content: "▲";
      margin-top: -1px;
      color: var(--green);
      font-size: 17px;
      text-shadow: 0 1px 0 rgba(255, 255, 255, 0.9);
    }}

    .legend-toggle {{
      width: 25px;
      min-width: 25px;
      height: 25px;
      min-height: 25px;
      padding: 0;
      display: grid;
      place-items: center;
      border-radius: 8px;
      background: rgba(23, 35, 34, 0.06);
      color: var(--muted);
      font-size: 14px;
      font-weight: 900;
    }}

    body.legend-collapsed .legend {{
      min-height: 44px;
      padding: 8px;
      place-items: center;
    }}

    body.legend-collapsed .legend h3,
    body.legend-collapsed .legend .gradient,
    body.legend-collapsed .legend .legend-scale,
    body.legend-collapsed .legend .legend-row,
    body.legend-collapsed .statusbar {{
      display: none;
    }}

    body.legend-collapsed .legend-toggle {{
      transform: rotate(180deg);
    }}

    .gradient {{
      height: 8px;
      border-radius: 999px;
      border: 1px solid rgba(23, 35, 34, 0.14);
      background: linear-gradient(90deg, rgba(181, 83, 70, 0.9), rgba(182, 121, 24, 0.84), rgba(47, 140, 141, 0.56), rgba(46, 125, 91, 0.82));
    }}

    .legend-row,
    .legend-scale {{
      display: flex;
      align-items: center;
      gap: 8px;
      color: var(--muted);
      font-size: 11px;
      line-height: 1.25;
    }}

    .legend-scale {{
      justify-content: space-between;
    }}

    .legend-dot {{
      width: 9px;
      height: 9px;
      border-radius: 999px;
      background: var(--dot);
      box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.82), 0 0 0 3px rgba(23, 35, 34, 0.14);
      flex: 0 0 auto;
    }}

    .legend-line {{
      width: 25px;
      height: 0;
      border-top: 2px solid var(--line-color);
      flex: 0 0 auto;
    }}

    .statusbar {{
      pointer-events: auto;
      width: 100%;
      min-height: 32px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 7px 10px;
      color: var(--muted);
      font-size: 10px;
    }}

    .zoom-slider-control {{
      position: fixed;
      right: 18px;
      top: 50%;
      z-index: 610;
      width: 44px;
      min-height: 260px;
      padding: 12px 8px;
      display: grid;
      grid-template-rows: 1fr auto;
      justify-items: center;
      gap: 8px;
      transform: translateY(-50%);
      pointer-events: auto;
    }}

    .zoom-slider-control input[type="range"] {{
      width: 24px;
      height: 220px;
      writing-mode: vertical-lr;
      direction: rtl;
      -webkit-appearance: slider-vertical;
      accent-color: var(--green);
    }}

    .zoom-slider-value {{
      min-width: 26px;
      min-height: 26px;
      display: grid;
      place-items: center;
      border-radius: 999px;
      background: rgba(23, 35, 34, 0.08);
      color: var(--ink);
      font-size: 11px;
      font-weight: 900;
    }}

    @media (max-width: 1180px) {{
      :root {{
        --sidebar-width: clamp(440px, 38vw, 520px);
        --sidebar-analysis-width: min(calc(100vw - 42px), 1060px);
      }}

      .app-shell {{ grid-template-columns: var(--sidebar-width) minmax(0, 1fr); }}
      body.analysis-open .app-shell {{ grid-template-columns: var(--sidebar-analysis-width) minmax(0, 1fr); }}
      .sidebar-toggle {{ left: calc(14px + var(--sidebar-width)); }}
      body.analysis-open .sidebar-toggle {{ left: calc(14px + var(--sidebar-analysis-width)); }}
      .top-tools {{
        left: calc(14px + var(--sidebar-width) + var(--sidebar-gap));
        width: clamp(280px, 30vw, 360px);
      }}
      body.analysis-open .top-tools {{
        display: none;
      }}
      body.analysis-open .bottom-stack {{
        display: none;
      }}
      body.analysis-open .analysis-body,
      body.analysis-open .analysis-panel {{
        grid-template-columns: 1fr;
      }}
      body.sidebar-collapsed .top-tools {{
        left: 50%;
        width: min(430px, calc(100vw - 48px));
        transform: translateX(-50%);
      }}
      .bottom-stack {{
        right: 66px;
        width: min(300px, calc(100vw - 520px));
      }}
    }}

    @media (max-width: 720px) {{
      html,
      body {{
        height: auto;
        min-height: 100%;
        overflow: auto;
        background: #edf3f1;
      }}

      #map {{
        position: relative;
        height: 62vh;
        min-height: 420px;
        width: 100%;
      }}

      .app-shell {{
        position: relative;
        inset: auto;
        z-index: 5;
        grid-template-columns: 1fr;
        gap: 10px;
        padding: 10px;
      }}

      body.analysis-open .app-shell {{
        grid-template-columns: 1fr;
      }}

      .sidebar {{
        width: calc(100vw - 20px);
        max-width: calc(100vw - 20px);
        max-height: none;
        overflow: visible;
        grid-template-rows: auto auto auto auto auto;
      }}

      .brand-metrics,
      .metric-grid,
      .selected-actions,
      .export-actions {{
        grid-template-columns: 1fr;
      }}

      .marker-mode-control {{
        align-items: flex-start;
        flex-direction: column;
      }}

      .brand-row {{
        grid-template-columns: 1fr;
      }}

      .brand-actions {{
        justify-content: space-between;
      }}

      .map-style-control {{
        align-items: flex-start;
        flex-direction: column;
      }}

      .map-style-control select,
      .marker-mode-control select {{
        width: 100%;
        max-width: none;
      }}

      .panel-main {{
        max-height: none;
        overflow: visible;
      }}

      .analysis-body,
      .analysis-panel {{
        grid-template-columns: 1fr !important;
      }}

      .scenario-workbench {{
        position: static !important;
      }}

      .sidebar-toggle,
      .top-tools,
      .bottom-stack,
      .zoom-slider-control {{
        display: none;
      }}

      .bar-row,
      .weight-row,
      .scenario-row {{
        grid-template-columns: 1fr;
        gap: 5px;
      }}

      .scenario-actions {{
        grid-template-columns: 1fr;
      }}

      .end-use-control {{
        grid-template-columns: 1fr;
      }}

      .end-use-control select {{
        min-width: 0;
      }}

      .scenario-row input[type="range"],
      .weight-row input[type="range"] {{
        min-width: 0;
      }}
    }}
  </style>
</head>
<body>
  <div id="map"></div>
  <button id="sidebarToggle" class="sidebar-toggle" type="button" aria-label="Hide sidebar" aria-expanded="true">&lt;</button>

  <div class="app-shell">
    <aside class="sidebar">
      <header class="brand">
        <div class="brand-row">
          <div class="eyebrow"><span class="pulse"></span><span id="brandKicker">Energy Trade GIS Screening</span></div>
          <div class="brand-actions">
            <label class="language-control language-switch" for="languageSelect">
              <span id="languageLabel">Language</span>
              <select id="languageSelect" aria-label="Language">
                <option value="en" selected>English</option>
                <option value="zh">中文</option>
              </select>
            </label>
            <button class="icon-button" id="compactPanel" type="button" title="Compact panel" aria-label="Compact panel">Compact</button>
          </div>
        </div>
        <h1 id="appTitle">Green Ammonia Trade Corridor Simulator</h1>
        <div class="brand-metrics">
          <div class="metric-chip"><span id="lowestCostLabel">Lowest green premium</span><strong id="lowestCostValue">{best_premium_label}/tNH3</strong></div>
          <div class="metric-chip"><span id="topFeasibilityLabel">Smallest power gap</span><strong id="topFeasibilityValue">{best_power_gap_label}/MWh</strong></div>
        </div>
      </header>

      <label class="marker-mode-control" for="markerModeSelect">
        <span id="corridorModeLabel">Corridor mode</span>
        <select id="markerModeSelect" aria-label="Corridor mode">
          <option value="all" selected>All visible corridors</option>
          <option value="selected">Selected corridor only</option>
        </select>
      </label>

      <div class="panel-main">
        <section class="section accordion is-open" id="corridorPanel">
          <button class="accordion-summary" type="button" aria-controls="corridorPanelContent" aria-expanded="true">
            <span class="accordion-title" id="corridorPanelTitle">Trade corridors</span>
            <span class="accordion-value" id="corridorPanelValue">14 ranked</span>
            <span class="accordion-chevron">v</span>
          </button>
          <div class="accordion-content" id="corridorPanelContent">
            <ol id="corridorList" class="corridor-list"></ol>
          </div>
        </section>

        <section class="section accordion is-open" id="selectedPanel">
          <button class="accordion-summary" type="button" aria-controls="selectedPanelContent" aria-expanded="true">
            <span class="accordion-title" id="selectedPanelTitle">Corridor analysis</span>
            <span class="accordion-value" id="selectedPanelValue">details</span>
            <span class="accordion-chevron">v</span>
          </button>
          <div class="accordion-content" id="selectedPanelContent">
            <div class="analysis-workbench">
              <div id="selectedCorridorDetail" class="selected-corridor"></div>
              <div class="analysis-body">
                <div id="analysisPanel" class="analysis-panel"></div>
                <aside class="scenario-workbench" aria-labelledby="scenarioPanelTitle">
                  <div class="scenario-workbench-header">
                    <h4 id="scenarioPanelTitle">Scenario sensitivity</h4>
                    <span id="scenarioPanelValue">base case</span>
                  </div>
                  <div class="scenario-controls" id="scenarioControls"></div>
                </aside>
              </div>
            </div>
          </div>
        </section>

        <section class="section accordion" id="otherPanel">
          <button class="accordion-summary" type="button" aria-controls="otherPanelContent" aria-expanded="false">
            <span class="accordion-title" id="otherPanelTitle">Other</span>
            <span class="accordion-value" id="otherPanelValue">selection + sources</span>
            <span class="accordion-chevron">v</span>
          </button>
          <div class="accordion-content" id="otherPanelContent">
            <div class="other-content">
              <section class="other-block">
                <h4 id="otherSettingsTitle">Display settings</h4>
                <label class="map-style-control" for="mapStyleSelect">
                  <span id="mapStyleLabel">Map style</span>
                  <select id="mapStyleSelect" aria-label="Map style">
                    <option value="flat" selected>Flat engineering</option>
                    <option value="light">Light atlas</option>
                    <option value="satellite">Satellite</option>
                  </select>
                </label>
              </section>
              <section class="other-block">
                <h4 id="otherCriteriaTitle">Screening criteria</h4>
                <ul id="criteriaList" class="criteria-list"></ul>
              </section>
              <section class="other-block">
                <h4 id="otherSelectionTitle">Why these corridors</h4>
                <p class="footer-description route-selection-note" id="selectionIntro">The map is curated around representative future international trade axes, not a complete announced-project pipeline.</p>
                <ul id="selectionList" class="method-list"></ul>
              </section>
              <section class="other-block">
                <h4 id="otherAssumptionsTitle">Cost assumptions</h4>
                <table id="assumptionTable" class="assumption-table"></table>
              </section>
              <section class="other-block">
                <h4 id="otherMethodTitle">Method and data quality</h4>
                <ul id="methodList" class="method-list"></ul>
                <ul id="qualityList" class="quality-list"></ul>
                <div class="export-actions">
                  <button type="button" id="exportCsv">CSV</button>
                  <button type="button" id="exportJson">JSON</button>
                  <button type="button" id="exportMemo">Memo</button>
                </div>
              </section>
              <section class="other-block">
                <h4 id="aboutFooterTitle">About this simulator</h4>
                <p class="footer-description" id="aboutText">Screening-level Power-to-X trade corridor model for comparing green ammonia export and import opportunities. Not an investment decision tool.</p>
              </section>
              <section class="other-block">
                <h4 id="sourcesFooterTitle">Sources</h4>
                <div class="generated-line"><span id="generatedLabel">Generated</span>: <span id="generatedAt"></span></div>
                <ul id="sourceList" class="source-list"></ul>
              </section>
              <section class="other-block">
                <h4 id="lineageFooterTitle">Data lineage</h4>
                <div id="lineageTable" class="lineage-table"></div>
              </section>
            </div>
          </div>
        </section>
      </div>
    </aside>

    <section class="floating">
      <div class="top-tools">
        <div class="search-title">
          <strong id="floatingTitle">All green ammonia corridors</strong>
          <span id="floatingSubtitle">Delivered cost, shipping distance and composite feasibility score</span>
        </div>
        <div class="view-actions">
          <button class="icon-button" id="resetView" type="button" title="Reset map view" aria-label="Reset map view">Home</button>
          <button class="icon-button" id="expandPanel" type="button" title="Expand analysis panel" aria-label="Expand analysis panel">Analysis</button>
        </div>
      </div>

      <div class="bottom-stack">
        <div class="legend">
          <div class="legend-header">
            <div class="legend-title-group">
              <span class="north-arrow" aria-label="North"><span>N</span></span>
              <h3 id="legendTitle">Legend</h3>
            </div>
            <button class="legend-toggle" id="legendToggle" type="button" title="Collapse legend" aria-label="Collapse legend">›</button>
          </div>
          <div class="gradient" aria-hidden="true"></div>
          <div class="legend-scale"><span id="legendLow">Lower score</span><span id="legendHigh">Higher score</span></div>
          <div class="legend-row"><span class="legend-dot" style="--dot:var(--green)"></span><span id="legendExport">Export nodes</span></div>
          <div class="legend-row"><span class="legend-dot" style="--dot:var(--amber)"></span><span id="legendImport">Import nodes</span></div>
          <div class="legend-row"><span class="legend-line" style="--line-color:var(--teal)"></span><span id="legendRoute">Trade routes colored by feasibility score</span></div>
        </div>
        <div class="statusbar">
          <span id="coordsReadout">Hover map for coordinates</span>
          <span id="sourceReadout">Fallback dataset with optional online metadata</span>
        </div>
      </div>
    </section>
  </div>

  <div class="zoom-slider-control" aria-label="Zoom control">
    <input id="zoomRange" type="range" min="2" max="6" step="0.1" value="2.2" aria-label="Map zoom">
    <div id="zoomValue" class="zoom-slider-value">2.2</div>
  </div>

  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script>
    const APP_DATA = {app_json};

    const corridors = APP_DATA.corridors || [];
    const weights = APP_DATA.weights || [];
    const assumptions = APP_DATA.assumptions || {{}};
    const weightState = Object.fromEntries(weights.map(weight => [weight.key, Number(weight.weight || 0)]));
    const baseScenario = {{
      electricityMultiplier: 100,
      shippingCost: Number(assumptions.shippingUsdPerTonneNh3Per1000km || 18),
      electrolyserKwh: Number(assumptions.electrolyserKwhPerKgH2 || 52),
      routeMultiplier: 1,
      crackingCost: Number(assumptions.crackingUsdPerKgH2 || 1.2),
      carbonPrice: Number(assumptions.defaultCarbonPriceUsdPerTco2 || 100),
      greyNh3Cost: 430,
      powerEfficiency: Number(assumptions.ammoniaPowerGenerationEfficiency || 0.42),
      powerBenchmark: 165,
      generationOm: Number(assumptions.ammoniaPowerVariableOmUsdPerMwh || 12),
      noxAdder: Number(assumptions.ammoniaPowerNoxRetrofitAdderUsdPerMwh || 8)
    }};
    const scenarioState = {{ ...baseScenario }};
    const scenarioDefs = [
      {{ key: "electricityMultiplier", labelKey: "scenarioElectricity", unitKey: "scenarioElectricityUnit", min: 50, max: 160, step: 1 }},
      {{ key: "carbonPrice", labelKey: "scenarioCarbonPrice", unitKey: "scenarioCarbonPriceUnit", min: 0, max: 250, step: 5 }},
      {{ key: "electrolyserKwh", labelKey: "scenarioEfficiency", unitKey: "scenarioEfficiencyUnit", min: 42, max: 65, step: 0.5 }},
      {{ key: "powerBenchmark", labelKey: "scenarioPowerBenchmark", unitKey: "scenarioPowerBenchmarkUnit", min: 60, max: 280, step: 5 }},
      {{ key: "shippingCost", labelKey: "scenarioShipping", unitKey: "scenarioShippingUnit", min: 5, max: 45, step: 1 }}
    ];
    const endUseScenarios = [
      {{
        key: "portfolio",
        labelKey: "endUsePortfolio",
        noteKey: "endUsePortfolioNote",
        componentAdjustments: {{}},
        useCrackedHydrogenCost: false
      }},
      {{
        key: "fertiliser",
        labelKey: "endUseFertiliser",
        noteKey: "endUseFertiliserNote",
        componentAdjustments: {{ demandMarket: 4, portReadiness: 2 }},
        useCrackedHydrogenCost: false
      }},
      {{
        key: "marineFuel",
        labelKey: "endUseMarineFuel",
        noteKey: "endUseMarineFuelNote",
        componentAdjustments: {{ demandMarket: 3, portReadiness: 5, policyInfrastructure: 2 }},
        useCrackedHydrogenCost: false
      }},
      {{
        key: "powerGeneration",
        labelKey: "endUsePowerGeneration",
        noteKey: "endUsePowerGenerationNote",
        componentAdjustments: {{ demandMarket: 2, policyInfrastructure: 5 }},
        useCrackedHydrogenCost: false
      }},
      {{
        key: "hydrogenCracking",
        labelKey: "endUseHydrogenCracking",
        noteKey: "endUseHydrogenCrackingNote",
        componentAdjustments: {{ demandMarket: 3, policyInfrastructure: 3 }},
        useCrackedHydrogenCost: true
      }}
    ];
    const modeDefs = {{
      "all": {{
        title: "All green ammonia corridors",
        subtitle: "Delivered cost, commodity premium and power-parity gap",
        label: "All corridors"
      }},
      "low-cost": {{
        title: "Lower delivered cost corridors",
        subtitle: "Routes below the current median delivered ammonia cost",
        label: "Low cost"
      }},
      "high-score": {{
        title: "High feasibility corridors",
        subtitle: "Routes with strong blended techno-economic and market readiness",
        label: "High score"
      }},
      "asia-demand": {{
        title: "Asia demand corridors",
        subtitle: "Japan and South Korea import routes",
        label: "Asia demand"
      }},
      "europe-demand": {{
        title: "Europe demand corridors",
        subtitle: "Northwest Europe, Germany and Netherlands import routes",
        label: "Europe demand"
      }},
      "h2-carrier": {{
        title: "Hydrogen carrier routes",
        subtitle: "Corridors where ammonia can support future hydrogen import strategies",
        label: "H2 carrier"
      }},
      "water-risk": {{
        title: "Water-stressed export hubs",
        subtitle: "Routes where desalination and water risk deserve early diligence",
        label: "Water stress"
      }}
    }};
    const costColors = {{
      h2Input: "#2e7d5b",
      haberBosch: "#5f7f8f",
      storageLoading: "#9a7b4f",
      shipping: "#b67918",
      importTerminal: "#7b8790"
    }};
    const costLabels = {{
      h2Input: "H2 input",
      haberBosch: "Haber-Bosch",
      storageLoading: "Storage/loading",
      shipping: "Shipping",
      importTerminal: "Import terminal"
    }};
    const tagLabels = {{
      "low-cost": "low cost",
      "high-score": "high score",
      "asia-demand": "Asia",
      "europe-demand": "Europe",
      "h2-carrier": "H2 carrier",
      "water-risk": "water stress"
    }};

    /*
      All presentation copy is centralized here so the language switch updates
      the interface consistently. The analytical data remains language-neutral:
      corridor names, costs, distances, and scores come from APP_DATA, while
      labels, instructions, and UI state text come from this object.
    */
    const copy = {{
      en: {{
        htmlLang: "en",
        title: "Green Ammonia Trade Corridor Simulator",
        brand: "Energy Trade GIS Screening",
        language: "Language",
        compact: "Compact",
        lowestCost: "Lowest green premium",
        topFeasibility: "Smallest power gap",
        corridorMode: "Corridor mode",
        allVisible: "All visible corridors",
        selectedOnly: "Selected corridor only",
        mapStyle: "Map style",
        flatEngineering: "Flat engineering",
        lightAtlas: "Light atlas",
        satellite: "Satellite",
        criteria: "Screening criteria",
        selection: "Why these corridors",
        selectionIntro: "The map is curated around representative future international trade axes, not a complete announced-project pipeline.",
        selectionItems: [
          "Australia -> East China completes the Northeast Asia comparison. It tests an Australia-to-coastal-China import case while domestic Chinese green ammonia supply competition remains outside this sea-trade screen.",
          "Oman -> Japan adds a Middle East-to-Northeast Asia diversification case beside the existing Middle East-to-Europe corridors.",
          "Namibia -> Northwest Europe adds an emerging Southern Africa export case for comparison with Morocco, Middle East, and Atlantic options serving Europe.",
          "Australia -> Singapore captures a shorter Asia-Pacific supply case aimed at port, power, and bunkering-hub use cases rather than only fertiliser or H2-carrier imports."
        ],
        corridors: "Trade corridors",
        selected: "Corridor analysis",
        model: "Scoring model",
        assumptions: "Cost assumptions",
        scenario: "Scenario sensitivity",
        corridorWord: "corridor",
        other: "Other",
        otherValue: "selection + sources",
        settings: "Display settings",
        advancedScoring: "Advanced scoring",
        insight: "Feasibility thesis",
        insightValue: "carrier view",
        lowestCostRoute: "Lowest green-premium route",
        topScoreRoute: "Top carrier-viability route",
        mainCostDriver: "Main cost driver",
        keyRisk: "Key risk",
        dataSignal: "Live data signal",
        method: "Method and data quality",
        editable: "base case",
        baseCase: "base case",
        adjusted: "adjusted",
        screeningGrade: "screening-grade",
        about: "About this simulator",
        aboutText: "Screening-level Power-to-X trade corridor model for comparing green ammonia export and import opportunities. Not an investment decision tool.",
        sources: "Sources",
        generated: "Generated",
        home: "Home",
        analysis: "Analysis",
        legend: "Legend",
        lowerScore: "Farther from parity",
        higherScore: "Closer to parity",
        exportNodes: "Export nodes",
        importNodes: "Import nodes",
        routeLegend: "Trade routes colored by proximity to parity",
        coordsDefault: "Hover map for coordinates",
        lat: "Lat",
        lon: "Lon",
        sourceReadout: "Fallback dataset blended with live World Bank WDI proxies and disclosed benchmark sources",
        factors: "factors",
        weights: "weights",
        shown: "shown",
        details: "details",
        delivered: "delivered",
        distance: "Distance",
        deliveredCost: "Delivered cost",
        h2Equivalent: "H2 equivalent",
        score: "Parity status",
        endUse: "End-use",
        routeOnly: "Route only",
        costDetail: "Cost detail",
        copyMemo: "Copy memo",
        representativePorts: "Representative ports",
        mainEndUse: "Main end-use option",
        routeAssumption: "Route assumption",
        shippingBasis: "Shipping basis",
        mapGeometry: "Map geometry",
        waypoints: "waypoints",
        routeType: "Route type",
        canalUsed: "Canal",
        sailingDays: "Sailing days",
        routeConfidence: "Route confidence",
        source: "Source",
        deliveredCostBreakdown: "Delivered cost breakdown",
        benchmarkComparison: "Benchmark comparison",
        ammoniaCommodityParity: "Ammonia commodity parity",
        powerUseParity: "Power-use parity",
        endUseViability: "End-use viability",
        greenDelivered: "Green NH3 delivered",
        greyAmmonia: "Grey NH3 benchmark",
        carbonAdjustedGrey: "Carbon-adjusted grey NH3",
        blueAmmonia: "Blue NH3 benchmark",
        greenPremiumVsGrey: "Premium vs grey",
        greenPremiumVsCarbonAdjustedGrey: "Premium vs carbon-adjusted grey",
        greenPremiumVsBlue: "Premium vs blue",
        requiredCarbonPrice: "Carbon price for grey parity",
        ammoniaPowerCost: "NH3-to-power cost",
        cleanFirmPower: "Clean firm power benchmark",
        lngPower: "LNG-to-power benchmark",
        powerParityGap: "Gap vs clean firm",
        powerGapVsLng: "Gap vs LNG-to-power",
        breakEvenDeliveredNh3: "Break-even delivered NH3 for power parity",
        breakEvenPowerPricePower: "Break-even renewable power price for power parity",
        breakEvenPowerPriceGrey: "Break-even renewable power price for carbon-adjusted grey NH3 parity",
        bestFitEndUse: "Best-fit end-use",
        fertiliserViability: "Fertiliser / chemicals",
        marineFuelViability: "Marine fuel",
        powerGenerationViability: "Power generation",
        hydrogenCarrierViability: "Hydrogen carrier",
        benchmarkMethodNote: "Benchmark rows compare delivered green ammonia with conventional ammonia and with an implied ammonia-to-power cost. They are screening proxies, not price forecasts.",
        conclusionStatus: "Conclusion",
        competitiveStatus: "Competitive",
        nearParityStatus: "Near parity",
        premiumMarketStatus: "Premium market",
        notCompetitiveStatus: "Not yet competitive",
        statusCompetitiveNote: "At least one core benchmark is at or below parity under this scenario.",
        statusNearParityNote: "The route is not fully at parity, but the gap is small enough to discuss credible policy or technology pathways.",
        statusPremiumNote: "The route is better framed as a green-premium market, early offtake case, or policy-supported option.",
        statusNotCompetitiveNote: "The route remains far from commodity or power parity under this scenario.",
        coreCriteriaItems: [
          "Commodity parity: delivered green ammonia compared with grey, blue, and carbon-adjusted grey ammonia.",
          "Power parity: delivered green ammonia converted into USD/MWh and compared with LNG-to-power and clean-firm power benchmarks.",
          "Cost structure: H2 input, synthesis, storage/loading, shipping, and import terminal components.",
          "Evidence quality: representative maritime route assumptions plus disclosed benchmark and fallback datasets."
        ],
        feasibilityComponents: "Feasibility score components",
        scoreArchitecture: "Route-readiness score architecture",
        componentScores: "Component scores",
        economicScore: "Economic",
        readinessScore: "Readiness",
        strategicScore: "Strategic",
        h2Input: "H2 input",
        haberBosch: "Haber-Bosch",
        storageLoading: "Storage/loading",
        shipping: "Shipping",
        importTerminal: "Import terminal",
        endUseScenario: "End-use scenario",
        endUsePortfolio: "Portfolio / multi-use",
        endUsePortfolioNote: "Balanced view across fertiliser, marine fuel, power, and H2 carrier demand.",
        endUseFertiliser: "Fertiliser and chemicals",
        endUseFertiliserNote: "Adds demand and port-readiness credit where ammonia infrastructure has direct end-market fit.",
        endUseMarineFuel: "Marine fuel",
        endUseMarineFuelNote: "Adds port and policy credit for bunkering-oriented ammonia corridors.",
        endUsePowerGeneration: "Power generation",
        endUsePowerGenerationNote: "Adds policy credit where ammonia co-firing or dispatchable fuel use is strategic.",
        endUseHydrogenCracking: "Hydrogen cracking",
        endUseHydrogenCrackingNote: "Scores economics against cracked-H2 equivalent cost, including the cracking add-on.",
        scenarioElectricity: "Electricity price",
        scenarioElectricityUnit: "% of route base price",
        scenarioShipping: "Shipping cost",
        scenarioShippingUnit: "USD/tNH3 per 1,000 km",
        scenarioEfficiency: "Electrolyser efficiency",
        scenarioEfficiencyUnit: "kWh/kgH2",
        scenarioRoute: "Route multiplier",
        scenarioRouteUnit: "extra multiplier over corridor route proxy",
        scenarioCracking: "Cracking cost",
        scenarioCrackingUnit: "USD/kgH2 added after import",
        scenarioCarbonPrice: "Carbon price",
        scenarioCarbonPriceUnit: "USD/tCO2 applied to grey ammonia",
        scenarioGreyNh3: "Grey ammonia benchmark",
        scenarioGreyNh3Unit: "USD/tNH3 delivered",
        scenarioPowerEfficiency: "NH3 power efficiency",
        scenarioPowerEfficiencyUnit: "net electric efficiency",
        scenarioPowerBenchmark: "Clean firm power benchmark",
        scenarioPowerBenchmarkUnit: "USD/MWh",
        scenarioGenerationOm: "NH3 power O&M",
        scenarioGenerationOmUnit: "USD/MWh",
        scenarioNoxAdder: "NOx / retrofit adder",
        scenarioNoxAdderUnit: "USD/MWh",
        scenarioReset: "Reset",
        scenarioNote: "These five controls drive the headline conclusion: delivered green ammonia cost, commodity premium, carbon-price parity and ammonia-to-power gap. Detailed engineering assumptions remain documented under Other.",
        screeningRange: "Screening range",
        confidence: "Confidence",
        dataStatus: "Data signal",
        haversineDistance: "Haversine distance",
        seaOverHaversine: "sea / Haversine",
        lcohLabel: "LCOH USD/kgH2",
        powerPrice: "power USD/MWh",
        afterCracking: "after cracking USD/kgH2",
        portTo: "to",
        riskWater: "water stress",
        riskLongRoute: "long route",
        riskHighCost: "high cost",
        riskCracking: "cracking exposure",
        riskPortReady: "port-ready",
        riskShortRoute: "short route",
        noMaterialRisk: "no major screening red flag",
        exportNode: "Export node",
        importNode: "Import node",
        representativePort: "Representative port",
        bestDeliveredCost: "Best delivered cost",
        bestScore: "Best score",
        corridorsCount: "Corridors",
        bands: {{
          High: "High",
          Competitive: "Competitive",
          Watchlist: "Watchlist",
          "Early-stage": "Early-stage"
        }},
        leafletFallback: "Leaflet could not load.",
        leafletFallbackText: "The interface still contains the full corridor data, but the reference-style tiled map requires the Leaflet CDN.",
        sensitivityNote: "Score weights re-rank routes in-browser. Cost sensitivity is handled in the corridor analysis workbench.",
        dataLineage: "Data lineage",
        lineageRecords: "WDI records",
        lineageType: "Type",
        lineageFields: "Fields",
        memoTitle: "Green Ammonia Trade Corridor Simulator",
        memoSelected: "Selected corridor",
        memoPorts: "Ports",
        memoCaveat: "Screening caveat: Haversine distance and simplified engineering assumptions; not investment advice.",
        methodItems: APP_DATA.methodology || [],
        qualityNotes: [
          "Fallback corridor and export-region datasets are curated for transparent MVP execution.",
          "Online World Bank WDI indicators are used as national screening proxies; they do not replace project-specific due diligence.",
          "Representative sea-route distances are loaded from data/real_shipping_routes.csv when available; AIS-derived maritime routing remains a future extension.",
          "Map trade lines use representative maritime waypoints from data/shipping_route_geometries.json, so Suez, North Sea, Pacific, and Atlantic corridors are drawn as routed sea lanes rather than straight chords.",
          "Conventional ammonia and import-market power benchmarks are screening reference ranges, disclosed under Sources, and should be replaced with current contract or market data for investment-grade work.",
          "Cost assumptions are centralized in src/config.py; the scenario controls apply temporary in-browser sensitivity changes.",
          "This dashboard excludes taxes, EPC contingency, safety zoning, canal fees, port waiting time, vessel boil-off/fuel curves, and hourly renewable profiles."
        ],
        modes: {{
          "all": {{ label: "All corridors", title: "All green ammonia corridors", subtitle: "Delivered cost, commodity premium and power-parity gap" }},
          "low-cost": {{ label: "Low cost", title: "Lower delivered cost corridors", subtitle: "Routes below the current median delivered ammonia cost" }},
          "high-score": {{ label: "High score", title: "High feasibility corridors", subtitle: "Routes with strong blended techno-economic and market readiness" }},
          "asia-demand": {{ label: "Asia demand", title: "Asia demand corridors", subtitle: "Japan, South Korea, coastal China and Singapore import routes" }},
          "europe-demand": {{ label: "Europe demand", title: "Europe demand corridors", subtitle: "Northwest Europe, Germany and Netherlands import routes" }},
          "h2-carrier": {{ label: "H2 carrier", title: "Hydrogen carrier routes", subtitle: "Corridors where ammonia can support future hydrogen import strategies" }},
          "water-risk": {{ label: "Water stress", title: "Water-stressed export hubs", subtitle: "Routes where desalination and water risk deserve early diligence" }}
        }},
        tags: tagLabels,
        weightsCopy: {{
          renewableResource: ["Renewable resource", "Solar, wind, hydro, or hybrid renewable quality for low-cost green hydrogen production."],
          deliveredCost: ["Delivered cost", "Higher score for lower delivered green ammonia cost at the import terminal."],
          portReadiness: ["Port readiness", "Bulk liquid handling, ammonia experience, maritime access, and export/import terminal maturity."],
          demandMarket: ["Demand market", "Depth of import demand across fertiliser, chemicals, power, shipping fuel, and hydrogen carriers."],
          policyInfrastructure: ["Policy and infrastructure", "Policy alignment, hydrogen strategy maturity, certification readiness, and supporting infrastructure."],
          waterAvailability: ["Water availability", "Penalty-adjusted water availability for electrolysis and cooling, including desalination burden."],
          distance: ["Distance", "Higher score for shorter representative port-to-port shipping distance."]
        }}
      }},
      zh: {{
        htmlLang: "zh-CN",
        title: "绿色氨贸易走廊模拟器",
        brand: "能源贸易 GIS 筛查",
        language: "语言",
        compact: "收起",
        lowestCost: "最低绿氨溢价",
        topFeasibility: "最小发电差额",
        corridorMode: "走廊模式",
        allVisible: "显示所有走廊",
        selectedOnly: "仅显示选中走廊",
        mapStyle: "地图样式",
        flatEngineering: "工程地图",
        lightAtlas: "浅色地图",
        satellite: "卫星地图",
        criteria: "筛查指标",
        selection: "走廊选择原因",
        selectionIntro: "地图展示的是具有代表性的未来国际贸易轴线，而不是全部已宣布项目的完整清单。",
        selectionItems: [
          "澳大利亚 -> 中国东部 补全东北亚对照，用于测试澳大利亚出口至中国沿海需求端的进口情景；中国本土绿氨供给竞争留待后续单独分析。",
          "阿曼 -> 日本 在现有中东至欧洲走廊之外，补充一条中东至东北亚的供应多元化情景。",
          "纳米比亚 -> 西北欧 加入南部非洲新兴出口案例，便于与摩洛哥、中东和大西洋欧洲供给选项比较。",
          "澳大利亚 -> 新加坡 展示更短的亚太供应路径及港口、发电、氨加注枢纽用途，使项目不只围绕化肥和氢载体进口。"
        ],
        corridors: "贸易走廊",
        selected: "走廊分析",
        model: "评分模型",
        assumptions: "成本假设",
        scenario: "情景敏感性",
        corridorWord: "走廊",
        other: "其他",
        otherValue: "设置与来源",
        settings: "显示设置",
        advancedScoring: "高级评分",
        insight: "可行性论证",
        insightValue: "能源载体视图",
        lowestCostRoute: "最低绿氨溢价路线",
        topScoreRoute: "最高载体可行性路线",
        mainCostDriver: "主要成本驱动",
        keyRisk: "关键风险",
        dataSignal: "实时数据信号",
        method: "方法与数据质量",
        editable: "基准情景",
        baseCase: "基准",
        adjusted: "已调整",
        screeningGrade: "筛查级",
        about: "关于本模拟器",
        aboutText: "用于比较绿色氨出口与进口机会的 Power-to-X 贸易走廊早期筛查模型。不可作为投资决策依据。",
        sources: "数据来源",
        generated: "生成时间",
        home: "复位",
        analysis: "分析",
        legend: "图例",
        lowerScore: "距离平价较远",
        higherScore: "更接近平价",
        exportNodes: "出口节点",
        importNodes: "进口节点",
        routeLegend: "贸易路线颜色代表接近平价程度",
        coordsDefault: "悬停地图查看坐标",
        lat: "纬度",
        lon: "经度",
        sourceReadout: "后备数据集，并在可用时融合 World Bank WDI 在线代理指标与已披露基准来源",
        factors: "项指标",
        weights: "项权重",
        shown: "显示",
        details: "详情",
        delivered: "到岸",
        distance: "距离",
        deliveredCost: "到岸成本",
        h2Equivalent: "氢等价",
        score: "平价状态",
        endUse: "终端用途",
        routeOnly: "仅此路线",
        costDetail: "成本明细",
        copyMemo: "导出摘要",
        representativePorts: "代表港口",
        mainEndUse: "主要终端用途",
        routeAssumption: "航线假设",
        shippingBasis: "海运距离依据",
        mapGeometry: "地图航线几何",
        waypoints: "个航点",
        routeType: "航线类型",
        canalUsed: "运河",
        sailingDays: "航行天数",
        routeConfidence: "航线置信度",
        source: "来源",
        deliveredCostBreakdown: "到岸成本拆分",
        benchmarkComparison: "基准对比",
        ammoniaCommodityParity: "氨商品平价",
        powerUseParity: "发电用途平价",
        endUseViability: "终端用途可行性",
        greenDelivered: "绿氨到岸成本",
        greyAmmonia: "灰氨基准",
        carbonAdjustedGrey: "含碳价灰氨",
        blueAmmonia: "蓝氨基准",
        greenPremiumVsGrey: "相对灰氨溢价",
        greenPremiumVsCarbonAdjustedGrey: "相对含碳价灰氨溢价",
        greenPremiumVsBlue: "相对蓝氨溢价",
        requiredCarbonPrice: "灰氨平价所需碳价",
        ammoniaPowerCost: "氨发电成本",
        cleanFirmPower: "清洁可调度电力基准",
        lngPower: "LNG 发电基准",
        powerParityGap: "相对清洁可调度电力差额",
        powerGapVsLng: "相对 LNG 发电差额",
        breakEvenDeliveredNh3: "发电平价所需绿氨到岸成本",
        breakEvenPowerPricePower: "发电平价所需可再生电价",
        breakEvenPowerPriceGrey: "含碳价灰氨平价所需可再生电价",
        bestFitEndUse: "最匹配终端用途",
        fertiliserViability: "化肥 / 化工",
        marineFuelViability: "航运燃料",
        powerGenerationViability: "发电燃料",
        hydrogenCarrierViability: "氢载体",
        benchmarkMethodNote: "基准对比将绿氨到岸成本与传统氨、以及由绿氨折算的发电成本进行比较。这些是筛查代理值，不是价格预测。",
        conclusionStatus: "结论",
        competitiveStatus: "具竞争力",
        nearParityStatus: "接近平价",
        premiumMarketStatus: "绿色溢价市场",
        notCompetitiveStatus: "尚不具竞争力",
        statusCompetitiveNote: "在当前情景下，至少一个核心基准已经达到或低于平价。",
        statusNearParityNote: "尚未完全平价，但差距已经小到可以讨论政策或技术进步路径。",
        statusPremiumNote: "更适合表述为绿色溢价市场、早期采购或政策支持选项。",
        statusNotCompetitiveNote: "在当前情景下，距离商品平价或发电平价仍然较远。",
        coreCriteriaItems: [
          "商品平价：绿氨到岸成本与灰氨、蓝氨、含碳价灰氨比较。",
          "发电平价：将绿氨折算为 USD/MWh，并与 LNG 发电和清洁可调度电力基准比较。",
          "成本结构：氢输入、合成、储存/装船、海运和进口码头成本拆分。",
          "证据质量：代表性海运路线假设，以及已披露的基准和后备数据集。"
        ],
        feasibilityComponents: "可行性评分构成",
        scoreArchitecture: "路线成熟度评分结构",
        componentScores: "细分指标",
        economicScore: "经济性",
        readinessScore: "成熟度",
        strategicScore: "战略性",
        h2Input: "氢输入成本",
        haberBosch: "Haber-Bosch",
        storageLoading: "储存/装船",
        shipping: "海运",
        importTerminal: "进口码头",
        endUseScenario: "终端用途情景",
        endUsePortfolio: "组合用途",
        endUsePortfolioNote: "平衡考虑化肥、航运燃料、电力和氢载体需求。",
        endUseFertiliser: "化肥与化工",
        endUseFertiliserNote: "对直接氨消费市场和现有氨基础设施给予需求与港口成熟度加分。",
        endUseMarineFuel: "航运燃料",
        endUseMarineFuelNote: "对面向加注和燃料供应链的氨走廊给予港口和政策加分。",
        endUsePowerGeneration: "发电燃料",
        endUsePowerGenerationNote: "对氨掺烧或可调度燃料战略较强的市场给予政策加分。",
        endUseHydrogenCracking: "裂解制氢",
        endUseHydrogenCrackingNote: "经济性按裂解后的氢等价成本评分，并计入裂解附加成本。",
        scenarioElectricity: "电力价格",
        scenarioElectricityUnit: "各路线基准电价百分比",
        scenarioShipping: "海运成本",
        scenarioShippingUnit: "USD/tNH3 每 1,000 km",
        scenarioEfficiency: "电解槽效率",
        scenarioEfficiencyUnit: "kWh/kgH2",
        scenarioRoute: "航线倍率",
        scenarioRouteUnit: "在各走廊航线代理倍率上的额外倍率",
        scenarioCracking: "裂解成本",
        scenarioCrackingUnit: "进口后新增 USD/kgH2",
        scenarioCarbonPrice: "碳价",
        scenarioCarbonPriceUnit: "USD/tCO2，用于灰氨碳成本",
        scenarioGreyNh3: "灰氨基准",
        scenarioGreyNh3Unit: "USD/tNH3 到岸",
        scenarioPowerEfficiency: "氨发电效率",
        scenarioPowerEfficiencyUnit: "净发电效率",
        scenarioPowerBenchmark: "清洁可调度电力基准",
        scenarioPowerBenchmarkUnit: "USD/MWh",
        scenarioGenerationOm: "氨发电运维",
        scenarioGenerationOmUnit: "USD/MWh",
        scenarioNoxAdder: "NOx / 改造附加项",
        scenarioNoxAdderUnit: "USD/MWh",
        scenarioReset: "重置",
        scenarioNote: "这五个控件决定核心结论：绿氨到岸成本、商品溢价、碳价平价和氨发电差额。更细的工程假设保留在“其他”中说明。",
        screeningRange: "筛查区间",
        confidence: "置信度",
        dataStatus: "数据信号",
        haversineDistance: "Haversine 大圆距离",
        seaOverHaversine: "海运 / Haversine",
        lcohLabel: "LCOH USD/kgH2",
        powerPrice: "电价 USD/MWh",
        afterCracking: "裂解后 USD/kgH2",
        portTo: "至",
        riskWater: "水压力",
        riskLongRoute: "长距离",
        riskHighCost: "高成本",
        riskCracking: "裂解敏感",
        riskPortReady: "港口较成熟",
        riskShortRoute: "短距离",
        noMaterialRisk: "无显著筛查红旗",
        exportNode: "出口节点",
        importNode: "进口节点",
        representativePort: "代表港口",
        bestDeliveredCost: "最低到岸成本",
        bestScore: "最高评分",
        corridorsCount: "走廊数量",
        bands: {{
          High: "高",
          Competitive: "具竞争力",
          Watchlist: "观察名单",
          "Early-stage": "早期"
        }},
        leafletFallback: "Leaflet 未能加载。",
        leafletFallbackText: "界面仍包含完整走廊数据，但参考项目风格的瓦片地图需要 Leaflet CDN。",
        sensitivityNote: "评分权重会在浏览器端重新排序路线；成本敏感性由上方情景面板控制。",
        dataLineage: "数据血缘",
        lineageRecords: "WDI 记录",
        lineageType: "类型",
        lineageFields: "字段",
        memoTitle: "绿色氨贸易走廊模拟器",
        memoSelected: "选中走廊",
        memoPorts: "港口",
        memoCaveat: "筛查说明：距离采用 Haversine 近似，成本为简化工程假设；不可作为投资建议。",
        methodItems: [
          "这是用于比较绿色氨贸易走廊相对潜力的筛查级技术经济模型。",
          "海运距离从代表港口之间的 Haversine 大圆距离开始，并在可用时替换为 data/real_shipping_routes.csv 中的代表性海运路线距离。",
          "到岸成本包括金融化氢输入、Haber-Bosch 合成、储存/装船、按航线修正的海运和进口码头成本。",
          "可行性评分先拆成经济性、成熟度和战略性三层，再合成为 0-100 综合评分。",
          "地图航线是用于筛查展示的代表性海运航点，不是基于 AIS 的船舶轨迹，也不是导航航线。",
          "模型不能替代工程、航运、安全、许可或融资尽调，也不构成投资建议。"
        ],
        qualityNotes: [
          "后备走廊和出口区域数据集用于保证 MVP 可透明、稳定运行。",
          "World Bank WDI 在线指标作为国家级筛查代理变量使用，不能替代项目级尽调。",
          "当前优先使用代表性海运路线表；AIS/真实海运路径、港口等待时间和运河费用仍是后续扩展方向。",
          "地图上的贸易线使用 data/shipping_route_geometries.json 中的代表性海运航点，因此苏伊士、北海、太平洋和大西洋路线会按海上通道绘制，而不是两点直连。",
          "传统氨与进口市场电力基准属于筛查参考范围，已在数据来源中披露；投资级分析应替换为最新合同、现货或项目级市场数据。",
          "成本假设集中在 src/config.py；情景面板用于临时的浏览器端敏感性调整。",
          "本页面未纳入税费、EPC 预备费、安全分区、运河费用、港口等待时间、船舶燃料曲线和小时级可再生出力曲线。"
        ],
        modes: {{
          "all": {{ label: "全部走廊", title: "全部绿色氨走廊", subtitle: "到岸成本、商品溢价与发电平价差额" }},
          "low-cost": {{ label: "低成本", title: "较低到岸成本走廊", subtitle: "低于当前中位数到岸绿氨成本的路线" }},
          "high-score": {{ label: "高评分", title: "高可行性走廊", subtitle: "技术经济和市场成熟度综合表现较强的路线" }},
          "asia-demand": {{ label: "亚洲需求", title: "亚洲需求走廊", subtitle: "日本、韩国、中国沿海和新加坡进口路线" }},
          "europe-demand": {{ label: "欧洲需求", title: "欧洲需求走廊", subtitle: "西北欧、德国和荷兰进口路线" }},
          "h2-carrier": {{ label: "氢载体", title: "氢载体路线", subtitle: "可支撑未来氢进口战略的氨贸易走廊" }},
          "water-risk": {{ label: "水压力", title: "水资源压力出口枢纽", subtitle: "需要尽早评估淡化与水风险的路线" }}
        }},
        tags: {{
          "low-cost": "低成本",
          "high-score": "高评分",
          "asia-demand": "亚洲",
          "europe-demand": "欧洲",
          "h2-carrier": "氢载体",
          "water-risk": "水压力"
        }},
        corridorNames: {{
          AU_JP: "澳大利亚 -> 日本",
          AU_KR: "澳大利亚 -> 韩国",
          IN_ROT: "印度 -> 鹿特丹 / 西北欧",
          MA_ROT: "摩洛哥 -> 鹿特丹 / 西北欧",
          CL_JP: "智利 -> 日本",
          OM_NWE: "阿曼 -> 德国 / 荷兰",
          SA_EU: "沙特阿拉伯 -> 欧洲",
          SCT_DE: "苏格兰 / 北海 -> 德国",
          NO_DE: "挪威 -> 德国",
          BR_EU: "巴西 -> 欧洲",
          AU_ECN: "澳大利亚 -> 中国东部",
          OM_JP: "阿曼 -> 日本",
          NA_NWE: "纳米比亚 -> 鹿特丹 / 西北欧",
          AU_SG: "澳大利亚 -> 新加坡"
        }},
        corridorNotes: {{
          AU_JP: "可再生资源强，且具备成熟的大宗出口能力。",
          AU_KR: "与韩国氨掺烧和氢进口战略具有较强匹配度。",
          IN_ROT: "国内规模潜力高，但水压力和基础设施成熟度仍需重点评估。",
          MA_ROT: "面向欧洲的大西洋短航程路线，兼具较强太阳能和风能资源。",
          CL_JP: "可再生资源非常突出，但太平洋长距离运输和用水约束需要审慎核查。",
          OM_NWE: "太阳能资源强，正形成氢出口枢纽，但需要考虑淡化用水。",
          SA_EU: "Power-to-X 大规模布局潜力高，但用水和航线假设仍需验证。",
          SCT_DE: "由海上风电驱动，距离短，政策匹配度高。",
          NO_DE: "港口和政策成熟度较高，电价假设对成本敏感。",
          BR_EU: "可再生资源质量高，具备大西洋出口潜力，但基础设施仍需扩张。",
          AU_ECN: "用于对比中国沿海需求端的东北亚路线；中国本土绿氨供给竞争未纳入本次进口筛查。",
          OM_JP: "将阿曼出口枢纽假设与日本衍生品需求联系起来的中东至东北亚多元化路线。",
          NA_NWE: "用于比较可再生资源优势与项目、港口成熟度的南部非洲新兴出口路线。",
          AU_SG: "更短的亚太路线，突出氨加注、发电和进口能源枢纽用途。"
        }},
        locationNames: {{
          Australia: "澳大利亚",
          Japan: "日本",
          "South Korea": "韩国",
          India: "印度",
          "Rotterdam / Northwest Europe": "鹿特丹 / 西北欧",
          Morocco: "摩洛哥",
          Chile: "智利",
          Oman: "阿曼",
          "Germany / Netherlands": "德国 / 荷兰",
          "Saudi Arabia": "沙特阿拉伯",
          Europe: "欧洲",
          "Scotland / United Kingdom": "苏格兰 / 英国",
          Germany: "德国",
          Norway: "挪威",
          Brazil: "巴西",
          "East China": "中国东部",
          Namibia: "纳米比亚",
          Singapore: "新加坡"
        }},
        portNames: {{
          "Kobe/Osaka": "神户 / 大阪",
          Ulsan: "蔚山",
          Rotterdam: "鹿特丹",
          Yokohama: "横滨",
          Hamburg: "汉堡",
          "Ningbo-Zhoushan": "宁波舟山",
          Singapore: "新加坡"
        }},
        endUseTerms: {{
          "fertiliser": "化肥",
          "industrial feedstock": "工业原料",
          "marine fuel": "航运燃料",
          "hydrogen carrier": "氢载体",
          "power generation": "发电燃料",
          "balancing fuel": "平衡燃料",
          "power balancing": "电力平衡"
        }},
        routeTypes: {{
          "Pacific route via Indonesian approaches": "经印度尼西亚通道的太平洋路线",
          "Pacific route via Indonesian and Luzon approaches": "经印度尼西亚与吕宋通道的太平洋路线",
          "Arabian Sea to Northwest Europe": "阿拉伯海至西北欧路线",
          "Atlantic short-sea route": "大西洋近海路线",
          "Trans-Pacific long-haul route": "跨太平洋长距离路线",
          "Red Sea to Northwest Europe": "红海至西北欧路线",
          "North Sea short-sea route": "北海近海路线",
          "Atlantic route": "大西洋路线",
          "Arabian Sea to Japan via Malacca": "经马六甲的阿拉伯海至日本路线",
          "South Atlantic to Northwest Europe": "南大西洋至西北欧路线",
          "Indian Ocean to Singapore via Sunda approach": "经巽他通道的印度洋至新加坡路线"
        }},
        routeNotes: {{
          AU_JP: "Port Hedland 至日本关西的代表性海运距离；投资级分析应以有许可的海运路径 API 替换。",
          AU_KR: "Port Hedland 至蔚山的代表性海运距离；虽短于日本路线，仍需经过受约束的通道。",
          IN_ROT: "Mundra 至鹿特丹，经过亚丁湾与苏伊士的代表性路线；成本模型未计入运河费用。",
          MA_ROT: "Jorf Lasfar 至鹿特丹的大西洋筛查距离估算。",
          CL_JP: "Antofagasta 至横滨的长距离路线；天气和运营偏好会影响具体路径，因此置信度较低。",
          OM_NWE: "Duqm 至鹿特丹，经过亚丁湾与苏伊士的代表性路线；成本模型未计入运河费用。",
          SA_EU: "Duba / NEOM 至鹿特丹，经苏伊士；假设红海通行条件可用。",
          SCT_DE: "Aberdeen 至汉堡的北海距离估算；近海运输中港口等待时间可能与航行距离同样重要。",
          NO_DE: "Bergen 至汉堡的北海距离估算；近海运输中港口等待时间可能与航行距离同样重要。",
          BR_EU: "Pecem 至鹿特丹的大西洋筛查距离估算。",
          AU_ECN: "Port Hedland 至宁波舟山的代表性路线，用于中国沿海需求筛查；尽调阶段应替换为有许可的海运路径。",
          OM_JP: "Duqm 至横滨的代表性路线，经过印度洋、马六甲通道和西太平洋。",
          NA_NWE: "Walvis Bay 至鹿特丹的新兴纳米比亚出口路线估算；港口链条确定后应使用项目级海运路径。",
          AU_SG: "Port Hedland 至新加坡的代表性路线；筛查包含新加坡发电与加注用途。"
        }},
        dataBasis: {{
          haversine_with_default_multiplier: "Haversine 距离与默认航线倍率",
          representative_sea_route: "代表性海运路线距离",
          representative_maritime_waypoints: "代表性海运航点",
          start_end_fallback: "起终点回退连线"
        }},
        confidenceLabels: {{ High: "高", Medium: "中", Low: "低" }},
        canalLabels: {{ None: "无", "Suez Canal": "苏伊士运河" }},
        routeSourceNames: {{ "Curated maritime route benchmark for screening": "用于筛查的人工整理海运路线基准" }},
        lineageNames: {{
          "Curated fallback corridor dataset": "人工整理的后备走廊数据集",
          "Representative shipping route dataset": "代表性海运路线数据集",
          "Representative shipping route geometry": "代表性海运航线几何",
          "Conventional ammonia benchmark": "传统氨基准",
          "Import-market power benchmark": "进口市场电力基准",
          "World Bank WDI water stress": "World Bank WDI 水压力",
          "World Bank WDI renewable electricity output": "World Bank WDI 可再生电力产出",
          "World Bank WDI GDP current US$": "World Bank WDI 现价 GDP",
          "REST Countries": "REST Countries",
          "Route multiplier assumptions": "航线倍率假设"
        }},
        lineageTypes: {{
          "local fallback": "本地后备数据",
          "local route table": "本地航线表",
          "local waypoint geometry": "本地航点几何",
          "local benchmark table": "本地基准表",
          "online API + cache": "在线 API 与缓存",
          "screening assumption": "筛查假设"
        }},
        lineageFieldsMap: {{
          "ports": "港口",
          "coordinates": "坐标",
          "renewable electricity price": "可再生电力价格",
          "resource score": "资源评分",
          "port readiness": "港口成熟度",
          "policy score": "政策评分",
          "end-use label": "终端用途标签",
          "sea-route distance": "海运距离",
          "nautical miles": "海里",
          "canal used": "所用运河",
          "route type": "航线类型",
          "estimated days at 13 kn": "13 kn 航速下估算天数",
          "source confidence": "来源置信度",
          "map waypoints": "地图航点",
          "sea-lane passages": "海上通道",
          "canal/strait routing": "运河 / 海峡路径",
          "dateline-safe polyline geometry": "跨日期变更线安全折线几何",
          "grey ammonia delivered benchmark": "灰氨到岸基准",
          "blue ammonia delivered benchmark": "蓝氨到岸基准",
          "grey ammonia carbon intensity": "灰氨碳强度",
          "benchmark source note": "基准来源说明",
          "wholesale power benchmark": "批发电价基准",
          "industrial power benchmark": "工业电价基准",
          "LNG-to-power benchmark": "LNG 发电基准",
          "clean-firm power benchmark": "清洁可调度电力基准",
          "carbon price proxy": "碳价代理值",
          "exporter water-stress proxy": "出口端水压力代理指标",
          "exporter renewable-deployment proxy": "出口端可再生部署代理指标",
          "importer market-size proxy": "进口端市场规模代理指标",
          "country metadata": "国家元数据",
          "maritime route multiplier over Haversine": "相对 Haversine 的海运航线倍率"
        }},
        lineageCaveats: [
          "World Bank 指标是国家级代理变量，不能替代项目现场尽调。",
          "代表性海运路线是人工整理的筛查估算，尚不代表实时 AIS 轨迹或商业运价。",
          "地图折线以代表性海运航点展示更真实的路径形状，但不是导航海图。",
          "航线倍率仅作为 Haversine 距离的诊断指标保留，不能替代逐条航线的海运尽调。",
          "传统氨与电力市场基准是用于平价分析的筛查代理值，不是远期价格预测。",
          "港口成熟度、项目电价和政策评分在被专门数据集替换前仍属于人工整理假设。"
        ],
        weightsCopy: {{
          renewableResource: ["可再生资源", "用于低成本绿氢生产的太阳能、风能、水电或混合资源质量。"],
          deliveredCost: ["到岸成本", "进口端到岸绿氨成本越低，得分越高。"],
          portReadiness: ["港口成熟度", "散装液体处理、氨经验、海运通达性和进出口码头成熟度。"],
          demandMarket: ["需求市场", "化肥、化工、电力、航运燃料和氢载体等进口需求深度。"],
          policyInfrastructure: ["政策与基础设施", "政策匹配、氢能战略成熟度、认证准备和支撑基础设施。"],
          waterAvailability: ["水资源可用性", "考虑电解和冷却用水、淡化负担后的水资源可用性。"],
          distance: ["距离", "代表港口之间海运距离越短，得分越高。"]
        }}
      }}
    }};

    let currentLanguage = "en";
    let selectedMode = "all";
    let markerMode = "all";
    let endUseScenario = assumptions.defaultEndUseScenario || "portfolio";
    let selectedCorridorId = corridors[0]?.id || "";
    let map;
    let currentBaseLayer;
    let mapLayers;

    const mapElement = document.querySelector("#map");
    const languageSelect = document.querySelector("#languageSelect");
    const mapStyleSelect = document.querySelector("#mapStyleSelect");
    const markerModeSelect = document.querySelector("#markerModeSelect");
    const corridorList = document.querySelector("#corridorList");
    const selectedCorridorDetail = document.querySelector("#selectedCorridorDetail");
    const analysisPanel = document.querySelector("#analysisPanel");
    const scenarioControls = document.querySelector("#scenarioControls");
    const weightControls = document.querySelector("#weightControls");
    const criteriaList = document.querySelector("#criteriaList");
    const selectionList = document.querySelector("#selectionList");
    const methodList = document.querySelector("#methodList");
    const qualityList = document.querySelector("#qualityList");
    const sourceList = document.querySelector("#sourceList");
    const lineageTable = document.querySelector("#lineageTable");
    const assumptionTable = document.querySelector("#assumptionTable");
    const floatingTitle = document.querySelector("#floatingTitle");
    const floatingSubtitle = document.querySelector("#floatingSubtitle");
    const sidebarToggle = document.querySelector("#sidebarToggle");
    const legendToggle = document.querySelector("#legendToggle");
    const zoomRange = document.querySelector("#zoomRange");
    const zoomValue = document.querySelector("#zoomValue");

    function escapeHtml(value) {{
      return String(value ?? "").replace(/[&<>"']/g, (char) => ({{
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
      }}[char]));
    }}

    function linkifyText(value) {{
      const escaped = escapeHtml(value);
      return escaped.replace(/https?:\\/\\/[^\\s<]+/g, url => `<a href="${{url}}" target="_blank" rel="noopener noreferrer">${{url}}</a>`);
    }}

    function clamp(value, min, max) {{
      return Math.min(max, Math.max(min, value));
    }}

    function formatNumber(value, decimals = 0) {{
      const number = Number(value || 0);
      return number.toLocaleString("en-US", {{
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals
      }});
    }}

    function formatUsd(value, decimals = 0) {{
      return `$${{formatNumber(value, decimals)}}`;
    }}

    function formatSignedUsd(value, decimals = 0) {{
      const number = Number(value || 0);
      const sign = number > 0 ? "+" : number < 0 ? "-" : "";
      return `${{sign}}${{formatUsd(Math.abs(number), decimals)}}`;
    }}

    function formatSignedNumber(value, decimals = 0) {{
      const number = Number(value || 0);
      const sign = number > 0 ? "+" : "";
      return `${{sign}}${{formatNumber(number, decimals)}}`;
    }}

    function activeCopy() {{
      return copy[currentLanguage] || copy.en;
    }}

    /*
      The analytical payload stays in one language for stable CSV/JSON exports.
      These view helpers translate its human-facing labels only when the
      dashboard is switched to Chinese.
    */
    function localizedMapValue(mapKey, value) {{
      const raw = String(value ?? "");
      if (currentLanguage !== "zh") return raw;
      return activeCopy()[mapKey]?.[raw] || raw;
    }}

    function localizedCorridorName(corridor) {{
      if (!corridor) return "";
      if (currentLanguage !== "zh") return corridor.name || "";
      return activeCopy().corridorNames?.[corridor.id] || corridor.name || "";
    }}

    function localizedCorridorNote(corridor) {{
      if (!corridor) return "";
      if (currentLanguage !== "zh") return corridor.notes || "";
      return activeCopy().corridorNotes?.[corridor.id] || corridor.notes || "";
    }}

    function localizedLocationName(value) {{
      return localizedMapValue("locationNames", value);
    }}

    function localizedPortName(value) {{
      return localizedMapValue("portNames", value);
    }}

    function localizedEndUse(value) {{
      const raw = String(value ?? "");
      if (currentLanguage !== "zh") return raw;
      const dictionary = activeCopy().endUseTerms || {{}};
      return raw
        .split(";")
        .map(item => item.trim())
        .filter(Boolean)
        .map(item => dictionary[item.toLowerCase()] || item)
        .join("；");
    }}

    function localizedBestFitEndUse(value) {{
      const raw = String(value ?? "");
      if (currentLanguage !== "zh") return raw;
      const map = {{
        "Fertiliser / chemicals": activeCopy().fertiliserViability,
        "Marine fuel": activeCopy().marineFuelViability,
        "Power generation": activeCopy().powerGenerationViability,
        "Hydrogen carrier": activeCopy().hydrogenCarrierViability
      }};
      return map[raw] || localizedEndUse(raw);
    }}

    function localizedDataBasis(value) {{
      return localizedMapValue("dataBasis", value);
    }}

    function localizedRouteType(value) {{
      return localizedMapValue("routeTypes", value);
    }}

    function localizedRouteNote(corridor, value) {{
      if (currentLanguage !== "zh") return String(value ?? "");
      return activeCopy().routeNotes?.[corridor?.id] || String(value ?? "");
    }}

    function localizedRouteSourceName(value) {{
      return localizedMapValue("routeSourceNames", value);
    }}

    function localizedCanal(value) {{
      return localizedMapValue("canalLabels", value);
    }}

    function localizedConfidence(value) {{
      return localizedMapValue("confidenceLabels", value);
    }}

    function localizedOnlineDataStatus(value) {{
      const raw = String(value || "fallback only");
      if (currentLanguage !== "zh") return raw;
      if (raw.toLowerCase().includes("fallback only")) return "仅使用后备数据";
      return raw
        .split(";")
        .map(item => item.trim())
        .filter(Boolean)
        .map(item => {{
          if (item.startsWith("water stress ")) return `水压力 ${{item.slice("water stress ".length)}}`;
          if (item.startsWith("renewable electricity ")) return `可再生电力 ${{item.slice("renewable electricity ".length)}}`;
          if (item.startsWith("GDP ")) return `GDP ${{item.slice("GDP ".length)}}`;
          return item;
        }})
        .join("；");
    }}

    function localizedSourceNote(note) {{
      const raw = String(note ?? "");
      if (currentLanguage !== "zh") return raw;
      const exact = {{
        "Corridor ports, resource scores, policy scores, and readiness inputs use the curated fallback datasets in data/.": "走廊港口、资源评分、政策评分和成熟度输入使用 data/ 中人工整理的后备数据集。",
        "Shipping distance starts with Haversine geometry and is replaced by representative sea-route distance when a row exists in data/real_shipping_routes.csv.": "海运距离先以 Haversine 几何计算；当 data/real_shipping_routes.csv 中存在对应记录时，替换为代表性海运路线距离。",
        "Online country metadata fetch was skipped by user option.": "按用户选项跳过在线国家元数据获取。",
        "World Bank WDI indicator enrichment was skipped by user option.": "按用户选项跳过 World Bank WDI 指标增强。",
        "Online country metadata fetch was unavailable; dashboard used the local fallback corridor dataset.": "在线国家元数据不可用；页面使用本地后备走廊数据集。",
        "Online World Bank indicator enrichment unavailable; fallback scoring assumptions were used.": "在线 World Bank 指标增强不可用；评分使用后备假设。",
        "World Bank WDI indicators were blended as screening proxies: exporter water stress, exporter renewable electricity output, and importer GDP.": "World Bank WDI 指标作为筛查代理变量融合：出口端水压力、出口端可再生电力产出和进口端 GDP。",
        "Representative shipping route dataset was unavailable; model used Haversine distance with default route multipliers.": "代表性海运路线数据集不可用；模型使用 Haversine 距离和默认航线倍率。",
        "Corridors without a representative sea-route row fall back to Haversine distance with the default route multiplier.": "没有代表性海运路线记录的走廊会回退到 Haversine 距离和默认航线倍率。",
        "Representative route geometry was unavailable; the map fell back to start/end route lines.": "代表性航线几何不可用；地图回退为起终点连线。"
      }};
      if (exact[raw]) return exact[raw];
      if (raw.startsWith("Corridor selection context:")) return `走廊选择背景：IRENA 将欧洲与北非和中东、澳大利亚与亚洲市场置于全球氢贸易框架中：${{raw.slice(raw.lastIndexOf("https://"))}}`;
      if (raw.startsWith("Trade context:")) return raw.replace("Trade context:", "贸易背景：").replace("IEA notes ammonia dominates announced low-emissions hydrogen trade projects and Europe is a major target import market", "IEA 指出，已宣布的低排放氢贸易项目中氨占主导，且欧洲是重要目标进口市场");
      if (raw.startsWith("Singapore ammonia hub context:")) return raw.replace("Singapore ammonia hub context:", "新加坡氨枢纽背景：").replace("EMA and MPA are studying imported low- or zero-carbon ammonia for power generation and bunkering", "EMA 与 MPA 正研究进口低碳或零碳氨用于发电和加注");
      if (raw.startsWith("Conventional ammonia benchmark:")) return raw
        .replace("Conventional ammonia benchmark:", "传统氨基准：")
        .replace("(screening proxy)", "（筛查代理值）")
        .replace("Source:", "来源：")
        .replace("screening benchmark", "筛查基准")
        .replace("replace with current market data for diligence", "尽调阶段应替换为当前市场数据");
      if (raw.startsWith("Import-market power benchmark:")) return raw
        .replace("Import-market power benchmark:", "进口市场电力基准：")
        .replace("(screening proxy)", "（筛查代理值）")
        .replace("Source:", "来源：")
        .replace("screening benchmark", "筛查基准")
        .replace("replace with current market data for diligence", "尽调阶段应替换为当前市场数据");
      if (raw.startsWith("World Bank Indicators API:")) return raw.replace("World Bank Indicators API:", "World Bank 指标 API：");
      if (raw.startsWith("ER.H2O.FWST.ZS water stress:")) return raw.replace("ER.H2O.FWST.ZS water stress:", "ER.H2O.FWST.ZS 水压力：");
      if (raw.startsWith("EG.ELC.RNEW.ZS renewable electricity output:")) return raw.replace("EG.ELC.RNEW.ZS renewable electricity output:", "EG.ELC.RNEW.ZS 可再生电力产出：");
      if (raw.startsWith("NY.GDP.MKTP.CD GDP current US$:")) return raw.replace("NY.GDP.MKTP.CD GDP current US$:", "NY.GDP.MKTP.CD 现价 GDP：");
      if (raw.startsWith("REST Countries v3.1 country metadata:")) return raw.replace("REST Countries v3.1 country metadata:", "REST Countries v3.1 国家元数据：");
      const countries = raw.match(/^Fetched and cached country metadata for (\\d+) countries from Rest Countries API\\.$/);
      if (countries) return `已通过 Rest Countries API 获取并缓存 ${{countries[1]}} 个国家的元数据。`;
      const worldBank = raw.match(/^Fetched World Bank WDI indicator (.+) for (\\d+) corridor countries via (.+); (\\d+) country requests failed\\.$/);
      if (worldBank) return `通过 ${{worldBank[3]}} 获取 World Bank WDI 指标 ${{worldBank[1]}}：覆盖 ${{worldBank[2]}} 个走廊国家，失败请求 ${{worldBank[4]}} 个。`;
      const routeRows = raw.match(/^Loaded representative sea-route distances for (\\d+\\/\\d+) corridors from (.+); these are auditable route assumptions, not live AIS tracks\\.$/);
      if (routeRows) return `已从 ${{routeRows[2]}} 加载 ${{routeRows[1]}} 条走廊的代表性海运距离；它们是可审计的航线假设，不是实时 AIS 轨迹。`;
      const routeGeometry = raw.match(/^Loaded representative maritime waypoint geometries for (\\d+\\/\\d+) corridors from (.+)\\.$/);
      if (routeGeometry) return `已从 ${{routeGeometry[2]}} 加载 ${{routeGeometry[1]}} 条走廊的代表性海运航点几何。`;
      return raw;
    }}

    function localizedLineageFields(fields) {{
      const rawFields = Array.isArray(fields) ? fields : [];
      if (currentLanguage !== "zh") return rawFields.join(", ");
      const dictionary = activeCopy().lineageFieldsMap || {{}};
      return rawFields.map(field => dictionary[field] || field).join("，");
    }}

    function localizedLineageCaveats(caveats) {{
      if (currentLanguage !== "zh") return Array.isArray(caveats) ? caveats.join(" ") : "";
      return (activeCopy().lineageCaveats || []).join(" ");
    }}

    function localizedMode(modeKey) {{
      return activeCopy().modes?.[modeKey] || copy.en.modes[modeKey] || modeDefs[modeKey] || modeDefs.all;
    }}

    function localizedWeight(weight) {{
      const localized = activeCopy().weightsCopy?.[weight.key];
      if (!localized) return weight;
      return {{ ...weight, label: localized[0], description: localized[1] }};
    }}

    function localizedCostLabels() {{
      const text = activeCopy();
      return {{
        h2Input: text.h2Input,
        haberBosch: text.haberBosch,
        storageLoading: text.storageLoading,
        shipping: text.shipping,
        importTerminal: text.importTerminal
      }};
    }}

    function activeEndUseScenario() {{
      return endUseScenarios.find(item => item.key === endUseScenario) || endUseScenarios[0];
    }}

    function capitalRecoveryFactor(wacc, lifetimeYears) {{
      const rate = Number(wacc || 0);
      const years = Math.max(1, Number(lifetimeYears || 20));
      if (Math.abs(rate) < 1e-12) return 1 / years;
      return rate * (1 + rate) ** years / ((1 + rate) ** years - 1);
    }}

    function electrolyserCapexContribution(electrolyserKwh) {{
      const capacityFactor = Math.max(0.05, Number(assumptions.electrolyserCapacityFactor || 0.55));
      const annualH2KgPerKw = capacityFactor * 8760 / Math.max(1, Number(electrolyserKwh || 52));
      const crf = capitalRecoveryFactor(assumptions.projectWacc, assumptions.projectLifetimeYears);
      const capex = Number(assumptions.electrolyserCapexUsdPerKw || 0);
      const fixedOm = capex * Number(assumptions.electrolyserFixedOmPctCapexPerYear || 0);
      const stackAdder = Number(assumptions.electrolyserStackReplacementUsdPerKgH2 || 0);
      return ((capex * crf) + fixedOm) / annualH2KgPerKw + stackAdder;
    }}

    /*
      Scenario controls are intentionally client-side. The CSV fallback data and
      Python base-case calculations remain the audit trail; this function
      applies temporary browser assumptions so a user can test the economics of
      cheaper power, higher shipping cost, route detours, better electrolyser
      efficiency, or hydrogen cracking without re-running Python.
    */
    function scenarioCost(corridor) {{
      const h2KgPerTonne = Number(assumptions.h2KgPerTonneNh3 || 176.5);
      const electricityPrice = Number(corridor.electricityPrice || 0) * Number(scenarioState.electricityMultiplier || 100) / 100;
      const electrolyserKwh = Number(scenarioState.electrolyserKwh || assumptions.electrolyserKwhPerKgH2 || 52);
      const electricityCost = electricityPrice * electrolyserKwh / 1000;
      const lcoh = electricityCost
        + electrolyserCapexContribution(electrolyserKwh)
        + Number(assumptions.waterAndOmUsdPerKgH2 || 0);
      const h2Input = lcoh * h2KgPerTonne;
      const haberBosch = Number(assumptions.haberBoschUsdPerTonneNh3 || 0);
      const storageLoading = Number(assumptions.storageLoadingUsdPerTonneNh3 || 0);
      const baseRouteMultiplier = Number(corridor.routeMultiplierDefault || 1);
      const baseDistanceKm = Number(corridor.seaDistanceKm || corridor.effectiveDistanceKm || (Number(corridor.distanceKm || 0) * baseRouteMultiplier));
      const routeMultiplier = Number(scenarioState.routeMultiplier || 1);
      const effectiveDistanceKm = baseDistanceKm * routeMultiplier;
      const shipping = effectiveDistanceKm / 1000 * Number(scenarioState.shippingCost || assumptions.shippingUsdPerTonneNh3Per1000km || 0);
      const importTerminal = Number(assumptions.importTerminalUsdPerTonneNh3 || 0);
      const deliveredCost = h2Input + haberBosch + storageLoading + shipping + importTerminal;
      const h2EquivalentCost = deliveredCost / h2KgPerTonne;
      const h2AfterCracking = h2EquivalentCost + Number(scenarioState.crackingCost || 0);
      const uncertainty = screeningUncertainty(corridor, deliveredCost, effectiveDistanceKm);
      const commodity = corridor.commodityBenchmarks || {{}};
      const power = corridor.powerBenchmarks || {{}};
      const components = corridor.components || {{}};
      const greyBase = Number(commodity.greyNh3Delivered || 430);
      const blueBase = Number(commodity.blueNh3Delivered || 610);
      const defaultGrey = 430;
      const greyNh3Benchmark = Math.max(0, greyBase + (Number(scenarioState.greyNh3Cost || defaultGrey) - defaultGrey));
      const blueNh3Benchmark = Math.max(0, blueBase + (Number(scenarioState.greyNh3Cost || defaultGrey) - defaultGrey));
      const carbonBase = Number(power.marketCarbonPrice || assumptions.defaultCarbonPriceUsdPerTco2 || 100);
      const defaultCarbon = Number(assumptions.defaultCarbonPriceUsdPerTco2 || 100);
      const carbonPrice = Math.max(0, carbonBase + (Number(scenarioState.carbonPrice || defaultCarbon) - defaultCarbon));
      const greyCarbonIntensity = Number(commodity.greyCarbonIntensity || 2.4);
      const carbonAdjustedGrey = greyNh3Benchmark + carbonPrice * greyCarbonIntensity;
      const greenPremiumVsGrey = deliveredCost - greyNh3Benchmark;
      const greenPremiumVsCarbonAdjustedGrey = deliveredCost - carbonAdjustedGrey;
      const greenPremiumVsBlue = deliveredCost - blueNh3Benchmark;
      const carbonPriceRequiredForGreyParity = Math.max(greenPremiumVsGrey / Math.max(greyCarbonIntensity, 0.01), 0);
      const powerEfficiency = Number(scenarioState.powerEfficiency || assumptions.ammoniaPowerGenerationEfficiency || 0.42);
      const nh3LhvMwhPerTonne = Number(assumptions.nh3LhvMwhPerTonne || 5.17);
      const mwhElectricPerTonne = Math.max(nh3LhvMwhPerTonne * powerEfficiency, 0.01);
      const defaultPowerBenchmark = 165;
      const cleanFirmPowerBase = Number(power.cleanFirmPower || defaultPowerBenchmark);
      const cleanFirmPower = Math.max(0, cleanFirmPowerBase + (Number(scenarioState.powerBenchmark || defaultPowerBenchmark) - defaultPowerBenchmark));
      const lngPower = Number(power.lngPower || 115);
      const generationOm = Number(scenarioState.generationOm || assumptions.ammoniaPowerVariableOmUsdPerMwh || 0);
      const noxAdder = Number(scenarioState.noxAdder || assumptions.ammoniaPowerNoxRetrofitAdderUsdPerMwh || 0);
      const generationAdder = generationOm + noxAdder;
      const ammoniaPowerCost = deliveredCost / mwhElectricPerTonne + generationAdder;
      const powerGapVsCleanFirm = ammoniaPowerCost - cleanFirmPower;
      const powerGapVsLng = ammoniaPowerCost - lngPower;
      const breakEvenDeliveredNh3ForPowerParity = Math.max((cleanFirmPower - generationAdder) * mwhElectricPerTonne, 0);
      const breakEvenElectricityPrice = (targetDeliveredCost) => {{
        const capexPlusOm = electrolyserCapexContribution(electrolyserKwh) + Number(assumptions.waterAndOmUsdPerKgH2 || 0);
        const nonElectricCost = h2KgPerTonne * capexPlusOm + haberBosch + storageLoading + shipping + importTerminal;
        const targetElectricComponent = (Number(targetDeliveredCost || 0) - nonElectricCost) / h2KgPerTonne;
        return Math.max((targetElectricComponent * 1000) / Math.max(electrolyserKwh, 0.01), 0);
      }};
      const breakEvenPowerPriceForGreyParity = breakEvenElectricityPrice(carbonAdjustedGrey);
      const breakEvenPowerPriceForPowerParity = breakEvenElectricityPrice(breakEvenDeliveredNh3ForPowerParity);
      const commodityCompetitivenessScore = inverseLinearScore(
        greenPremiumVsCarbonAdjustedGrey,
        assumptions.greenPremiumScoreBestUsdPerTonneNh3 || -50,
        assumptions.greenPremiumScoreWorstUsdPerTonneNh3 || 500
      );
      const powerCompetitivenessScore = inverseLinearScore(
        powerGapVsCleanFirm,
        assumptions.powerGapScoreBestUsdPerMwh || -20,
        assumptions.powerGapScoreWorstUsdPerMwh || 260
      );
      const crackedHydrogenScore = inverseLinearScore(h2AfterCracking, 3.0, 7.0);
      const fertiliserViabilityScore = clamp(
        0.55 * commodityCompetitivenessScore
        + 0.25 * Number(components.demandMarket || 0)
        + 0.20 * Number(components.portReadiness || 0),
        0,
        100
      );
      const marineFuelViabilityScore = clamp(
        0.45 * commodityCompetitivenessScore
        + 0.25 * Number(components.portReadiness || 0)
        + 0.30 * Number(components.policyInfrastructure || 0),
        0,
        100
      );
      const powerGenerationViabilityScore = clamp(
        0.60 * powerCompetitivenessScore
        + 0.25 * Number(components.policyInfrastructure || 0)
        + 0.15 * Number(components.demandMarket || 0),
        0,
        100
      );
      const hydrogenCarrierViabilityScore = clamp(
        0.60 * crackedHydrogenScore
        + 0.25 * Number(components.policyInfrastructure || 0)
        + 0.15 * Number(components.demandMarket || 0),
        0,
        100
      );
      const endUseScores = {{
        "Fertiliser / chemicals": fertiliserViabilityScore,
        "Marine fuel": marineFuelViabilityScore,
        "Power generation": powerGenerationViabilityScore,
        "Hydrogen carrier": hydrogenCarrierViabilityScore
      }};
      const bestFitEndUse = Object.entries(endUseScores).sort((a, b) => b[1] - a[1])[0]?.[0] || "Fertiliser / chemicals";
      const energyCarrierViabilityScore = clamp(
        0.45 * commodityCompetitivenessScore
        + 0.40 * powerCompetitivenessScore
        + 0.15 * Number(components.policyInfrastructure || 0),
        0,
        100
      );

      return {{
        electricityPrice,
        electrolyserKwh,
        baseRouteMultiplier,
        baseDistanceKm,
        routeMultiplier,
        effectiveDistanceKm,
        lcoh,
        deliveredCost,
        rangeLow: deliveredCost * (1 - uncertainty),
        rangeHigh: deliveredCost * (1 + uncertainty),
        uncertaintyPct: uncertainty * 100,
        confidence: uncertainty <= 0.12 ? "High" : uncertainty <= 0.18 ? "Medium" : "Low",
        h2EquivalentCost,
        h2AfterCracking,
        carbonPrice,
        greyNh3Benchmark,
        blueNh3Benchmark,
        carbonAdjustedGrey,
        greyCarbonIntensity,
        greenPremiumVsGrey,
        greenPremiumVsCarbonAdjustedGrey,
        greenPremiumVsBlue,
        carbonPriceRequiredForGreyParity,
        powerEfficiency,
        nh3LhvMwhPerTonne,
        mwhElectricPerTonne,
        cleanFirmPower,
        lngPower,
        generationOm,
        noxAdder,
        generationAdder,
        ammoniaPowerCost,
        powerGapVsCleanFirm,
        powerGapVsLng,
        breakEvenDeliveredNh3ForPowerParity,
        breakEvenPowerPriceForGreyParity,
        breakEvenPowerPriceForPowerParity,
        commodityCompetitivenessScore,
        powerCompetitivenessScore,
        fertiliserViabilityScore,
        marineFuelViabilityScore,
        powerGenerationViabilityScore,
        hydrogenCarrierViabilityScore,
        energyCarrierViabilityScore,
        bestFitEndUse,
        costs: {{
          h2Input,
          haberBosch,
          storageLoading,
          shipping,
          importTerminal
        }}
      }};
    }}

    function screeningUncertainty(corridor, deliveredCost, effectiveDistanceKm) {{
      let uncertainty = 0.1;
      if ((corridor.onlineDataStatus || "").toLowerCase().includes("fallback only")) uncertainty += 0.04;
      if (effectiveDistanceKm > 10000) uncertainty += 0.03;
      if (Number(corridor.components?.portReadiness || 0) < 70) uncertainty += 0.025;
      if (deliveredCost > 800) uncertainty += 0.015;
      return clamp(uncertainty, 0.1, 0.24);
    }}

    function costDriver(corridor) {{
      const scenario = scenarioCost(corridor);
      const labels = localizedCostLabels();
      const entries = Object.entries(scenario.costs).sort((a, b) => Number(b[1]) - Number(a[1]));
      const [key, value] = entries[0] || ["h2Input", 0];
      const share = value / Math.max(Object.values(scenario.costs).reduce((sum, item) => sum + Number(item || 0), 0), 1);
      return `${{labels[key] || key}} (${{formatNumber(share * 100, 0)}}%)`;
    }}

    function riskTags(corridor) {{
      const text = activeCopy();
      const scenario = scenarioCost(corridor);
      const tags = [];
      const water = Number(corridor.components?.waterAvailability || 100);
      const port = Number(corridor.components?.portReadiness || 0);
      if (water < 40) tags.push({{ label: text.riskWater, tone: "risk" }});
      if (scenario.effectiveDistanceKm > 10000) tags.push({{ label: text.riskLongRoute, tone: "watch" }});
      else if (scenario.effectiveDistanceKm < 2500) tags.push({{ label: text.riskShortRoute, tone: "good" }});
      if (scenario.deliveredCost > 820) tags.push({{ label: text.riskHighCost, tone: "risk" }});
      if (scenario.h2AfterCracking > 5) tags.push({{ label: text.riskCracking, tone: "watch" }});
      if (port >= 80) tags.push({{ label: text.riskPortReady, tone: "good" }});
      if (!tags.length) tags.push({{ label: text.noMaterialRisk, tone: "good" }});
      return tags;
    }}

    function keyRiskText(corridor) {{
      const material = riskTags(corridor).find(tag => tag.tone === "risk") || riskTags(corridor).find(tag => tag.tone === "watch");
      return material?.label || activeCopy().noMaterialRisk;
    }}

    /*
      The cost and distance score components depend directly on scenario
      inputs, so they are recomputed here. Resource quality, port readiness,
      demand, policy, and water availability stay fixed unless the source data
      itself is changed in Python.
    */
    function inverseLinearScore(value, best, worst) {{
      const denominator = Number(worst) - Number(best);
      if (!Number.isFinite(denominator) || Math.abs(denominator) < 1e-9) return 0;
      return clamp(((Number(worst) - Number(value || 0)) / denominator) * 100, 0, 100);
    }}

    function scenarioComponents(corridor) {{
      const scenario = scenarioCost(corridor);
      const activeEndUse = activeEndUseScenario();
      const adjustments = activeEndUse.componentAdjustments || {{}};
      const components = {{
        ...corridor.components,
        deliveredCost: inverseLinearScore(
          activeEndUse.useCrackedHydrogenCost
            ? scenario.h2AfterCracking * Number(assumptions.h2KgPerTonneNh3 || 176.5)
            : scenario.deliveredCost,
          assumptions.deliveredCostScoreBestUsdPerTonneNh3 || 450,
          assumptions.deliveredCostScoreWorstUsdPerTonneNh3 || 1050
        ),
        distance: inverseLinearScore(
          scenario.effectiveDistanceKm,
          assumptions.distanceScoreBestKm || 500,
          assumptions.distanceScoreWorstKm || 20000
        )
      }};
      Object.entries(adjustments).forEach(([key, adjustment]) => {{
        components[key] = clamp(Number(components[key] || 0) + Number(adjustment || 0), 0, 100);
      }});
      return components;
    }}

    function scoreGroups(corridor) {{
      const components = scenarioComponents(corridor);
      return {{
        economic: 0.70 * Number(components.deliveredCost || 0) + 0.30 * Number(components.distance || 0),
        readiness:
          0.40 * Number(components.portReadiness || 0)
          + 0.35 * Number(components.policyInfrastructure || 0)
          + 0.25 * Number(components.waterAvailability || 0),
        strategic:
          0.55 * Number(components.demandMarket || 0)
          + 0.45 * Number(components.renewableResource || 0)
      }};
    }}

    function feasibilityBand(score) {{
      if (score >= 80) return "High";
      if (score >= 65) return "Competitive";
      if (score >= 50) return "Watchlist";
      return "Early-stage";
    }}

    function localizedBand(score) {{
      const key = feasibilityBand(score);
      return activeCopy().bands?.[key] || key;
    }}

    function medianScenarioDeliveredCost() {{
      const values = corridors
        .map(corridor => scenarioCost(corridor).deliveredCost)
        .sort((a, b) => a - b);
      if (!values.length) return 0;
      const midpoint = Math.floor(values.length / 2);
      return values.length % 2
        ? values[midpoint]
        : (values[midpoint - 1] + values[midpoint]) / 2;
    }}

    function isScenarioBaseCase() {{
      return endUseScenario === (assumptions.defaultEndUseScenario || "portfolio")
        && scenarioDefs.every(def => Math.abs(Number(scenarioState[def.key]) - Number(baseScenario[def.key])) < 0.0001);
    }}

    function scenarioDisplayValue(key, value) {{
      if (key === "electricityMultiplier") return `${{formatNumber(value, 0)}}%`;
      if (key === "shippingCost") return formatUsd(value, 0);
      if (key === "electrolyserKwh") return formatNumber(value, 1);
      if (key === "routeMultiplier") return `${{formatNumber(value, 2)}}x`;
      if (key === "crackingCost") return formatUsd(value, 2);
      if (key === "carbonPrice") return formatUsd(value, 0);
      if (key === "greyNh3Cost") return formatUsd(value, 0);
      if (key === "powerEfficiency") return `${{formatNumber(Number(value || 0) * 100, 0)}}%`;
      if (key === "powerBenchmark") return formatUsd(value, 0);
      if (key === "generationOm") return formatUsd(value, 0);
      if (key === "noxAdder") return formatUsd(value, 0);
      return formatNumber(value, 1);
    }}

    function updateScenarioPanelValue() {{
      document.querySelector("#scenarioPanelValue").textContent = isScenarioBaseCase()
        ? activeCopy().baseCase
        : activeCopy().adjusted;
    }}

    /*
      Convert the red-amber-teal score ramp used by Python into a browser-side
      function. This allows weight sliders to update colors without regenerating
      the HTML file.
    */
    function scoreColor(score, alpha = 1) {{
      const value = clamp(Number(score || 0), 0, 100);
      const stops = [
        [0, [166, 55, 58]],
        [50, [214, 145, 58]],
        [75, [73, 156, 133]],
        [100, [21, 115, 105]]
      ];
      for (let index = 0; index < stops.length; index += 1) {{
        const [stop, rgb] = stops[index];
        if (value <= stop) {{
          const [prevStop, prevRgb] = stops[Math.max(index - 1, 0)];
          const ratio = stop === prevStop ? 0 : (value - prevStop) / (stop - prevStop);
          const mixed = rgb.map((channel, channelIndex) => Math.round(prevRgb[channelIndex] + ratio * (channel - prevRgb[channelIndex])));
          return `rgba(${{mixed[0]}},${{mixed[1]}},${{mixed[2]}},${{alpha}})`;
        }}
      }}
      return `rgba(21,115,105,${{alpha}})`;
    }}

    /*
      Corridor cost bars use a separate color ramp from the feasibility-score map:
      low delivered cost is green/teal, while high delivered cost moves toward
      amber-red. This makes the embedded bars read as cost magnitude rather
      than as another score.
    */
    function costColorByRelative(relative, alpha = 0.92) {{
      const value = clamp(Number(relative || 0), 0, 1);
      const stops = [
        [0, [46, 125, 91]],
        [0.45, [47, 140, 141]],
        [0.72, [182, 121, 24]],
        [1, [181, 83, 70]]
      ];
      for (let index = 0; index < stops.length; index += 1) {{
        const [stop, rgb] = stops[index];
        if (value <= stop) {{
          const [prevStop, prevRgb] = stops[Math.max(index - 1, 0)];
          const ratio = stop === prevStop ? 0 : (value - prevStop) / (stop - prevStop);
          const mixed = rgb.map((channel, channelIndex) => Math.round(prevRgb[channelIndex] + ratio * (channel - prevRgb[channelIndex])));
          return `rgba(${{mixed[0]}},${{mixed[1]}},${{mixed[2]}},${{alpha}})`;
        }}
      }}
      return `rgba(181,83,70,${{alpha}})`;
    }}

    /*
      Score recalculation mirrors the Python weighted scoring model. The data
      payload stores the component scores, while the UI owns the current slider
      weights. This keeps sensitivity-style interaction client-side and fast.
    */
    function routeReadinessScore(corridor) {{
      const components = scenarioComponents(corridor);
      const totalWeight = Object.values(weightState).reduce((sum, value) => sum + Number(value || 0), 0) || 1;
      const weighted = weights.reduce((sum, weight) => {{
        const component = Number(components?.[weight.key] || 0);
        return sum + component * Number(weightState[weight.key] || 0);
      }}, 0);
      return Math.round((weighted / totalWeight) * 10) / 10;
    }}

    function coreParityScore(corridor) {{
      const scenario = scenarioCost(corridor);
      return Math.round((
        0.56 * Number(scenario.commodityCompetitivenessScore || 0)
        + 0.44 * Number(scenario.powerCompetitivenessScore || 0)
      ) * 10) / 10;
    }}

    function scoreCorridor(corridor) {{
      return coreParityScore(corridor);
    }}

    function parityStatus(corridor) {{
      const scenario = scenarioCost(corridor);
      const commodityGap = Number(scenario.greenPremiumVsCarbonAdjustedGrey || 0);
      const powerGap = Number(scenario.powerGapVsCleanFirm || 0);
      if (commodityGap <= 0 || powerGap <= 0) {{
        return {{ key: "competitive", label: activeCopy().competitiveStatus, note: activeCopy().statusCompetitiveNote, tone: "good" }};
      }}
      if (commodityGap <= 100 || powerGap <= 75) {{
        return {{ key: "near", label: activeCopy().nearParityStatus, note: activeCopy().statusNearParityNote, tone: "near" }};
      }}
      if (commodityGap <= 260 || powerGap <= 180) {{
        return {{ key: "premium", label: activeCopy().premiumMarketStatus, note: activeCopy().statusPremiumNote, tone: "watch" }};
      }}
      return {{ key: "notCompetitive", label: activeCopy().notCompetitiveStatus, note: activeCopy().statusNotCompetitiveNote, tone: "risk" }};
    }}

    function modeMatches(corridor) {{
      if (selectedMode === "all") return true;
      if (selectedMode === "low-cost") return scenarioCost(corridor).deliveredCost <= medianScenarioDeliveredCost();
      if (selectedMode === "high-score") return scoreCorridor(corridor) >= 75;
      return corridor.tags?.includes(selectedMode);
    }}

    function rankedCorridors(onlyActiveMode = true) {{
      return corridors
        .filter(corridor => !onlyActiveMode || modeMatches(corridor))
        .slice()
        .sort((a, b) => scenarioCost(a).deliveredCost - scenarioCost(b).deliveredCost);
    }}

    function ensureSelectedCorridor() {{
      const candidates = rankedCorridors(true);
      if (!candidates.length) return;
      const selected = corridors.find(corridor => corridor.id === selectedCorridorId);
      if (!selected || !modeMatches(selected)) {{
        selectedCorridorId = candidates[0].id;
      }}
    }}

    function visibleCorridors() {{
      ensureSelectedCorridor();
      const active = rankedCorridors(true);
      if (markerMode === "selected") {{
        const selected = active.find(corridor => corridor.id === selectedCorridorId);
        return selected ? [selected] : active.slice(0, 1);
      }}
      return active;
    }}

    function selectedCorridor() {{
      ensureSelectedCorridor();
      return corridors.find(corridor => corridor.id === selectedCorridorId) || corridors[0];
    }}

    function popupHtml(corridor) {{
      const text = activeCopy();
      const scenario = scenarioCost(corridor);
      const status = parityStatus(corridor);
      return [
        `<b>${{escapeHtml(localizedCorridorName(corridor))}}</b>`,
        `${{text.distance}}: ${{formatNumber(scenario.effectiveDistanceKm, 0)}} km`,
        `${{text.deliveredCost}}: ${{formatUsd(scenario.deliveredCost, 0)}}/tNH3`,
        `${{text.greenPremiumVsCarbonAdjustedGrey}}: ${{formatSignedUsd(scenario.greenPremiumVsCarbonAdjustedGrey, 0)}}/tNH3`,
        `${{text.ammoniaPowerCost}}: ${{formatUsd(scenario.ammoniaPowerCost, 0)}}/MWh`,
        `${{text.score}}: ${{escapeHtml(status.label)}}`
      ].join("<br>");
    }}

    /*
      Draw representative maritime route geometry rather than start/end
      straight lines. Waypoints come from data/shipping_route_geometries.json
      and are unwrapped across the dateline so Pacific routes follow the
      expected ocean path in Leaflet's projected map.
    */
    function routeLatLngs(corridor) {{
      const sourcePoints = Array.isArray(corridor.routeWaypoints) && corridor.routeWaypoints.length >= 2
        ? corridor.routeWaypoints
        : [
          [Number(corridor.exportLat), Number(corridor.exportLon)],
          [Number(corridor.importLat), Number(corridor.importLon)]
        ];
      const points = sourcePoints.map(point => [Number(point[0]), Number(point[1])]);
      for (let index = 1; index < points.length; index += 1) {{
        const previousLon = points[index - 1][1];
        let lon = points[index][1];
        while (lon - previousLon > 180) lon -= 360;
        while (lon - previousLon < -180) lon += 360;
        points[index][1] = lon;
      }}
      return points;
    }}

    function endpointLatLngs(corridor) {{
      let endLon = Number(corridor.importLon);
      const startLon = Number(corridor.exportLon);
      if (endLon - startLon > 180) endLon -= 360;
      if (endLon - startLon < -180) endLon += 360;
      return [
        [Number(corridor.exportLat), startLon],
        [Number(corridor.importLat), endLon]
      ];
    }}

    function nodeGroups(visible) {{
      const exportNodes = new Map();
      const importNodes = new Map();
      visible.forEach(corridor => {{
        const exportKey = `${{corridor.exportPort}}|${{corridor.exportLat}}|${{corridor.exportLon}}`;
        const importKey = `${{corridor.importPort}}|${{corridor.importLat}}|${{corridor.importLon}}`;
        if (!exportNodes.has(exportKey)) {{
          exportNodes.set(exportKey, {{
            name: corridor.exporter,
            port: corridor.exportPort,
            lat: corridor.exportLat,
            lon: corridor.exportLon,
            ids: [],
            bestCost: Infinity,
            bestScore: 0
          }});
        }}
        if (!importNodes.has(importKey)) {{
          importNodes.set(importKey, {{
            name: corridor.importer,
            port: corridor.importPort,
            lat: corridor.importLat,
            lon: corridor.importLon,
            ids: [],
            bestCost: Infinity,
            bestScore: 0
          }});
        }}
        const exportNode = exportNodes.get(exportKey);
        const importNode = importNodes.get(importKey);
        const scenario = scenarioCost(corridor);
        exportNode.ids.push(corridor.id);
        importNode.ids.push(corridor.id);
        exportNode.bestCost = Math.min(exportNode.bestCost, scenario.deliveredCost);
        importNode.bestCost = Math.min(importNode.bestCost, scenario.deliveredCost);
        exportNode.bestScore = Math.max(exportNode.bestScore, scoreCorridor(corridor));
        importNode.bestScore = Math.max(importNode.bestScore, scoreCorridor(corridor));
      }});
      return {{ exportNodes, importNodes }};
    }}

    function corridorBounds(list = corridors) {{
      const bounds = L.latLngBounds([]);
      list.forEach(corridor => {{
        routeLatLngs(corridor).forEach(point => bounds.extend(point));
      }});
      return bounds.isValid() ? bounds : L.latLngBounds([[-45, -120], [65, 150]]);
    }}

    function sidebarPadding() {{
      if (window.innerWidth <= 720) return {{ paddingTopLeft: [24, 24], paddingBottomRight: [24, 24] }};
      const sidebarWidth = document.querySelector(".sidebar")?.getBoundingClientRect().width || 460;
      const leftPadding = Math.round(sidebarWidth + 54);
      return {{
        paddingTopLeft: [leftPadding, 60],
        paddingBottomRight: [92, 88]
      }};
    }}

    function fitCorridor(corridor, animate = true) {{
      if (!map || !corridor) return;
      const bounds = L.latLngBounds(routeLatLngs(corridor));
      map.fitBounds(bounds.pad(0.38), {{ ...sidebarPadding(), animate }});
    }}

    function setMapStyle(style) {{
      if (!map || !window.L) return;
      const layers = {{
        flat: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          maxZoom: 19,
          keepBuffer: 5,
          updateWhenIdle: false,
          attribution: "Esri"
        }}),
        light: L.tileLayer("https://{{s}}.basemaps.cartocdn.com/light_all/{{z}}/{{x}}/{{y}}{{r}}.png", {{
          subdomains: "abcd",
          maxZoom: 20,
          keepBuffer: 5,
          updateWhenIdle: false,
          attribution: "CARTO"
        }}),
        satellite: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          maxZoom: 19,
          keepBuffer: 5,
          updateWhenIdle: false,
          attribution: "Esri"
        }})
      }};
      if (currentBaseLayer) map.removeLayer(currentBaseLayer);
      currentBaseLayer = layers[style] || layers.flat;
      currentBaseLayer.addTo(map);
      window.setTimeout(() => {{
        map.invalidateSize();
      }}, 80);
    }}

    function drawNodeMarkers(nodes, role, color) {{
      const text = activeCopy();
      [...nodes.values()].forEach(node => {{
        const localizedRole = role === "export" ? text.exportNode : text.importNode;
        const radius = 7 + node.ids.length * 1.8;
        const marker = L.circleMarker([node.lat, node.lon], {{
          radius,
          color: "#ffffff",
          weight: 2,
          fillColor: color,
          fillOpacity: 0.94,
          opacity: 1,
          bubblingMouseEvents: false
        }});
        marker.bindTooltip(`${{localizedRole}}: ${{escapeHtml(localizedLocationName(node.name))}}`, {{
          direction: "top",
          offset: [0, -6],
          className: "corridor-tooltip"
        }});
        marker.bindPopup(`<strong>${{escapeHtml(localizedRole)}}: ${{escapeHtml(localizedLocationName(node.name))}}</strong><br>${{text.representativePort}}: ${{escapeHtml(localizedPortName(node.port))}}<br>${{text.corridorsCount}}: ${{node.ids.length}}<br>${{text.bestDeliveredCost}}: ${{formatUsd(node.bestCost, 0)}}/tNH3<br>${{text.bestScore}}: ${{node.bestScore.toFixed(1)}}/100`);
        marker.on("click", () => setSelectedCorridor(node.ids[0], true));
        marker.addTo(mapLayers.nodes);
      }});
    }}

    function drawMap() {{
      if (!mapLayers || !window.L) return;
      Object.values(mapLayers).forEach(layer => layer.clearLayers());

      const text = activeCopy();
      const visible = visibleCorridors();
      visible.forEach(corridor => {{
        const score = scoreCorridor(corridor);
        const scenario = scenarioCost(corridor);
        const selected = corridor.id === selectedCorridorId;
        const route = L.polyline(routeLatLngs(corridor), {{
          color: scoreColor(score, selected ? 0.99 : 0.52),
          weight: selected ? 5.8 : 1.5 + score / 52,
          opacity: selected ? 0.98 : 0.5,
          lineCap: "round",
          bubblingMouseEvents: false
        }});
        route.bindPopup(popupHtml(corridor));
        route.bindTooltip(`${{localizedCorridorName(corridor)}} · ${{formatUsd(scenario.deliveredCost, 0)}}/tNH3 · ${{text.score}} ${{score.toFixed(1)}}/100`, {{
          sticky: true,
          className: "corridor-tooltip"
        }});
        route.on("click", () => setSelectedCorridor(corridor.id, true));
        route.on("mouseover", () => {{
          document.querySelector("#coordsReadout").textContent = `${{localizedCorridorName(corridor)}} · ${{formatNumber(scenario.effectiveDistanceKm, 0)}} km`;
        }});
        route.addTo(mapLayers.routes);
      }});

      const {{ exportNodes, importNodes }} = nodeGroups(visible);
      drawNodeMarkers(exportNodes, "export", "#2e7d5b");
      drawNodeMarkers(importNodes, "import", "#b67918");
    }}

    function openAnalysis() {{
      openAccordion("selectedPanel");
      document.body.classList.add("analysis-open");
      document.querySelector("#expandPanel").classList.add("active");
      window.setTimeout(() => {{
        if (map) {{
          map.invalidateSize();
          fitCorridor(selectedCorridor(), false);
        }}
      }}, 200);
    }}

    function closeAnalysis() {{
      document.body.classList.remove("analysis-open");
      document.querySelector("#expandPanel").classList.remove("active");
      window.setTimeout(() => {{
        if (map) map.invalidateSize();
      }}, 200);
    }}

    function setSelectedCorridor(corridorId, expand = false) {{
      if (!corridors.some(corridor => corridor.id === corridorId)) return;
      selectedCorridorId = corridorId;
      renderLists();
      renderSelectedCorridor();
      drawMap();
      openAccordion("selectedPanel");
      if (expand) openAnalysis();
      else fitCorridor(selectedCorridor(), true);
    }}

    function renderCriteria() {{
      const text = activeCopy();
      criteriaList.replaceChildren(...(text.coreCriteriaItems || []).map(note => {{
        const item = document.createElement("li");
        item.textContent = note;
        return item;
      }}));
    }}

    function renderScenarioControls() {{
      const text = activeCopy();
      const rows = scenarioDefs.map(def => {{
        const label = document.createElement("label");
        label.className = "scenario-row";
        label.innerHTML = `
          <span>
            <strong>${{escapeHtml(text[def.labelKey])}}</strong>
            <small>${{escapeHtml(text[def.unitKey])}}</small>
          </span>
          <input type="range" min="${{def.min}}" max="${{def.max}}" step="${{def.step}}" value="${{escapeHtml(scenarioState[def.key])}}" data-scenario="${{escapeHtml(def.key)}}">
          <output>${{escapeHtml(scenarioDisplayValue(def.key, scenarioState[def.key]))}}</output>
        `;
        const input = label.querySelector("input");
        const output = label.querySelector("output");
        input.addEventListener("input", () => {{
          scenarioState[def.key] = Number(input.value);
          output.textContent = scenarioDisplayValue(def.key, scenarioState[def.key]);
          updateScenarioPanelValue();
          refreshAll(true);
        }});
        return label;
      }});

      const footer = document.createElement("div");
      footer.className = "scenario-actions";
      footer.innerHTML = `
        <p class="scenario-note">${{escapeHtml(text.scenarioNote)}}</p>
        <button type="button" id="resetScenario">${{escapeHtml(text.scenarioReset)}}</button>
      `;
      footer.querySelector("#resetScenario").addEventListener("click", () => {{
        Object.keys(baseScenario).forEach(key => {{
          scenarioState[key] = baseScenario[key];
        }});
        endUseScenario = assumptions.defaultEndUseScenario || "portfolio";
        renderScenarioControls();
        refreshAll(true);
      }});

      scenarioControls.replaceChildren(...rows, footer);
      updateScenarioPanelValue();
    }}

    function renderWeightControls() {{
      if (!weightControls) return;
      weightControls.replaceChildren(...weights.map(weight => {{
        const localized = localizedWeight(weight);
        const label = document.createElement("label");
        label.className = "weight-row";
        label.innerHTML = `
          <span>${{escapeHtml(localized.label)}}</span>
          <input type="range" min="0" max="50" step="1" value="${{escapeHtml(weightState[weight.key])}}" data-weight="${{escapeHtml(weight.key)}}">
          <output>${{escapeHtml(weightState[weight.key])}}%</output>
        `;
        const input = label.querySelector("input");
        const output = label.querySelector("output");
        input.style.accentColor = weight.color || "#2e7d5b";
        input.addEventListener("input", () => {{
          weightState[weight.key] = Number(input.value);
          output.textContent = `${{input.value}}%`;
          refreshAll(true);
        }});
        return label;
      }}));
      const note = document.createElement("p");
      note.className = "model-note";
      note.textContent = activeCopy().sensitivityNote;
      weightControls.append(note);
    }}

    function updateBrandMetrics() {{
      const lowestPremium = corridors.reduce((best, corridor) => {{
        const scenario = scenarioCost(corridor);
        return scenario.greenPremiumVsCarbonAdjustedGrey < best.greenPremium
          ? {{ corridor, greenPremium: scenario.greenPremiumVsCarbonAdjustedGrey }}
          : best;
      }}, {{ corridor: null, greenPremium: Infinity }});
      const smallestPowerGap = corridors.reduce((best, corridor) => {{
        const scenario = scenarioCost(corridor);
        return scenario.powerGapVsCleanFirm < best.powerGap
          ? {{ corridor, powerGap: scenario.powerGapVsCleanFirm }}
          : best;
      }}, {{ corridor: null, powerGap: Infinity }});
      document.querySelector("#lowestCostValue").textContent = `${{formatSignedUsd(lowestPremium.greenPremium, 0)}}/tNH3`;
      document.querySelector("#topFeasibilityValue").textContent = `${{formatSignedUsd(smallestPowerGap.powerGap, 0)}}/MWh`;
    }}

    function renderLists() {{
      const text = activeCopy();
      const ranked = rankedCorridors(true);
      const visibleIds = new Set(visibleCorridors().map(corridor => corridor.id));
      if (!ranked.length) {{
        corridorList.replaceChildren();
        document.querySelector("#corridorPanelValue").textContent = `0/0 ${{text.shown}}`;
        return;
      }}
      const deliveredCosts = ranked.map(corridor => Number(scenarioCost(corridor).deliveredCost || 0));
      const minDeliveredCost = Math.min(...deliveredCosts);
      const maxDeliveredCost = Math.max(...deliveredCosts);
      const deliveredCostRange = Math.max(maxDeliveredCost - minDeliveredCost, 1);
      corridorList.replaceChildren(...ranked.map((corridor, index) => {{
        const item = document.createElement("li");
        const button = document.createElement("button");
        const scenario = scenarioCost(corridor);
        const status = parityStatus(corridor);
        const relativeCost = (scenario.deliveredCost - minDeliveredCost) / deliveredCostRange;
        const barWidth = 12 + relativeCost * 88;
        button.type = "button";
        button.className = `corridor-card${{corridor.id === selectedCorridorId ? " active" : ""}}`;
        button.disabled = markerMode !== "all" && !visibleIds.has(corridor.id);
        button.innerHTML = `
          <span class="rank">${{index + 1}}</span>
          <span class="corridor-card-main">
            <strong>${{escapeHtml(localizedCorridorName(corridor))}}</strong>
            <span class="corridor-meta">${{formatUsd(scenario.deliveredCost, 0)}}/tNH3 · ${{formatSignedUsd(scenario.greenPremiumVsCarbonAdjustedGrey, 0)}}/tNH3 · ${{formatSignedUsd(scenario.powerGapVsCleanFirm, 0)}}/MWh</span>
            <span class="corridor-cost-bar" title="${{formatUsd(scenario.deliveredCost, 0)}}/tNH3">
              <span style="--value:${{barWidth}}%;--bar-color:${{costColorByRelative(relativeCost, 0.94)}}"></span>
            </span>
          </span>
          <span class="corridor-score status-badge ${{escapeHtml(status.tone)}}">${{escapeHtml(status.label)}}</span>
        `;
        button.addEventListener("click", () => setSelectedCorridor(corridor.id, true));
        item.append(button);
        return item;
      }}));
      document.querySelector("#corridorPanelValue").textContent = `${{visibleCorridors().length}}/${{ranked.length}} ${{text.shown}}`;
    }}

    function costTotal(corridor) {{
      return Object.values(scenarioCost(corridor).costs || {{}}).reduce((sum, value) => sum + Number(value || 0), 0);
    }}

    function costStackHtml(corridor) {{
      const scenario = scenarioCost(corridor);
      const total = costTotal(corridor) || 1;
      const labels = localizedCostLabels();
      const segments = Object.entries(labels).map(([key, label]) => {{
        const value = Number(scenario.costs?.[key] || 0);
        const share = Math.max(1.4, (value / total) * 100);
        return `<span class="stack-segment" title="${{escapeHtml(label)}} ${{formatUsd(value, 0)}}/tNH3" style="--share:${{share}}%;--segment:${{costColors[key]}}"></span>`;
      }}).join("");
      const legend = Object.entries(labels).map(([key, label]) => {{
        const value = Number(scenario.costs?.[key] || 0);
        return `<div><span class="cost-swatch" style="--segment:${{costColors[key]}}"></span><span>${{escapeHtml(label)}}</span><strong>${{formatUsd(value, 0)}}</strong></div>`;
      }}).join("");
      return `<div class="stacked-cost">${{segments}}</div><div class="cost-legend">${{legend}}</div>`;
    }}

    function scoreBarsHtml(corridor) {{
      const components = scenarioComponents(corridor);
      return weights.map(weight => {{
        const localized = localizedWeight(weight);
        const value = Number(components?.[weight.key] || 0);
        return `
          <div class="bar-row">
            <span>${{escapeHtml(localized.label)}}</span>
            <span class="bar-track"><span class="bar-fill" style="--value:${{clamp(value, 0, 100)}}%;--bar-color:${{escapeHtml(weight.color || "#2e7d5b")}}"></span></span>
            <span>${{value.toFixed(0)}}</span>
          </div>
        `;
      }}).join("");
    }}

    function scoreGroupBarsHtml(corridor) {{
      const text = activeCopy();
      const groups = scoreGroups(corridor);
      const rows = [
        ["economic", text.economicScore, "#2f8c8d"],
        ["readiness", text.readinessScore, "#2e7d5b"],
        ["strategic", text.strategicScore, "#b67918"]
      ];
      return rows.map(([key, label, color]) => {{
        const value = clamp(Number(groups[key] || 0), 0, 100);
        return `
          <div class="score-group-row">
            <span>${{escapeHtml(label)}}</span>
            <span class="bar-track"><span class="bar-fill" style="--value:${{value}}%;--bar-color:${{color}}"></span></span>
            <span>${{value.toFixed(0)}}</span>
          </div>
        `;
      }}).join("");
    }}

    function benchmarkRowsHtml(rows, valueFormatter = value => formatUsd(value, 0), useAbsoluteScale = false) {{
      const scaleMax = Math.max(
        ...rows.map(row => Math.abs(Number(row.value || 0))),
        1
      );
      return rows.map(row => {{
        const rawValue = Number(row.value || 0);
        const width = Math.max(4, Math.min(100, (Math.abs(rawValue) / scaleMax) * 100));
        const tone = row.tone || (rawValue < 0 ? "negative" : rawValue > 0 ? "positive" : "");
        return `
          <div class="benchmark-row ${{escapeHtml(tone)}}">
            <span>${{escapeHtml(row.label)}}</span>
            <span class="bar-track"><span class="bar-fill" style="--value:${{width}}%;--bar-color:${{escapeHtml(row.color || "#2f8c8d")}}"></span></span>
            <strong>${{escapeHtml(valueFormatter(rawValue))}}</strong>
          </div>
        `;
      }}).join("");
    }}

    function benchmarkComparisonHtml(corridor) {{
      const text = activeCopy();
      const scenario = scenarioCost(corridor);
      const commodityRows = [
        {{ label: text.greenDelivered, value: scenario.deliveredCost, color: "#2f8c8d", tone: "neutral" }},
        {{ label: text.greyAmmonia, value: scenario.greyNh3Benchmark, color: "#7b8790", tone: "neutral" }},
        {{ label: text.carbonAdjustedGrey, value: scenario.carbonAdjustedGrey, color: "#b67918", tone: "neutral" }}
      ];
      const powerRows = [
        {{ label: text.ammoniaPowerCost, value: scenario.ammoniaPowerCost, color: "#2f8c8d", tone: "neutral" }},
        {{ label: text.cleanFirmPower, value: scenario.cleanFirmPower, color: "#2e7d5b", tone: "neutral" }},
        {{ label: text.lngPower, value: scenario.lngPower, color: "#b67918", tone: "neutral" }},
        {{ label: text.powerParityGap, value: scenario.powerGapVsCleanFirm, color: scenario.powerGapVsCleanFirm <= 0 ? "#2e7d5b" : "#b55346" }}
      ];
      return `
        <div class="analysis-card">
          <h4>${{text.ammoniaCommodityParity}}</h4>
          <div class="benchmark-list">${{benchmarkRowsHtml(commodityRows, value => `${{formatUsd(value, 0)}}/tNH3`)}}</div>
          <div class="benchmark-list" style="margin-top:10px;">
            <div class="benchmark-row neutral">
              <span>${{escapeHtml(text.greenPremiumVsCarbonAdjustedGrey)}}</span>
              <span class="bar-track"><span class="bar-fill" style="--value:${{Math.max(4, Math.min(100, Math.abs(scenario.greenPremiumVsCarbonAdjustedGrey) / 500 * 100))}}%;--bar-color:${{scenario.greenPremiumVsCarbonAdjustedGrey <= 0 ? "#2e7d5b" : "#b55346"}}"></span></span>
              <strong>${{formatSignedUsd(scenario.greenPremiumVsCarbonAdjustedGrey, 0)}}/tNH3</strong>
            </div>
            <div class="benchmark-row neutral">
              <span>${{escapeHtml(text.requiredCarbonPrice)}}</span>
              <span class="bar-track"><span class="bar-fill" style="--value:${{Math.max(4, Math.min(100, scenario.carbonPriceRequiredForGreyParity / 250 * 100))}}%;--bar-color:#7463a5"></span></span>
              <strong>${{formatUsd(scenario.carbonPriceRequiredForGreyParity, 0)}}/tCO2</strong>
            </div>
          </div>
          <p class="note">${{escapeHtml(text.benchmarkMethodNote)}}</p>
        </div>
        <div class="analysis-card">
          <h4>${{text.powerUseParity}}</h4>
          <div class="benchmark-list">${{benchmarkRowsHtml(powerRows, value => `${{formatUsd(value, 0)}}/MWh`)}}</div>
          <div class="benchmark-list" style="margin-top:10px;">
            <div class="benchmark-row neutral">
              <span>${{escapeHtml(text.breakEvenDeliveredNh3)}}</span>
              <span class="bar-track"><span class="bar-fill" style="--value:${{Math.max(4, Math.min(100, scenario.breakEvenDeliveredNh3ForPowerParity / 1000 * 100))}}%;--bar-color:#5f7f8f"></span></span>
              <strong>${{formatUsd(scenario.breakEvenDeliveredNh3ForPowerParity, 0)}}/tNH3</strong>
            </div>
          </div>
        </div>
      `;
    }}

    function endUseMatrixHtml(corridor) {{
      const text = activeCopy();
      const scenario = scenarioCost(corridor);
      const rows = [
        [text.fertiliserViability, scenario.fertiliserViabilityScore, "#2e7d5b"],
        [text.marineFuelViability, scenario.marineFuelViabilityScore, "#b67918"],
        [text.powerGenerationViability, scenario.powerGenerationViabilityScore, "#2f8c8d"],
        [text.hydrogenCarrierViability, scenario.hydrogenCarrierViabilityScore, "#7463a5"]
      ];
      return `
        <div class="analysis-card">
          <h4>${{text.endUseViability}}</h4>
          <div class="end-use-grid">
            ${{rows.map(([label, value, color]) => `
              <div class="bar-row">
                <span>${{escapeHtml(label)}}</span>
                <span class="bar-track"><span class="bar-fill" style="--value:${{clamp(value, 0, 100)}}%;--bar-color:${{color}}"></span></span>
                <span>${{formatNumber(value, 0)}}</span>
              </div>
            `).join("")}}
          </div>
          <p class="note"><strong>${{escapeHtml(text.bestFitEndUse)}}:</strong> ${{escapeHtml(localizedBestFitEndUse(scenario.bestFitEndUse))}}</p>
        </div>
      `;
    }}

    function renderSelectedCorridor() {{
      const corridor = selectedCorridor();
      if (!corridor) return;
      const text = activeCopy();
      const score = scoreCorridor(corridor);
      const scenario = scenarioCost(corridor);
      const status = parityStatus(corridor);
      const route = corridor.shippingRoute || {{}};
      const routeSource = route.sourceUrl
        ? `<a href="${{escapeHtml(route.sourceUrl)}}" target="_blank" rel="noopener noreferrer">${{escapeHtml(localizedRouteSourceName(route.sourceName || route.sourceUrl))}}</a>`
        : escapeHtml(localizedRouteSourceName(route.sourceName || ""));
      const routeDetail = [
        route.routeType ? `${{text.routeType}}: ${{localizedRouteType(route.routeType)}}` : "",
        route.canalUsed ? `${{text.canalUsed}}: ${{localizedCanal(route.canalUsed)}}` : "",
        route.estimatedDaysAt13kn ? `${{text.sailingDays}}: ${{formatNumber(route.estimatedDaysAt13kn, 1)}} @ ${{formatNumber(route.vesselSpeedKnots || 13, 0)}} kn` : "",
        route.confidence ? `${{text.routeConfidence}}: ${{localizedConfidence(route.confidence)}}` : ""
      ].filter(Boolean).join(" · ");
      const routeWaypointCount = Array.isArray(corridor.routeWaypoints) ? corridor.routeWaypoints.length : 0;
      selectedCorridorDetail.innerHTML = `
        <h3>${{escapeHtml(localizedCorridorName(corridor))}}</h3>
        <p><strong>${{escapeHtml(status.label)}}</strong> - ${{escapeHtml(status.note)}}</p>
        <p>${{escapeHtml(localizedCorridorNote(corridor))}}</p>
        <div class="metric-grid">
          <div class="mini-metric"><strong>${{escapeHtml(status.label)}}</strong><span>${{text.conclusionStatus}}</span></div>
          <div class="mini-metric"><strong>${{formatUsd(scenario.deliveredCost, 0)}}</strong><span>USD/tNH3 ${{text.delivered}}</span></div>
          <div class="mini-metric"><strong>${{formatSignedUsd(scenario.greenPremiumVsCarbonAdjustedGrey, 0)}}</strong><span>${{text.greenPremiumVsCarbonAdjustedGrey}}</span></div>
          <div class="mini-metric"><strong>${{formatUsd(scenario.carbonPriceRequiredForGreyParity, 0)}}</strong><span>${{text.requiredCarbonPrice}}</span></div>
          <div class="mini-metric"><strong>${{formatUsd(scenario.ammoniaPowerCost, 0)}}</strong><span>${{text.ammoniaPowerCost}}</span></div>
          <div class="mini-metric"><strong>${{formatSignedUsd(scenario.powerGapVsCleanFirm, 0)}}</strong><span>${{text.powerParityGap}}</span></div>
          <div class="mini-metric"><strong>${{formatUsd(scenario.breakEvenPowerPriceForPowerParity, 0)}}</strong><span>${{text.breakEvenPowerPricePower}}</span></div>
          <div class="mini-metric"><strong>${{formatNumber(scenario.effectiveDistanceKm, 0)}} km</strong><span>${{text.distance}}</span></div>
        </div>
        <p><strong>${{text.representativePorts}}:</strong> ${{escapeHtml(localizedPortName(corridor.exportPort))}} ${{escapeHtml(text.portTo)}} ${{escapeHtml(localizedPortName(corridor.importPort))}}</p>
        <p><strong>${{text.shippingBasis}}:</strong> ${{escapeHtml(localizedDataBasis(corridor.shippingDistanceBasis || ""))}}</p>
        <p><strong>${{text.mapGeometry}}:</strong> ${{escapeHtml(localizedDataBasis(corridor.routeGeometryBasis || ""))}} · ${{routeWaypointCount}} ${{escapeHtml(text.waypoints)}}</p>
        <p><strong>${{text.routeAssumption}}:</strong> ${{escapeHtml(routeDetail || corridor.routeMultiplierNote || "")}}</p>
        <p><strong>${{text.source}}:</strong> ${{routeSource}} ${{route.notes ? "· " + escapeHtml(localizedRouteNote(corridor, route.notes)) : ""}}</p>
        <div class="selected-actions">
          <button type="button" class="primary" id="openAnalysisFromSelected">${{text.costDetail}}</button>
          <button type="button" id="copySummary">${{text.copyMemo}}</button>
        </div>
      `;
      document.querySelector("#openAnalysisFromSelected").addEventListener("click", openAnalysis);
      document.querySelector("#copySummary").addEventListener("click", () => downloadText("green-ammonia-corridor-memo.txt", "text/plain;charset=utf-8", memoText()));

      analysisPanel.innerHTML = `
        ${{benchmarkComparisonHtml(corridor)}}
        <div class="analysis-card">
          <h4>${{text.deliveredCostBreakdown}}</h4>
          ${{costStackHtml(corridor)}}
        </div>
      `;
      document.querySelector("#selectedPanelValue").textContent = status.label;
    }}

    function renderAssumptions() {{
      const zh = currentLanguage === "zh";
      const baseCapexContribution = electrolyserCapexContribution(assumptions.electrolyserKwhPerKgH2);
      const rows = [
        [zh ? "1 吨 NH3 含氢量" : "H2 in 1 tonne NH3", `${{formatNumber(assumptions.h2KgPerTonneNh3, 1)}} kgH2-eq`],
        [zh ? "电解槽效率" : "Electrolyser efficiency", `${{formatNumber(assumptions.electrolyserKwhPerKgH2, 1)}} kWh/kgH2`],
        [zh ? "电解槽 CAPEX" : "Electrolyser CAPEX", `${{formatUsd(assumptions.electrolyserCapexUsdPerKw, 0)}}/kW`],
        [zh ? "容量因子" : "Capacity factor", `${{formatNumber(Number(assumptions.electrolyserCapacityFactor || 0) * 100, 0)}}%`],
        [zh ? "项目 WACC / 寿命" : "Project WACC / life", `${{formatNumber(Number(assumptions.projectWacc || 0) * 100, 1)}}% / ${{formatNumber(assumptions.projectLifetimeYears, 0)}} ${{zh ? "年" : "yr"}}`],
        [zh ? "固定运维" : "Fixed O&M", `${{formatNumber(Number(assumptions.electrolyserFixedOmPctCapexPerYear || 0) * 100, 1)}}% ${{zh ? "CAPEX/年" : "CAPEX/yr"}}`],
        [zh ? "电解槽资本成本贡献" : "Financialized electrolyser cost", `${{formatUsd(baseCapexContribution, 2)}}/kgH2`],
        [zh ? "堆栈更换附加项" : "Stack replacement adder", `${{formatUsd(assumptions.electrolyserStackReplacementUsdPerKgH2, 2)}}/kgH2`],
        [zh ? "水与运维" : "Water and O&M", `${{formatUsd(assumptions.waterAndOmUsdPerKgH2, 2)}}/kgH2`],
        ["Haber-Bosch", `${{formatUsd(assumptions.haberBoschUsdPerTonneNh3, 0)}}/tNH3`],
        [zh ? "储存/装船" : "Storage/loading", `${{formatUsd(assumptions.storageLoadingUsdPerTonneNh3, 0)}}/tNH3`],
        [zh ? "海运" : "Shipping", `${{formatUsd(assumptions.shippingUsdPerTonneNh3Per1000km, 1)}}/tNH3 per 1,000 km`],
        [zh ? "进口码头" : "Import terminal", `${{formatUsd(assumptions.importTerminalUsdPerTonneNh3, 0)}}/tNH3`],
        [zh ? "裂解附加成本" : "Cracking add-on", `${{formatUsd(assumptions.crackingUsdPerKgH2, 2)}}/kgH2`],
        [zh ? "灰氨默认碳价" : "Default carbon price", `${{formatUsd(assumptions.defaultCarbonPriceUsdPerTco2, 0)}}/tCO2`],
        [zh ? "氨低位热值" : "NH3 lower heating value", `${{formatNumber(assumptions.nh3LhvMwhPerTonne, 2)}} MWh/tNH3`],
        [zh ? "氨发电效率" : "NH3-to-power efficiency", `${{formatNumber(Number(assumptions.ammoniaPowerGenerationEfficiency || 0) * 100, 0)}}%`],
        [zh ? "氨发电运维 / NOx 附加项" : "NH3 power O&M / NOx adder", `${{formatUsd(assumptions.ammoniaPowerVariableOmUsdPerMwh, 0)}} + ${{formatUsd(assumptions.ammoniaPowerNoxRetrofitAdderUsdPerMwh, 0)}}/MWh`],
        [zh ? "航线倍率" : "Route multipliers", zh ? "按走廊设置 + 情景滑块" : "corridor-specific + scenario slider"]
      ];
      assumptionTable.innerHTML = rows.map(([label, value]) => `<tr><td>${{escapeHtml(label)}}</td><td>${{escapeHtml(value)}}</td></tr>`).join("");
    }}

    function renderQualityAndSources() {{
      const text = activeCopy();
      selectionList.replaceChildren(...(text.selectionItems || []).map(note => {{
        const item = document.createElement("li");
        item.textContent = note;
        return item;
      }}));
      methodList.replaceChildren(...(text.methodItems || []).map(note => {{
        const item = document.createElement("li");
        item.textContent = note;
        return item;
      }}));
      qualityList.replaceChildren(...(text.qualityNotes || []).map(note => {{
        const item = document.createElement("li");
        item.textContent = note;
        return item;
      }}));
      document.querySelector("#generatedAt").textContent = APP_DATA.generatedAt || "";
      sourceList.replaceChildren(...(APP_DATA.sourceNotes || []).map(note => {{
        const item = document.createElement("li");
        item.innerHTML = `<span>${{linkifyText(localizedSourceNote(note))}}</span>`;
        return item;
      }}));
      renderLineage();
    }}

    function renderLineage() {{
      const text = activeCopy();
      const lineage = APP_DATA.dataLineage || {{}};
      const catalog = lineage.source_catalog || [];
      const rows = catalog.map(source => {{
        const fields = localizedLineageFields(source.fields);
        const target = source.url
          ? `<a href="${{escapeHtml(source.url)}}" target="_blank" rel="noopener noreferrer">${{escapeHtml(localizedMapValue("lineageTypes", source.type || ""))}}</a>`
          : escapeHtml(localizedMapValue("lineageTypes", source.type || ""));
        return `
          <div class="lineage-row">
            <span>
              <strong>${{escapeHtml(localizedMapValue("lineageNames", source.name || ""))}}</strong>
              <span>${{escapeHtml(text.lineageFields)}}: ${{escapeHtml(fields)}}</span>
            </span>
            <em>${{target}}</em>
          </div>
        `;
      }}).join("");
      const recordCount = Number(lineage.indicator_record_count || 0);
      const header = `
        <div class="lineage-row">
          <span>
            <strong>${{escapeHtml(text.lineageRecords)}}</strong>
            <span>${{escapeHtml(localizedLineageCaveats(lineage.caveats || []))}}</span>
          </span>
          <em>${{formatNumber(recordCount, 0)}}</em>
        </div>
      `;
      lineageTable.innerHTML = header + rows;
    }}

    function updateModeUi() {{
      const text = activeCopy();
      const mode = localizedMode(selectedMode);
      floatingTitle.textContent = mode.title;
      floatingSubtitle.textContent = mode.subtitle;
      document.querySelector("#sourceReadout").textContent = text.sourceReadout;
    }}

    /*
      Apply localized fixed UI chrome first, then re-render dynamic sections.
      This mirrors the scotland-wind interaction pattern: the map state, active
      layer, zoom and selected corridor remain intact while the text changes.
    */
    function updateLanguage() {{
      const text = activeCopy();
      document.documentElement.lang = text.htmlLang;
      document.title = text.title;
      document.querySelector("#appTitle").textContent = text.title;
      document.querySelector("#brandKicker").textContent = text.brand;
      document.querySelector("#languageLabel").textContent = text.language;
      languageSelect.setAttribute("aria-label", text.language);
      document.querySelector("#compactPanel").textContent = text.compact;
      document.querySelector("#compactPanel").setAttribute("title", text.compact);
      document.querySelector("#compactPanel").setAttribute("aria-label", text.compact);
      document.querySelector("#lowestCostLabel").textContent = text.lowestCost;
      document.querySelector("#topFeasibilityLabel").textContent = text.topFeasibility;
      document.querySelector("#corridorModeLabel").textContent = text.corridorMode;
      markerModeSelect.setAttribute("aria-label", text.corridorMode);
      markerModeSelect.options[0].textContent = text.allVisible;
      markerModeSelect.options[1].textContent = text.selectedOnly;
      document.querySelector("#mapStyleLabel").textContent = text.mapStyle;
      mapStyleSelect.setAttribute("aria-label", text.mapStyle);
      mapStyleSelect.options[0].textContent = text.flatEngineering;
      mapStyleSelect.options[1].textContent = text.lightAtlas;
      mapStyleSelect.options[2].textContent = text.satellite;
      document.querySelector("#corridorPanelTitle").textContent = text.corridors;
      document.querySelector("#selectedPanelTitle").textContent = text.selected;
      document.querySelector("#scenarioPanelTitle").textContent = text.scenario;
      document.querySelector("#otherPanelTitle").textContent = text.other;
      document.querySelector("#otherPanelValue").textContent = text.otherValue;
      document.querySelector("#otherSettingsTitle").textContent = text.settings;
      document.querySelector("#otherCriteriaTitle").textContent = text.criteria;
      document.querySelector("#otherSelectionTitle").textContent = text.selection;
      document.querySelector("#selectionIntro").textContent = text.selectionIntro;
      const scoringTitle = document.querySelector("#otherScoringTitle");
      if (scoringTitle) scoringTitle.textContent = text.advancedScoring;
      document.querySelector("#otherAssumptionsTitle").textContent = text.assumptions;
      document.querySelector("#otherMethodTitle").textContent = text.method;
      document.querySelector("#aboutFooterTitle").textContent = text.about;
      document.querySelector("#aboutText").textContent = text.aboutText;
      document.querySelector("#sourcesFooterTitle").textContent = text.sources;
      document.querySelector("#lineageFooterTitle").textContent = text.dataLineage;
      document.querySelector("#generatedLabel").textContent = text.generated;
      document.querySelector("#resetView").textContent = text.home;
      document.querySelector("#resetView").setAttribute("title", text.home);
      document.querySelector("#resetView").setAttribute("aria-label", text.home);
      document.querySelector("#expandPanel").textContent = text.analysis;
      document.querySelector("#expandPanel").setAttribute("title", text.analysis);
      document.querySelector("#expandPanel").setAttribute("aria-label", text.analysis);
      document.querySelector("#exportMemo").textContent = text.copyMemo;
      document.querySelector("#legendTitle").textContent = text.legend;
      document.querySelector("#legendLow").textContent = text.lowerScore;
      document.querySelector("#legendHigh").textContent = text.higherScore;
      document.querySelector("#legendExport").textContent = text.exportNodes;
      document.querySelector("#legendImport").textContent = text.importNodes;
      document.querySelector("#legendRoute").textContent = text.routeLegend;
      document.querySelector(".north-arrow span").textContent = currentLanguage === "zh" ? "北" : "N";
      document.querySelector("#coordsReadout").textContent = text.coordsDefault;

      renderCriteria();
      renderScenarioControls();
      renderWeightControls();
      renderAssumptions();
      renderQualityAndSources();
      refreshAll(true);
    }}

    function refreshAll(redraw = true) {{
      ensureSelectedCorridor();
      updateModeUi();
      updateBrandMetrics();
      renderLists();
      renderSelectedCorridor();
      if (redraw) drawMap();
    }}

    function resetHome(animate = true) {{
      if (!map) return;
      map.fitBounds(corridorBounds(corridors).pad(0.12), {{ ...sidebarPadding(), animate }});
    }}

    function setupMap() {{
      if (!window.L) {{
        const text = activeCopy();
        mapElement.innerHTML = `<div class="map-fallback"><div><strong>${{escapeHtml(text.leafletFallback)}}</strong><br>${{escapeHtml(text.leafletFallbackText)}}</div></div>`;
        return;
      }}

      map = L.map("map", {{
        center: [18, 18],
        zoom: 2.2,
        minZoom: 2,
        maxZoom: 6,
        zoomControl: false,
        attributionControl: false,
        scrollWheelZoom: true,
        worldCopyJump: true,
        preferCanvas: true
      }});

      mapLayers = {{
        routes: L.layerGroup().addTo(map),
        nodes: L.layerGroup().addTo(map)
      }};

      setMapStyle(mapStyleSelect.value || "flat");
      drawMap();
      resetHome(false);

      map.on("zoom zoomend", () => {{
        const zoom = map.getZoom();
        zoomRange.value = zoom.toFixed(1);
        zoomValue.textContent = zoom.toFixed(1);
      }});
      map.on("mousemove", event => {{
        const text = activeCopy();
        document.querySelector("#coordsReadout").textContent = `${{text.lat}} ${{event.latlng.lat.toFixed(3)}}, ${{text.lon}} ${{event.latlng.lng.toFixed(3)}}`;
      }});
      window.addEventListener("resize", () => {{
        map.invalidateSize();
      }});
    }}

    function chooseMode(modeKey) {{
      if (!modeDefs[modeKey]) return;
      selectedMode = modeKey;
      markerMode = "all";
      markerModeSelect.value = "all";
      refreshAll();
    }}

    function openAccordion(panelId) {{
      const panel = document.querySelector(`#${{panelId}}`);
      if (!panel) return;
      panel.classList.add("is-open");
      panel.querySelector(".accordion-summary")?.setAttribute("aria-expanded", "true");
    }}

    /*
      Scripted accordions replace native <details> for the main sidebar panels.
      This avoids browser-specific rendering quirks when the panel is opened
      directly from file:// and keeps every section reliably expandable.
    */
    function setupAccordionControls() {{
      document.querySelectorAll(".section.accordion").forEach(panel => {{
        const summary = panel.querySelector(".accordion-summary");
        if (!summary) return;
        const syncNativeState = () => {{
          summary.setAttribute("aria-expanded", String(panel.classList.contains("is-open")));
        }};
        summary.addEventListener("click", () => {{
          panel.classList.toggle("is-open");
          syncNativeState();
          if (panel.id === "selectedPanel") {{
            panel.classList.contains("is-open") ? openAnalysis() : closeAnalysis();
          }}
        }});
        syncNativeState();
      }});
    }}

    function downloadText(filename, mimeType, text) {{
      const blob = new Blob([text], {{ type: mimeType }});
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.append(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    }}

    function exportCsv() {{
      const headers = ["rank", "id", "name", "score", "delivered_usd_per_tnh3", "h2_equiv_usd_per_kgh2", "h2_after_cracking_usd_per_kgh2", "scenario_distance_km", "haversine_distance_km", "sea_distance_km", "route_type", "canal_used", "route_confidence", "export_port", "import_port"];
      const rows = rankedCorridors(false).map((corridor, index) => {{
        const scenario = scenarioCost(corridor);
        return [
          index + 1,
          corridor.id,
          corridor.name,
          scoreCorridor(corridor),
          scenario.deliveredCost,
          scenario.h2EquivalentCost,
          scenario.h2AfterCracking,
          scenario.effectiveDistanceKm,
          corridor.haversineDistanceKm || corridor.distanceKm,
          corridor.seaDistanceKm || "",
          corridor.shippingRoute?.routeType || "",
          corridor.shippingRoute?.canalUsed || "",
          corridor.shippingRoute?.confidence || "",
          corridor.exportPort,
          corridor.importPort
        ];
      }});
      const csv = [headers, ...rows].map(row => row.map(value => `"${{String(value ?? "").replace(/"/g, '""')}}"`).join(",")).join("\\n");
      downloadText("green-ammonia-corridor-results.csv", "text/csv;charset=utf-8", csv);
    }}

    function exportJson() {{
      const payload = {{
        generatedAt: APP_DATA.generatedAt,
        selectedMode,
        markerMode,
        weights: weightState,
        scenario: {{ ...scenarioState, endUseScenario }},
        corridors: rankedCorridors(false).map(corridor => ({{
          ...corridor,
          scenarioCost: scenarioCost(corridor),
          scenarioComponents: scenarioComponents(corridor),
          scoreGroups: scoreGroups(corridor),
          recalculatedScore: scoreCorridor(corridor)
        }})),
        assumptions,
        dataLineage: APP_DATA.dataLineage || {{}}
      }};
      downloadText("green-ammonia-corridor-results.json", "application/json;charset=utf-8", JSON.stringify(payload, null, 2));
    }}

    function memoText() {{
      const corridor = selectedCorridor();
      const text = activeCopy();
      const scenario = scenarioCost(corridor);
      const status = parityStatus(corridor);
      return [
        text.memoTitle,
        `${{text.generated}}: ${{APP_DATA.generatedAt}}`,
        "",
        `${{text.memoSelected}}: ${{localizedCorridorName(corridor)}}`,
        `${{text.score}}: ${{status.label}}`,
        `${{text.deliveredCost}}: ${{formatUsd(scenario.deliveredCost, 0)}}/tNH3`,
        `${{text.greenPremiumVsCarbonAdjustedGrey}}: ${{formatSignedUsd(scenario.greenPremiumVsCarbonAdjustedGrey, 0)}}/tNH3`,
        `${{text.ammoniaPowerCost}}: ${{formatUsd(scenario.ammoniaPowerCost, 0)}}/MWh`,
        `${{text.powerParityGap}}: ${{formatSignedUsd(scenario.powerGapVsCleanFirm, 0)}}/MWh`,
        `${{text.bestFitEndUse}}: ${{localizedBestFitEndUse(scenario.bestFitEndUse)}}`,
        `${{text.distance}}: ${{formatNumber(scenario.effectiveDistanceKm, 0)}} km`,
        `${{text.routeAssumption}}: ${{localizedRouteType(corridor.shippingRoute?.routeType || localizedDataBasis(corridor.shippingDistanceBasis || ""))}}; ${{text.canalUsed}}: ${{localizedCanal(corridor.shippingRoute?.canalUsed || "")}}; ${{text.routeConfidence}}: ${{localizedConfidence(corridor.shippingRoute?.confidence || "")}}`,
        `${{text.memoPorts}}: ${{localizedPortName(corridor.exportPort)}} ${{text.portTo}} ${{localizedPortName(corridor.importPort)}}`,
        `${{text.endUse}}: ${{localizedEndUse(corridor.mainEndUse)}}`,
        "",
        text.memoCaveat
      ].join("\\n");
    }}

    function exportMemo() {{
      downloadText("green-ammonia-corridor-memo.txt", "text/plain;charset=utf-8", memoText());
    }}

    languageSelect.addEventListener("change", () => {{
      currentLanguage = copy[languageSelect.value] ? languageSelect.value : "en";
      updateLanguage();
    }});

    markerModeSelect.addEventListener("change", () => {{
      markerMode = markerModeSelect.value;
      refreshAll();
    }});

    mapStyleSelect.addEventListener("change", () => {{
      setMapStyle(mapStyleSelect.value);
    }});

    sidebarToggle.addEventListener("click", () => {{
      const collapsed = document.body.classList.toggle("sidebar-collapsed");
      sidebarToggle.textContent = collapsed ? ">" : "<";
      sidebarToggle.setAttribute("aria-expanded", String(!collapsed));
      window.setTimeout(() => {{
        if (map) map.invalidateSize();
      }}, 200);
    }});

    legendToggle.addEventListener("click", () => {{
      const collapsed = document.body.classList.toggle("legend-collapsed");
      legendToggle.textContent = collapsed ? "‹" : "›";
    }});

    document.querySelector("#expandPanel").addEventListener("click", () => {{
      document.body.classList.contains("analysis-open") ? closeAnalysis() : openAnalysis();
    }});
    document.querySelector("#compactPanel").addEventListener("click", closeAnalysis);
    document.querySelector("#resetView").addEventListener("click", resetHome);
    document.querySelector("#exportCsv").addEventListener("click", exportCsv);
    document.querySelector("#exportJson").addEventListener("click", exportJson);
    document.querySelector("#exportMemo").addEventListener("click", exportMemo);

    zoomRange.addEventListener("input", () => {{
      if (!map) return;
      const zoom = Number(zoomRange.value);
      map.setZoom(zoom, {{ animate: false }});
      zoomValue.textContent = zoom.toFixed(1);
    }});

    setupAccordionControls();
    updateLanguage();
    setupMap();
  </script>
</body>
</html>
"""

    output_path.write_text(html, encoding="utf-8")
