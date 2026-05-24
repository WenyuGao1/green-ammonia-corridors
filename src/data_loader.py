"""Data loading with optional online fetch and local fallback datasets.

The simulator keeps source types separate:

- curated corridor and route files under `data/` make every build reproducible;
- cache files under `data/raw/` hold optional online metadata for local QA;
- enrichment functions attach only the indicators required by the model and
  record source notes for the generated data-lineage panel.

That split is important for a public GitHub repository: readers can reproduce
the dashboard offline, while maintainers can still see where live-data adapters
belong.
"""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path

import pandas as pd

from src.config import (
    COUNTRY_METADATA_CACHE,
    CONVENTIONAL_AMMONIA_BENCHMARKS_CSV,
    DATA_DIR,
    FALLBACK_CORRIDORS_CSV,
    FALLBACK_EXPORT_REGIONS_CSV,
    IMPORT_MARKET_POWER_BENCHMARKS_CSV,
    ONLINE_TIMEOUT_SECONDS,
    OUTPUT_DIR,
    PROCESSED_DIR,
    RAW_DIR,
    REAL_SHIPPING_ROUTES_CSV,
    REST_COUNTRIES_URL,
    SHIPPING_ROUTE_GEOMETRIES_JSON,
    WORLD_BANK_API_BASE,
    WORLD_BANK_INDICATOR_CACHE,
    WORLD_BANK_INDICATORS,
)
from src.utils import clip_0_100, linear_score


REQUIRED_CORRIDOR_COLUMNS = {
    "corridor_id",
    "corridor_name",
    "exporter",
    "exporter_short",
    "importer",
    "importer_short",
    "export_port",
    "import_port",
    "export_lat",
    "export_lon",
    "import_lat",
    "import_lon",
    "renewable_electricity_usd_per_mwh",
    "renewable_resource_score",
    "port_readiness_score",
    "water_stress_penalty",
    "policy_infrastructure_score",
    "demand_market_score",
    "main_end_use_option",
}

REQUIRED_SHIPPING_ROUTE_COLUMNS = {
    "corridor_id",
    "route_type",
    "canal_used",
    "sea_distance_nm",
    "sea_distance_km",
    "estimated_days_at_13kn",
    "vessel_speed_knots",
    "source_name",
    "source_url",
    "confidence",
    "notes",
}

REQUIRED_CONVENTIONAL_BENCHMARK_COLUMNS = {
    "market_key",
    "market_label",
    "grey_nh3_delivered_usd_per_tonne",
    "blue_nh3_delivered_usd_per_tonne",
    "grey_nh3_carbon_intensity_tco2_per_tonne",
    "source_name",
    "source_url",
    "source_note",
    "data_quality",
}

REQUIRED_POWER_BENCHMARK_COLUMNS = {
    "market_key",
    "market_label",
    "wholesale_power_usd_per_mwh",
    "industrial_power_usd_per_mwh",
    "lng_power_benchmark_usd_per_mwh",
    "clean_firm_power_benchmark_usd_per_mwh",
    "carbon_price_usd_per_tco2",
    "source_name",
    "source_url",
    "source_note",
    "data_quality",
}

COUNTRY_ISO3_ALIASES = {
    "Australia": "AUS",
    "Japan": "JPN",
    "South Korea": "KOR",
    "India": "IND",
    "Rotterdam / Northwest Europe": "NLD",
    "Morocco": "MAR",
    "Chile": "CHL",
    "Oman": "OMN",
    "Germany / Netherlands": "DEU",
    "Saudi Arabia": "SAU",
    "Europe": "NLD",
    "Scotland / United Kingdom": "GBR",
    "Germany": "DEU",
    "Norway": "NOR",
    "Brazil": "BRA",
    "East China": "CHN",
    "Singapore": "SGP",
    "Namibia": "NAM",
}

WORLD_BANK_SOURCE_URLS = {
    "World Bank Indicators API": "https://datahelpdesk.worldbank.org/knowledgebase/articles/889392",
    "ER.H2O.FWST.ZS water stress": "https://data.worldbank.org/indicator/ER.H2O.FWST.ZS",
    "EG.ELC.RNEW.ZS renewable electricity output": "https://data.worldbank.org/indicator/EG.ELC.RNEW.ZS",
    "NY.GDP.MKTP.CD GDP current US$": "https://data.worldbank.org/indicator/NY.GDP.MKTP.CD",
}

