"""Central project configuration and engineering assumptions.

This module is the first place to edit when the simulator changes scope. It
collects portable filesystem paths, optional online source identifiers, cost
assumptions, and composite-score weights so analytical modules do not hide
scenario constants inside plotting or data-loading code.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


# Resolve all paths from the repository root instead of the process working
# directory. That keeps `python main.py`, IDE runs, and Windows/macOS paths
# consistent.
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUT_DIR = BASE_DIR / "output"

FALLBACK_CORRIDORS_CSV = DATA_DIR / "fallback_corridors.csv"
FALLBACK_EXPORT_REGIONS_CSV = DATA_DIR / "fallback_export_regions.csv"
REAL_SHIPPING_ROUTES_CSV = DATA_DIR / "real_shipping_routes.csv"
SHIPPING_ROUTE_GEOMETRIES_JSON = DATA_DIR / "shipping_route_geometries.json"
CONVENTIONAL_AMMONIA_BENCHMARKS_CSV = DATA_DIR / "conventional_ammonia_benchmarks.csv"
IMPORT_MARKET_POWER_BENCHMARKS_CSV = DATA_DIR / "import_market_power_benchmarks.csv"
COUNTRY_METADATA_CACHE = RAW_DIR / "country_metadata_restcountries.json"
WORLD_BANK_INDICATOR_CACHE = RAW_DIR / "world_bank_corridor_indicators.json"
DATA_LINEAGE_JSON = PROCESSED_DIR / "data_lineage.json"
OUTPUT_HTML = OUTPUT_DIR / "green_ammonia_trade_corridor_simulator.html"

REST_COUNTRIES_URL = (
    "https://restcountries.com/v3.1/all"
    "?fields=name,cca2,cca3,region,subregion,latlng,capital"
)
# WDI codes stay explicit because they are also displayed in the dashboard's
# data-lineage panel and README for source transparency.
WORLD_BANK_API_BASE = "https://api.worldbank.org/v2"
WORLD_BANK_INDICATORS = {
    "water_stress": "ER.H2O.FWST.ZS",
    "renewable_electricity": "EG.ELC.RNEW.ZS",
    "gdp_current_usd": "NY.GDP.MKTP.CD",
}
ONLINE_TIMEOUT_SECONDS = 15


@dataclass(frozen=True)
class EngineeringAssumptions:
    """Screening-level assumptions.

    Units are encoded in field names where practical.
    """

    # Material conversion and electrolysis operating assumptions.
    h2_kg_per_tonne_nh3: float = 176.5
    electrolyser_kwh_per_kg_h2: float = 52.0

    # Electrolyser financialization inputs. The cost model converts these into
    # an annualized USD/kgH2 contribution via the capital recovery factor.
    electrolyser_capex_usd_per_kw: float = 850.0
    electrolyser_fixed_om_pct_capex_per_year: float = 0.025
    electrolyser_stack_replacement_usd_per_kg_h2: float = 0.08
    electrolyser_capacity_factor: float = 0.55
    project_wacc: float = 0.08
    project_lifetime_years: int = 20

    # The next two fields are kept for readable audit output and future
    # sensitivity extensions. The current CAPEX contribution is calculated from
    # the financialization inputs above; water/O&M remains a simple adder.
    electrolyser_capex_usd_per_kg_h2: float = 0.72
    water_and_om_usd_per_kg_h2: float = 0.22

    # Green ammonia synthesis, terminal, and shipping adders in delivered-cost
    # units. Changing these values updates both the Python outputs and the
    # scenario defaults embedded in the browser app.
    haber_bosch_usd_per_tonne_nh3: float = 105.0
    ammonia_storage_loading_usd_per_tonne_nh3: float = 35.0
    shipping_usd_per_tonne_nh3_per_1000km: float = 18.0
    import_terminal_usd_per_tonne_nh3: float = 45.0
    cracking_cost_usd_per_kg_h2: float = 1.20
    conventional_nh3_tco2_per_tonne_nh3: float = 2.4

    # End-use competitiveness assumptions. These turn delivered ammonia into
    # two decision-relevant comparisons: conventional ammonia parity and
    # ammonia-fired power parity against local electricity benchmarks.
    nh3_lhv_mwh_per_tonne: float = 5.17
    ammonia_power_generation_efficiency: float = 0.42
    ammonia_power_variable_om_usd_per_mwh: float = 12.0
    ammonia_power_nox_retrofit_adder_usd_per_mwh: float = 8.0
    default_carbon_price_usd_per_tco2: float = 100.0

    # Benchmark-score anchors are wider than corridor delivered-cost anchors
    # because power conversion and carbon parity gaps can be much larger than
    # route-to-route differences in delivered ammonia cost.
    green_premium_score_best_usd_per_tonne_nh3: float = -50.0
    green_premium_score_worst_usd_per_tonne_nh3: float = 500.0
    power_gap_score_best_usd_per_mwh: float = -20.0
    power_gap_score_worst_usd_per_mwh: float = 260.0

    # Scoring anchors convert engineering metrics into normalized 0-100 values.
    # They are not market forecasts; they define the screening comparison frame.
    delivered_cost_score_best_usd_per_tonne_nh3: float = 450.0
    delivered_cost_score_worst_usd_per_tonne_nh3: float = 1050.0
    distance_score_best_km: float = 500.0
    distance_score_worst_km: float = 20000.0

    default_end_use_scenario: str = "portfolio"


@dataclass(frozen=True)
class ScoreWeights:
    """Weights for the 0-100 corridor feasibility score.

    The weights sum to one and are intentionally visible in configuration so a
    future analyst can create an alternative score philosophy without changing
    the cost equations or visualization template.
    """

    renewable_resource_score: float = 0.1125
    delivered_cost_score: float = 0.3150
    port_readiness_score: float = 0.1200
    demand_market_score: float = 0.1375
    policy_infrastructure_score: float = 0.1050
    water_availability_score: float = 0.0750
    distance_score: float = 0.1350

    def as_dict(self) -> dict[str, float]:
        return {
            "renewable_resource_score": self.renewable_resource_score,
            "delivered_cost_score": self.delivered_cost_score,
            "port_readiness_score": self.port_readiness_score,
            "demand_market_score": self.demand_market_score,
            "policy_infrastructure_score": self.policy_infrastructure_score,
            "water_availability_score": self.water_availability_score,
            "distance_score": self.distance_score,
        }
