"""Green Ammonia Trade Corridor Simulator build pipeline.

Run from the project root:
    python main.py

This creates:
    output/green_ammonia_trade_corridor_simulator.html

The project is intentionally fallback-first. Curated local corridor and route
datasets always provide a complete screening dashboard, while optional online
metadata and World Bank indicators add auditable context when a network is
available. Keeping the orchestration in this module makes it clear which
artifacts are source inputs, which are generated audit outputs, and which final
HTML file is meant for sharing.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import pandas as pd

from src.config import (
    BASE_DIR,
    DATA_LINEAGE_JSON,
    EngineeringAssumptions,
    OUTPUT_DIR,
    OUTPUT_HTML,
    PROCESSED_DIR,
    ScoreWeights,
)
from src.benchmark_model import (
    apply_conventional_ammonia_benchmarks,
    benchmark_source_notes,
)
from src.cost_model import calculate_costs
from src.data_loader import (
    WORLD_BANK_SOURCE_URLS,
    build_data_lineage,
    enrich_corridors_with_online_indicators,
    ensure_project_directories,
    fetch_world_bank_corridor_indicators,
    load_corridors,
    load_conventional_ammonia_benchmarks,
    load_export_region_potential,
    load_import_market_power_benchmarks,
    load_shipping_route_geometries,
    load_shipping_routes,
    apply_shipping_route_geometries,
    apply_shipping_routes,
    try_fetch_country_metadata,
)
from src.distance import add_shipping_distance
from src.parity_model import calculate_break_even_metrics
from src.power_model import (
    apply_power_benchmarks,
    calculate_ammonia_power_competitiveness,
)
from src.scoring import calculate_feasibility_scores
from src.visualization import write_dashboard_html


def parse_args() -> argparse.Namespace:
    """Parse build options for reproducible online or offline dashboard runs."""

    parser = argparse.ArgumentParser(
        description="Generate a standalone green ammonia trade corridor dashboard."
    )
    parser.add_argument(
        "--skip-online",
        action="store_true",
        help="Skip optional online country metadata fetch and use local fallback data only.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_HTML,
        help="Output HTML file path. Defaults to output/green_ammonia_trade_corridor_simulator.html.",
    )
    return parser.parse_args()


def main() -> Path:
    """Run the complete corridor-screening build and return the HTML path."""

    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    # Directory creation is kept at the pipeline boundary so every downstream
    # module can assume that cache, processed-data, and output folders exist.
    ensure_project_directories()
    assumptions = EngineeringAssumptions()
    weights = ScoreWeights()

    # The curated corridor table is the authoritative MVP input. Online data is
    # enrichment only; a failed API call must never prevent a local build.
    logging.info("Loading fallback corridor dataset.")
    corridors = load_corridors()
    export_regions = load_export_region_potential()
    conventional_benchmarks = load_conventional_ammonia_benchmarks()
    power_benchmarks = load_import_market_power_benchmarks()

    # These notes are written into the HTML and lineage JSON. They make the
    # dashboard self-documenting when the standalone file is shared outside the
    # Python repository.
    source_notes: list[str] = [
        "Corridor ports, resource scores, policy scores, and readiness inputs use the curated fallback datasets in data/.",
        "Shipping distance starts with Haversine geometry and is replaced by representative sea-route distance when a row exists in data/real_shipping_routes.csv.",
        "Corridor selection context: IRENA frames Europe with North Africa and the Middle East and Australia with Asian markets: https://www.irena.org/apps/DigitalArticles/Global_hydrogen_trade.html",
        "Trade context: IEA notes ammonia dominates announced low-emissions hydrogen trade projects and Europe is a major target import market: https://www.iea.org/reports/global-hydrogen-review-2024/trade-and-infrastructure",
        "Singapore ammonia hub context: EMA and MPA are studying imported low- or zero-carbon ammonia for power generation and bunkering: https://www.mpa.gov.sg/media-centre/details/consortium-appointed-for-next-phase-of-study-on-low--or-zero-carbon-ammonia-power-generation-and-bunkering-solution",
    ]
    source_notes.extend(benchmark_source_notes(conventional_benchmarks, power_benchmarks))

    world_bank_indicators = None
    if args.skip_online:
        source_notes.append("Online country metadata fetch was skipped by user option.")
        source_notes.append("World Bank WDI indicator enrichment was skipped by user option.")
    else:
        # Rest Countries is supplementary metadata today. It demonstrates the
        # cache/fallback pattern for future country-level source additions.
        country_metadata = try_fetch_country_metadata()
        if country_metadata.empty:
            source_notes.append(
                "Online country metadata fetch was unavailable; dashboard used the local fallback corridor dataset."
            )
        else:
            source_notes.append(
                f"Fetched and cached country metadata for {len(country_metadata)} countries from Rest Countries API."
            )

        # WDI values are national proxies rather than project-site measurements,
        # so `enrich_corridors_with_online_indicators` blends them lightly with
        # curated scores instead of replacing engineering judgement outright.
        world_bank_indicators, wb_notes = fetch_world_bank_corridor_indicators(corridors)
        source_notes.extend(wb_notes)
        corridors, enrichment_notes = enrich_corridors_with_online_indicators(corridors, world_bank_indicators)
        source_notes.extend(enrichment_notes)

    source_notes.extend(
        f"{label}: {url}" for label, url in WORLD_BANK_SOURCE_URLS.items()
    )
    source_notes.append("REST Countries v3.1 country metadata: https://restcountries.com/v3.1/all?fields=name,cca2,cca3,region,subregion,latlng,capital")

    # Logistics are built in three auditable stages:
    # 1. preserve a baseline port-to-port great-circle distance;
    # 2. replace it with representative sea-route distance when available;
    # 3. attach map waypoints so visuals follow sea-lane shapes instead of
    #    misleading straight chords through land.
    corridors = add_shipping_distance(corridors)
    shipping_routes = load_shipping_routes()
    corridors, shipping_notes = apply_shipping_routes(corridors, shipping_routes)
    source_notes.extend(shipping_notes)
    route_geometries = load_shipping_route_geometries()
    corridors, geometry_notes = apply_shipping_route_geometries(corridors, route_geometries)
    source_notes.extend(geometry_notes)
    corridors = calculate_costs(corridors, assumptions)
    corridors = calculate_feasibility_scores(corridors, assumptions, weights)
    corridors = apply_power_benchmarks(corridors, power_benchmarks)
    corridors = apply_conventional_ammonia_benchmarks(
        corridors,
        conventional_benchmarks,
        assumptions,
    )
    corridors = calculate_ammonia_power_competitiveness(corridors, assumptions)
    corridors = calculate_break_even_metrics(corridors, assumptions)

    # Processed CSV and lineage JSON are generated audit artifacts. They are
    # useful during analysis and local QA, but ignored from the public source
    # tree so the curated inputs remain the version-controlled data contract.
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    processed_path = PROCESSED_DIR / "corridor_results.csv"
    corridors.to_csv(processed_path, index=False)
    logging.info("Wrote processed results to %s", processed_path.relative_to(BASE_DIR))

    lineage = build_data_lineage(
        corridors=corridors,
        indicators=world_bank_indicators
        if world_bank_indicators is not None
        else pd.DataFrame(),
        source_notes=source_notes,
    )
    DATA_LINEAGE_JSON.write_text(
        json.dumps(lineage, indent=2),
        encoding="utf-8",
    )
    logging.info("Wrote data lineage to %s", DATA_LINEAGE_JSON.relative_to(BASE_DIR))

    output_path = args.output
    if not output_path.is_absolute():
        output_path = BASE_DIR / output_path
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # The HTML writer embeds model outputs, translations, controls, and charts
    # into one shareable dashboard file. No Dash or application server is
    # required after this step.
    write_dashboard_html(
        corridors=corridors,
        export_regions=export_regions,
        assumptions=assumptions,
        source_notes=source_notes,
        data_lineage=lineage,
        output_path=output_path,
    )

    logging.info("Wrote standalone dashboard to %s", output_path)
    return output_path


if __name__ == "__main__":
    main()