DEFAULT_ROUTE_ASSUMPTIONS = {
    "AU_JP": (1.08, "Pacific route proxy; short detour allowance over great-circle distance."),
    "AU_KR": (1.08, "Pacific route proxy; short detour allowance over great-circle distance."),
    "IN_ROT": (1.22, "Arabian Sea to Northwest Europe proxy including Suez approach and routing constraints."),
    "MA_ROT": (1.08, "Atlantic route proxy with limited routing detour."),
    "CL_JP": (1.30, "Long Pacific route proxy; Haversine materially understates practical shipping distance."),
    "OM_NWE": (1.20, "Oman to Northwest Europe proxy including Suez approach and port routing."),
    "SA_EU": (1.18, "Red Sea to Europe proxy including Suez approach and terminal routing."),
    "SCT_DE": (1.12, "North Sea short-sea route proxy."),
    "NO_DE": (1.12, "North Sea short-sea route proxy."),
    "BR_EU": (1.12, "Atlantic route proxy with moderate port-routing allowance."),
    "AU_ECN": (1.10, "Australia to coastal China proxy through constrained Southeast Asian and western Pacific approaches."),
    "OM_JP": (1.18, "Oman to Japan proxy through Indian Ocean and Malacca approaches."),
    "NA_NWE": (1.13, "South Atlantic to Northwest Europe proxy with coastal approach allowance."),
    "AU_SG": (1.16, "Australia to Singapore proxy through Indonesian routing approaches."),
}


def ensure_project_directories() -> None:
    """Create generated-data and output folders required by the build."""

    for directory in (DATA_DIR, RAW_DIR, PROCESSED_DIR, OUTPUT_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def load_corridors(path: Path = FALLBACK_CORRIDORS_CSV) -> pd.DataFrame:
    """Load the curated fallback corridor dataset."""

    if not path.exists():
        raise FileNotFoundError(f"Fallback corridor dataset not found: {path}")

    df = pd.read_csv(path)
    missing = REQUIRED_CORRIDOR_COLUMNS.difference(df.columns)
    if missing:
        missing_cols = ", ".join(sorted(missing))
        raise ValueError(f"Fallback corridor dataset is missing required columns: {missing_cols}")

    numeric_columns = [
        "export_lat",
        "export_lon",
        "import_lat",
        "import_lon",
        "renewable_electricity_usd_per_mwh",
        "renewable_resource_score",
        "port_readiness_score",
        "water_stress_penalty",
        "policy_infrastructure_score",
        "demand_market_score",
    ]
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="raise")

    if "route_multiplier" not in df.columns:
        df["route_multiplier"] = df["corridor_id"].map(
            lambda corridor_id: DEFAULT_ROUTE_ASSUMPTIONS.get(str(corridor_id), (1.15, ""))[0]
        )
    else:
        df["route_multiplier"] = pd.to_numeric(df["route_multiplier"], errors="coerce").fillna(1.15)

    if "route_multiplier_note" not in df.columns:
        df["route_multiplier_note"] = df["corridor_id"].map(
            lambda corridor_id: DEFAULT_ROUTE_ASSUMPTIONS.get(
                str(corridor_id),
                (1.15, "Generic maritime detour proxy over Haversine distance."),
            )[1]
        )

    return df


def load_export_region_potential(path: Path = FALLBACK_EXPORT_REGIONS_CSV) -> pd.DataFrame:
    """Load export-region context shown in the dashboard support panels."""

    if not path.exists():
        logging.warning("Fallback export region potential dataset missing: %s", path)
        return pd.DataFrame()
    return pd.read_csv(path)


def _load_required_csv(
    path: Path,
    required_columns: set[str],
    dataset_name: str,
    numeric_columns: list[str],
) -> pd.DataFrame:
    """Load a small curated CSV and validate the schema used by model joins."""

    if not path.exists():
        logging.warning("%s dataset missing: %s", dataset_name, path)
        return pd.DataFrame()
    df = pd.read_csv(path, keep_default_na=False)
    missing = required_columns.difference(df.columns)
    if missing:
        missing_cols = ", ".join(sorted(missing))
        raise ValueError(f"{dataset_name} dataset is missing required columns: {missing_cols}")
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="raise")
    return df


def load_conventional_ammonia_benchmarks(
    path: Path = CONVENTIONAL_AMMONIA_BENCHMARKS_CSV,
) -> pd.DataFrame:
    """Load conventional/blue ammonia benchmark assumptions by import market."""

    return _load_required_csv(
        path=path,
        required_columns=REQUIRED_CONVENTIONAL_BENCHMARK_COLUMNS,
        dataset_name="Conventional ammonia benchmark",
        numeric_columns=[
            "grey_nh3_delivered_usd_per_tonne",
            "blue_nh3_delivered_usd_per_tonne",
            "grey_nh3_carbon_intensity_tco2_per_tonne",
        ],
    )


def load_import_market_power_benchmarks(
    path: Path = IMPORT_MARKET_POWER_BENCHMARKS_CSV,
) -> pd.DataFrame:
    """Load importer electricity and clean-firm power benchmark assumptions."""

    return _load_required_csv(
        path=path,
        required_columns=REQUIRED_POWER_BENCHMARK_COLUMNS,
        dataset_name="Import-market power benchmark",
        numeric_columns=[
            "wholesale_power_usd_per_mwh",
            "industrial_power_usd_per_mwh",
            "lng_power_benchmark_usd_per_mwh",
            "clean_firm_power_benchmark_usd_per_mwh",
            "carbon_price_usd_per_tco2",
        ],
    )


def load_shipping_routes(path: Path = REAL_SHIPPING_ROUTES_CSV) -> pd.DataFrame:
    """Load the auditable representative maritime route dataset.

    The file is deliberately separate from the corridor techno-economic data.
    That boundary makes it easy to replace the current curated route estimates
    with licensed maritime-routing API outputs, AIS-derived tracks, or a port
    distance table without touching the cost model or UI code.
    """

    if not path.exists():
        logging.warning("Shipping route dataset missing: %s", path)
        return pd.DataFrame()

    # Preserve literal strings such as "None" for canal usage. Pandas would
    # otherwise treat them as missing values, which makes the UI show "nan".
    routes = pd.read_csv(path, keep_default_na=False)
    missing = REQUIRED_SHIPPING_ROUTE_COLUMNS.difference(routes.columns)
    if missing:
        missing_cols = ", ".join(sorted(missing))
        raise ValueError(f"Shipping route dataset is missing required columns: {missing_cols}")

    numeric_columns = [
        "sea_distance_nm",
        "sea_distance_km",
        "estimated_days_at_13kn",
        "vessel_speed_knots",
    ]
    for column in numeric_columns:
        routes[column] = pd.to_numeric(routes[column], errors="raise")

    return routes


def load_shipping_route_geometries(
    path: Path = SHIPPING_ROUTE_GEOMETRIES_JSON,
) -> dict[str, list[list[float]]]:
    """Load representative maritime waypoint geometries for map rendering.

    This is a visualization layer, not a navigation product. Keeping the
    geometry in JSON lets a future version swap in AIS-derived or maritime API
    route polylines without changing the Leaflet rendering logic.
    """

    if not path.exists():
        logging.warning("Shipping route geometry dataset missing: %s", path)
        return {}

    try:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (json.JSONDecodeError, OSError) as exc:
        logging.warning("Could not read shipping route geometry file %s: %s", path, exc)
        return {}

    routes = payload.get("routes", {})
    cleaned: dict[str, list[list[float]]] = {}
    for corridor_id, waypoints in routes.items():
        if not isinstance(waypoints, list):
            continue
        clean_waypoints: list[list[float]] = []
        for point in waypoints:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                continue
            try:
                clean_waypoints.append([float(point[0]), float(point[1])])
            except (TypeError, ValueError):
                continue
        if len(clean_waypoints) >= 2:
            cleaned[str(corridor_id)] = clean_waypoints

    return cleaned


def apply_shipping_route_geometries(
    corridors: pd.DataFrame,
    route_geometries: dict[str, list[list[float]]],
) -> tuple[pd.DataFrame, list[str]]:
    """Attach route waypoint geometry to each corridor row."""

    df = corridors.copy()
    if not route_geometries:
        df["route_waypoints"] = None
        return df, [
            "Representative route geometry was unavailable; the map fell back to start/end route lines."
        ]

    df["route_waypoints"] = df["corridor_id"].map(
        lambda corridor_id: json.dumps(route_geometries.get(str(corridor_id), []))
    )
    df["route_geometry_basis"] = df["route_waypoints"].apply(
        lambda value: "representative_maritime_waypoints"
        if len(json.loads(value or "[]")) >= 2
        else "start_end_fallback"
    )
    matched = int((df["route_geometry_basis"] == "representative_maritime_waypoints").sum())
    return df, [
        f"Loaded representative maritime waypoint geometries for {matched}/{len(df)} corridors from {SHIPPING_ROUTE_GEOMETRIES_JSON.name}."
    ]


def apply_shipping_routes(
    corridors: pd.DataFrame,
    shipping_routes: pd.DataFrame,
) -> tuple[pd.DataFrame, list[str]]:
    """Merge representative maritime routes and derive route multipliers.

    `shipping_distance_km` remains the Haversine baseline calculated from port
    coordinates. When `sea_distance_km` is available, the cost model uses that
    sea-route distance directly. The route multiplier is still retained as a
    transparent diagnostic: it shows how much longer the representative maritime
    route is than the straight-line Haversine proxy.
    """

    df = corridors.copy()
    notes: list[str] = []

    if shipping_routes.empty:
        df["shipping_distance_basis"] = "haversine_with_default_multiplier"
        notes.append(
            "Representative shipping route dataset was unavailable; model used Haversine distance with default route multipliers."
        )
        return df, notes

    route_columns = [
        "corridor_id",
        "route_type",
        "canal_used",
        "sea_distance_nm",
        "sea_distance_km",
        "estimated_days_at_13kn",
        "vessel_speed_knots",
        "source_name",
        "source_url",
        "confidence",
        "notes",
    ]
    merged = df.merge(
        shipping_routes[route_columns].rename(
            columns={
                "notes": "shipping_route_notes",
                "confidence": "shipping_route_confidence",
                "source_name": "shipping_route_source_name",
                "source_url": "shipping_route_source_url",
            }
        ),
        on="corridor_id",
        how="left",
    )

    has_route = merged["sea_distance_km"].notna()
    # Keep the multiplier as an explanatory metric rather than the primary
    # distance input when sea-route data exists.
    merged.loc[has_route, "route_multiplier"] = (
        merged.loc[has_route, "sea_distance_km"]
        / merged.loc[has_route, "shipping_distance_km"].clip(lower=1.0)
    ).round(3)
    merged.loc[has_route, "route_multiplier_note"] = merged.loc[has_route].apply(
        lambda row: (
            f"Representative maritime route: {row['route_type']}; "
            f"canal: {row['canal_used']}; source confidence: {row['shipping_route_confidence']}."
        ),
        axis=1,
    )
    merged["shipping_distance_basis"] = "haversine_with_default_multiplier"
    merged.loc[has_route, "shipping_distance_basis"] = "representative_sea_route"

    matched = int(has_route.sum())
    notes.append(
        f"Loaded representative sea-route distances for {matched}/{len(merged)} corridors from {REAL_SHIPPING_ROUTES_CSV.name}; these are auditable route assumptions, not live AIS tracks."
    )
    if matched < len(merged):
        notes.append(
            "Corridors without a representative sea-route row fall back to Haversine distance with the default route multiplier."
        )

    return merged, notes


def try_fetch_country_metadata(cache_path: Path = COUNTRY_METADATA_CACHE) -> pd.DataFrame:
    """Fetch country metadata from Rest Countries API, with cache and fallback.

    This data is supplementary. The simulator does not depend on it for the MVP,
    so failures return an empty DataFrame.
    """

    try:
        import requests
    except ImportError:
        logging.warning("requests is not installed; skipping online country metadata fetch.")
        return _read_json_cache_as_frame(cache_path)

    try:
        response = requests.get(REST_COUNTRIES_URL, timeout=ONLINE_TIMEOUT_SECONDS)
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        logging.warning("Online country metadata fetch failed: %s", exc)
        return _read_json_cache_as_frame(cache_path)

    records: list[dict[str, object]] = []
    for item in payload:
        name_info = item.get("name", {}) or {}
        latlng = item.get("latlng", []) or []
        records.append(
            {
                "name": name_info.get("common"),
                "official_name": name_info.get("official"),
                "iso2": item.get("cca2"),
                "iso3": item.get("cca3"),
                "region": item.get("region"),
                "subregion": item.get("subregion"),
                "capital": ", ".join(item.get("capital", []) or []),
                "latitude": latlng[0] if len(latlng) >= 2 else None,
                "longitude": latlng[1] if len(latlng) >= 2 else None,
            }
        )

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with cache_path.open("w", encoding="utf-8") as handle:
            json.dump(records, handle, indent=2)
    except OSError as exc:
        logging.warning("Could not write country metadata cache: %s", exc)

    return pd.DataFrame(records)


def _read_json_cache_as_frame(cache_path: Path) -> pd.DataFrame:
    """Read an optional JSON cache into a DataFrame, failing softly."""

    if not cache_path.exists():
        return pd.DataFrame()
    try:
        with cache_path.open("r", encoding="utf-8") as handle:
            cached = json.load(handle)
        return pd.DataFrame(cached)
    except (json.JSONDecodeError, OSError) as exc:
        logging.warning("Could not read JSON cache %s: %s", cache_path, exc)
        return pd.DataFrame()


def _country_codes_for_corridors(corridors: pd.DataFrame) -> list[str]:
    """Resolve ISO3 codes needed by corridor-level online indicator requests."""

    codes: set[str] = set()
    for column in ("exporter", "importer"):
        for value in corridors[column].dropna().astype(str):
            code = COUNTRY_ISO3_ALIASES.get(value)
            if code:
                codes.add(code)
    return sorted(codes)


def _latest_non_null_world_bank_record(records: list[dict[str, object]]) -> dict[str, object] | None:
    """Choose the newest WDI observation that has both ISO code and value."""

    clean_records = [
        record
        for record in records
        if record.get("value") is not None and record.get("countryiso3code")
    ]
    if not clean_records:
        return None
    return sorted(clean_records, key=lambda record: int(record.get("date") or 0), reverse=True)[0]


def fetch_world_bank_corridor_indicators(
    corridors: pd.DataFrame,
    cache_path: Path = WORLD_BANK_INDICATOR_CACHE,
) -> tuple[pd.DataFrame, list[str]]:
    """Fetch online World Bank WDI indicators used as light model calibrators.

    The simulator remains fallback-first. On a normal online run this function
    requests fresh WDI values, writes a cache, and returns the latest available
    observation for each country/indicator. If the request fails, the latest
    cache is used so the project still builds reproducibly.
    """

    country_codes = _country_codes_for_corridors(corridors)
    if not country_codes:
        return pd.DataFrame(), ["World Bank indicator fetch skipped because no ISO3 country codes were available."]

    try:
        import requests
    except ImportError:
        logging.warning("requests is not installed; using cached World Bank indicators if available.")
        return _read_json_cache_as_frame(cache_path), ["World Bank indicator fetch skipped because requests is not installed."]

    records: list[dict[str, object]] = []
    notes: list[str] = []
    try:
        session = requests.Session()
        for friendly_name, indicator_code in WORLD_BANK_INDICATORS.items():
            fetched_count = 0
            failed_count = 0
            for country_code in country_codes:
                url = (
                    f"{WORLD_BANK_API_BASE}/country/{country_code}/indicator/{indicator_code}"
                    "?format=json&MRV=1"
                )
                try:
                    response = session.get(url, timeout=ONLINE_TIMEOUT_SECONDS)
                    response.raise_for_status()
                    payload = response.json()
                except Exception as exc:
                    failed_count += 1
                    logging.warning("World Bank request failed for %s %s: %s", country_code, indicator_code, exc)
                    continue
                rows = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
                latest = _latest_non_null_world_bank_record(rows)
                if not latest:
                    continue
                country = latest.get("country") or {}
                iso3 = str(latest.get("countryiso3code") or country_code)
                records.append(
                    {
                        "iso3": iso3,
                        "country": country.get("value") if isinstance(country, dict) else iso3,
                        "indicator_key": friendly_name,
                        "indicator_code": indicator_code,
                        "indicator_name": (latest.get("indicator") or {}).get("value")
                        if isinstance(latest.get("indicator"), dict)
                        else indicator_code,
                        "year": int(latest.get("date") or 0),
                        "value": float(latest.get("value")),
                        "source_url": f"https://data.worldbank.org/indicator/{indicator_code}",
                    }
                )
                fetched_count += 1
            notes.append(
                f"Fetched World Bank WDI indicator {indicator_code} for {fetched_count} corridor countries via {WORLD_BANK_API_BASE}; {failed_count} country requests failed."
            )
    except Exception as exc:
        logging.warning("World Bank indicator fetch failed: %s", exc)
        cached = _read_json_cache_as_frame(cache_path)
        if cached.empty:
            return cached, [f"World Bank WDI fetch failed and no cache was available: {exc}"]
        return cached, [f"World Bank WDI fetch failed; used cached indicators from {cache_path.name}: {exc}"]

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with cache_path.open("w", encoding="utf-8") as handle:
            json.dump(records, handle, indent=2)
    except OSError as exc:
        logging.warning("Could not write World Bank indicator cache: %s", exc)

    return pd.DataFrame(records), notes


def _indicator_lookup(indicators: pd.DataFrame) -> dict[tuple[str, str], dict[str, object]]:
    if indicators.empty:
        return {}
    return {
        (str(row["iso3"]), str(row["indicator_key"])): row.to_dict()
        for _, row in indicators.iterrows()
    }


def enrich_corridors_with_online_indicators(
    corridors: pd.DataFrame,
    indicators: pd.DataFrame,
) -> tuple[pd.DataFrame, list[str]]:
    """Blend online WDI indicators into selected screening scores.

    World Bank indicators are national proxies, not project-specific green
    ammonia inputs. For that reason they are blended lightly into fallback
    assumptions instead of replacing curated corridor engineering judgement.
    """

    df = corridors.copy()
    for column in (
        "water_stress_penalty",
        "renewable_resource_score",
        "policy_infrastructure_score",
        "demand_market_score",
    ):
        if column in df.columns:
            df[column] = df[column].astype(float)
    lookup = _indicator_lookup(indicators)
    if not lookup:
        df["online_data_status"] = "fallback only"
        return df, ["Online World Bank indicator enrichment unavailable; fallback scoring assumptions were used."]

    notes: list[str] = []
    for index, row in df.iterrows():
        exporter_iso3 = COUNTRY_ISO3_ALIASES.get(str(row["exporter"]), "")
        importer_iso3 = COUNTRY_ISO3_ALIASES.get(str(row["importer"]), "")
        df.at[index, "exporter_iso3"] = exporter_iso3
        df.at[index, "importer_iso3"] = importer_iso3

        water = lookup.get((exporter_iso3, "water_stress"))
        renewable = lookup.get((exporter_iso3, "renewable_electricity"))
        gdp = lookup.get((importer_iso3, "gdp_current_usd"))

        used_parts: list[str] = []
        if water:
            online_penalty = clip_0_100(float(water["value"]))
            fallback_penalty = float(row["water_stress_penalty"])
            df.at[index, "fallback_water_stress_penalty"] = fallback_penalty
            # National WDI water stress can hide project-specific coastal or
            # desert-site water constraints, so the curated corridor assumption
            # remains dominant.
            df.at[index, "water_stress_penalty"] = round(0.8 * fallback_penalty + 0.2 * online_penalty, 1)
            df.at[index, "wb_export_water_stress_pct"] = round(float(water["value"]), 2)
            df.at[index, "wb_export_water_stress_year"] = int(water["year"])
            used_parts.append(f"water stress {water['year']}")

        if renewable:
            fallback_policy = float(row["policy_infrastructure_score"])
            # Renewable electricity output is a deployment/maturity proxy, not
            # a physical solar/wind resource-potential metric. Use it only as a
            # small policy/infrastructure calibration signal.
            online_deployment_score = linear_score(float(renewable["value"]), 0.0, 80.0)
            df.at[index, "fallback_policy_infrastructure_score"] = fallback_policy
            df.at[index, "policy_infrastructure_score"] = round(0.9 * fallback_policy + 0.1 * online_deployment_score, 1)
            df.at[index, "wb_export_renewable_electricity_pct"] = round(float(renewable["value"]), 2)
            df.at[index, "wb_export_renewable_electricity_year"] = int(renewable["year"])
            used_parts.append(f"renewable electricity {renewable['year']}")

        if gdp:
            fallback_demand = float(row["demand_market_score"])
            gdp_value = max(float(gdp["value"]), 1.0)
            online_demand = linear_score(math.log10(gdp_value), 10.0, 13.8)
            df.at[index, "fallback_demand_market_score"] = fallback_demand
            df.at[index, "demand_market_score"] = round(0.75 * fallback_demand + 0.25 * online_demand, 1)
            df.at[index, "wb_import_gdp_current_usd"] = round(gdp_value, 0)
            df.at[index, "wb_import_gdp_year"] = int(gdp["year"])
            used_parts.append(f"GDP {gdp['year']}")

        df.at[index, "online_data_status"] = "; ".join(used_parts) if used_parts else "fallback only"

    notes.append(
        "World Bank WDI indicators were blended as screening proxies: exporter water stress, exporter renewable electricity output, and importer GDP."
    )
    return df, notes


def build_data_lineage(
    corridors: pd.DataFrame,
    indicators: pd.DataFrame,
    source_notes: list[str],
) -> dict[str, object]:
    """Build a compact audit object for HTML display and JSON export."""

    source_catalog = [
        {
            "name": "Curated fallback corridor dataset",
            "type": "local fallback",
            "fields": [
                "ports",
                "coordinates",
                "renewable electricity price",
                "resource score",
                "port readiness",
                "policy score",
                "end-use label",
            ],
            "path": str(FALLBACK_CORRIDORS_CSV.relative_to(DATA_DIR.parent)),
            "url": "",
        },
        {
            "name": "Representative shipping route dataset",
            "type": "local route table",
            "fields": [
                "sea-route distance",
                "nautical miles",
                "canal used",
                "route type",
                "estimated days at 13 kn",
                "source confidence",
            ],
            "path": str(REAL_SHIPPING_ROUTES_CSV.relative_to(DATA_DIR.parent)),
            "url": "https://docs.searates.com/reference/distance/introduction",
        },
        {
            "name": "Representative shipping route geometry",
            "type": "local waypoint geometry",
            "fields": [
                "map waypoints",
                "sea-lane passages",
                "canal/strait routing",
                "dateline-safe polyline geometry",
            ],
            "path": str(SHIPPING_ROUTE_GEOMETRIES_JSON.relative_to(DATA_DIR.parent)),
            "url": "",
        },
        {
            "name": "Conventional ammonia benchmark",
            "type": "local benchmark table",
            "fields": [
                "grey ammonia delivered benchmark",
                "blue ammonia delivered benchmark",
                "grey ammonia carbon intensity",
                "benchmark source note",
            ],
            "path": str(CONVENTIONAL_AMMONIA_BENCHMARKS_CSV.relative_to(DATA_DIR.parent)),
            "url": "https://www.iea.org/reports/ammonia-technology-roadmap",
        },
        {
            "name": "Import-market power benchmark",
            "type": "local benchmark table",
            "fields": [
                "wholesale power benchmark",
                "industrial power benchmark",
                "LNG-to-power benchmark",
                "clean-firm power benchmark",
                "carbon price proxy",
            ],
            "path": str(IMPORT_MARKET_POWER_BENCHMARKS_CSV.relative_to(DATA_DIR.parent)),
            "url": "https://www.iea.org/reports/electricity-2026/prices",
        },
        {
            "name": "World Bank WDI water stress",
            "type": "online API + cache",
            "fields": ["exporter water-stress proxy"],
            "path": str(WORLD_BANK_INDICATOR_CACHE.relative_to(DATA_DIR.parent)),
            "url": WORLD_BANK_SOURCE_URLS["ER.H2O.FWST.ZS water stress"],
        },
        {
            "name": "World Bank WDI renewable electricity output",
            "type": "online API + cache",
            "fields": ["exporter renewable-deployment proxy"],
            "path": str(WORLD_BANK_INDICATOR_CACHE.relative_to(DATA_DIR.parent)),
            "url": WORLD_BANK_SOURCE_URLS["EG.ELC.RNEW.ZS renewable electricity output"],
        },
        {
            "name": "World Bank WDI GDP current US$",
            "type": "online API + cache",
            "fields": ["importer market-size proxy"],
            "path": str(WORLD_BANK_INDICATOR_CACHE.relative_to(DATA_DIR.parent)),
            "url": WORLD_BANK_SOURCE_URLS["NY.GDP.MKTP.CD GDP current US$"],
        },
        {
            "name": "REST Countries",
            "type": "online API + cache",
            "fields": ["country metadata"],
            "path": str(COUNTRY_METADATA_CACHE.relative_to(DATA_DIR.parent)),
            "url": REST_COUNTRIES_URL,
        },
        {
            "name": "Route multiplier assumptions",
            "type": "screening assumption",
            "fields": ["maritime route multiplier over Haversine"],
            "path": "src/data_loader.py",
            "url": "",
        },
    ]

    indicator_count = 0 if indicators.empty else len(indicators)
    corridor_records: list[dict[str, object]] = []
    for _, row in corridors.iterrows():
        route_waypoints_raw = row.get("route_waypoints", "[]")
        try:
            route_waypoint_count = (
                len(json.loads(route_waypoints_raw))
                if isinstance(route_waypoints_raw, str)
                else 0
            )
        except json.JSONDecodeError:
            route_waypoint_count = 0
        corridor_records.append(
            {
                "corridor_id": str(row["corridor_id"]),
                "corridor_name": str(row["corridor_name"]),
                "route_multiplier": float(row.get("route_multiplier", 1.0)),
                "route_multiplier_note": str(row.get("route_multiplier_note", "")),
                "shipping_distance_basis": str(row.get("shipping_distance_basis", "")),
                "haversine_distance_km": float(row.get("haversine_distance_km", row.get("shipping_distance_km", 0.0))),
                "sea_distance_km": float(row["sea_distance_km"])
                if pd.notna(row.get("sea_distance_km"))
                else None,
                "route_type": str(row.get("route_type", "")),
                "canal_used": str(row.get("canal_used", "")),
                "route_geometry_basis": str(row.get("route_geometry_basis", "")),
                "route_waypoint_count": route_waypoint_count,
                "estimated_days_at_13kn": float(row["estimated_days_at_13kn"])
                if pd.notna(row.get("estimated_days_at_13kn"))
                else None,
                "shipping_route_confidence": str(row.get("shipping_route_confidence", "")),
                "online_data_status": str(row.get("online_data_status", "fallback only")),
                "fallback_fields": [
                    "port coordinates",
                    "power price",
                    "resource potential score",
                    "port readiness score",
                    "policy score",
                    "end-use label",
                ],
                "online_fields": [
                    field
                    for field, value in {
                        "World Bank water stress": row.get("wb_export_water_stress_pct"),
                        "World Bank renewable electricity output": row.get("wb_export_renewable_electricity_pct"),
                        "World Bank importer GDP": row.get("wb_import_gdp_current_usd"),
                        "Representative sea-route distance": row.get("sea_distance_km"),
                        "Representative map route geometry": row.get("route_geometry_basis"),
                        "Conventional ammonia benchmark": row.get("conv_grey_nh3_delivered_usd_per_tonne"),
                        "Import-market power benchmark": row.get("power_clean_firm_power_benchmark_usd_per_mwh"),
                    }.items()
                    if pd.notna(value)
                ],
            }
        )

    return {
        "indicator_record_count": indicator_count,
        "source_catalog": source_catalog,
        "source_notes": source_notes,
        "corridors": corridor_records,
        "caveats": [
            "World Bank indicators are national proxies and do not replace project-site due diligence.",
            "Representative shipping routes are curated screening estimates and do not yet represent live AIS tracks or commercial freight quotes.",
            "Map polylines use representative maritime waypoints to show realistic routing shape; they are not navigational charts.",
            "Route multipliers are retained as diagnostics over Haversine distance, not as a substitute for route-by-route maritime due diligence.",
            "Conventional ammonia and power-market benchmarks are screening proxies for parity analysis, not forward price forecasts.",
            "Port readiness, project power price, and policy scores remain curated assumptions until replaced by dedicated datasets.",
        ],
    }
