# Green Ammonia Trade Corridor Simulator

Interactive screening dashboard for future green ammonia trade corridors.

> **Live demo:** GitHub Pages is configured to serve the dashboard from the
> repository Pages URL after the repository is published and the Pages workflow
> completes. The root Pages URL redirects to the interactive HTML artifact in
> `output/`.

The project combines a techno-economic cost model, representative maritime
routes, geospatial corridor comparison, scenario controls, and transparent data
lineage in one browser-openable HTML file:

```text
output/green_ammonia_trade_corridor_simulator.html
```

It is designed as a portfolio-quality analysis project rather than an
investment-grade engineering study. The dashboard helps answer an early-stage
question:

> If renewable electricity is converted into hydrogen and then ammonia, which
> international export-import corridors look relatively attractive once
> production cost, shipping distance, import handling, market fit, readiness,
> and water stress are screened together?

## Screenshots

Dashboard overview:

![Dashboard overview](docs/screenshots/dashboard_overview.png)

Expanded analysis panel:

![Expanded analysis](docs/screenshots/dashboard_analysis.png)

Chinese interface:

![Chinese interface](docs/screenshots/dashboard_chinese.png)

## Project Overview

Low-cost renewable electricity can be converted into green hydrogen through
electrolysis. Hydrogen can then be synthesized into ammonia through the
Haber-Bosch process. Green ammonia matters because it can act as:

- Fertiliser and chemical feedstock
- Marine fuel candidate
- Hydrogen carrier
- Long-duration storage medium
- Power generation fuel
- Globally traded Power-to-X commodity

This simulator screens a curated set of future corridor archetypes, including:

- Australia to Japan, South Korea, East China, and Singapore
- Morocco, Namibia, Brazil, India, Oman, and Saudi Arabia to European markets
- Oman to Japan
- Scotland / North Sea and Norway to Germany
- Chile to Japan

## Why Green Ammonia Matters

Ammonia is not simply "hydrogen in another form." It creates a trade-off space
that is useful for analysis:

- It already has industrial handling experience and global commodity context.
- It carries hydrogen more densely than compressed gaseous hydrogen.
- It can serve direct ammonia demand as well as derivative energy demand.
- It adds synthesis, storage, import, safety, and possible cracking costs.
- It makes geography matter: renewable resource quality, water availability,
  shipping lanes, import terminals, and demand centers all shape viability.

The dashboard is built to make those trade-offs visible instead of collapsing
them into one opaque number.

## What The Dashboard Does

The generated HTML opens directly into a full-screen map-first interface.
The information panel stays on the left, following the interaction style of the
reference `scotland-wind` project used during development.

| Feature | Analytical meaning | How to use it |
| --- | --- | --- |
| Full-screen trade map | Shows export nodes, import nodes, and the geographic shape of each corridor. | Pan, zoom, hover, and select a route from the map or left panel. |
| Representative maritime polylines | Replaces misleading straight chords with sea-lane waypoint geometry for screening visualization. | Use route shape to discuss maritime exposure, but do not treat it as a navigational chart or AIS vessel track. |
| Route hover and selected-corridor detail | Connects each line to delivered cost, distance, H2-equivalent cost, score, canal context, and end-use framing. | Hover for quick comparison; click or select a corridor for the detailed panel. |
| Trade corridor ranking | Ranks corridors by the current feasibility score and keeps cost/distance beside the ranking. | Compare where economic, market, and readiness signals point in the same or different directions. |
| Cost ranking bars | Makes delivered ammonia cost differences legible instead of showing labels alone. | Open the cost ranking panel and compare bar lengths under the current scenario. |
| Cost breakdown | Separates H2 input, Haber-Bosch, storage/loading, shipping, and import terminal contributions. | Use it to identify whether a route is dominated by electricity/H2 economics or logistics. |
| Feasibility score components | Breaks the composite ranking into economics, readiness, and strategic fit. | Expand analysis mode before explaining why the cheapest route is not always the highest-priority route. |
| Scenario / sensitivity panel | Tests how corridors respond to changing electricity price, shipping cost, electrolyser efficiency, route multiplier, cracking cost, and end-use scenario. | Move sliders or choose presets; the browser recalculates cost-dependent outputs without rerunning Python. |
| End-use selector | Distinguishes direct ammonia uses from hydrogen cracking cases. | Switch between portfolio, fertiliser/chemicals, marine fuel, power generation, and hydrogen cracking views. |
| English / Chinese language switcher | Makes the dashboard easier to present to different audiences. | Use the language dropdown in the sidebar header. Reference names and source URLs stay in their original form where translation would be misleading. |
| Expandable sidebar | Preserves the map-first layout while giving dense analysis room on smaller screens. | Use compact/analysis controls and panel accordions instead of trying to read every panel at once. |
| `Other` accordion | Groups methodology, screening indicators, simulator context, corridor-selection rationale, data lineage, sources, and disclaimers. | Open it when presenting assumptions, data quality, or limitations. |
| Data lineage display | Exposes which inputs are curated, which indicators were fetched online, and which sources affected the current build. | Use it to discuss evidence quality and reproducibility before interpreting results. |

## How To Read The Dashboard

1. Start with the map to understand trade geography and route concentration.
2. Select one corridor from the map or corridor list.
3. Read delivered cost and feasibility score together. They answer different
   questions: cost is an economic output; feasibility is a screening composite.
4. Open the cost breakdown to see whether production or logistics dominates.
5. Change one scenario variable at a time. Electricity price and electrolyser
   efficiency mostly affect H2 input cost; shipping cost and route multiplier
   mostly expose route-length sensitivity; cracking cost matters when the target
   product is delivered hydrogen.
6. Open `Other` before making claims about realism, source quality, or corridor
   selection.

## Methodology

The model is a screening-level geospatial and techno-economic workflow:

1. Load curated corridor, export-region, sea-route, and route-geometry datasets.
2. Optionally fetch live country metadata and World Bank WDI indicators.
3. Preserve Haversine port-to-port distance as an offline geometric baseline.
4. Prefer representative sea-route distance where a route record exists.
5. Attach maritime waypoint geometry for map visualization.
6. Calculate hydrogen, ammonia, shipping, terminal, and cracking-related costs.
7. Score each corridor with explainable economic, readiness, and strategic
   dimensions.
8. Write a standalone HTML dashboard plus local processed audit artifacts.

The model separates three layers:

- **Economic layer:** delivered ammonia cost, H2-equivalent cost, route-adjusted
  distance, cracking sensitivity, and cost breakdown.
- **Readiness layer:** port readiness, policy/infrastructure signal, and water
  availability signal.
- **Strategic layer:** demand-market fit and renewable resource quality.

## Cost Model

All cost assumptions live in `src/config.py`. Field names encode units where
practical.

```text
CRF =
    WACC * (1 + WACC)^lifetime
  / ((1 + WACC)^lifetime - 1)

annual_H2_kg_per_kW =
    electrolyser_capacity_factor * 8,760
  / electrolyser_kWh_per_kgH2

electrolyser_CAPEX_contribution_USD_per_kgH2 =
    (annualized_CAPEX_USD_per_kW_year + fixed_O&M_USD_per_kW_year)
  / annual_H2_kg_per_kW
  + stack_replacement_adder

electricity_cost_component_USD_per_kgH2 =
    renewable_electricity_price_USD_per_MWh
  * electrolyser_kWh_per_kgH2
  / 1,000

LCOH_USD_per_kgH2 =
    electricity_cost_component
  + electrolyser_CAPEX_contribution
  + water_and_O&M_adder

H2_input_cost_USD_per_tNH3 =
    LCOH_USD_per_kgH2 * 176.5

production_cost_USD_per_tNH3 =
    H2_input_cost
  + Haber_Bosch_cost
  + ammonia_storage_loading_cost

shipping_cost_USD_per_tNH3 =
    effective_shipping_distance_km / 1,000
  * shipping_cost_USD_per_tNH3_per_1,000km

delivered_cost_USD_per_tNH3 =
    production_cost
  + shipping_cost
  + import_terminal_cost

delivered_cost_USD_per_kgH2_equivalent =
    delivered_cost_USD_per_tNH3 / 176.5
```

For hydrogen cracking views:

```text
delivered_H2_after_cracking_USD_per_kgH2 =
    delivered_cost_USD_per_kgH2_equivalent
  + cracking_cost_USD_per_kgH2
```

## Feasibility Scoring Model

The feasibility score ranges from 0 to 100. It is designed for transparent
relative ranking, not project sanctioning.

```text
Composite corridor score =
  0.3150 * delivered_cost_score
+ 0.1350 * distance_score
+ 0.1200 * port_readiness_score
+ 0.1050 * policy_infrastructure_score
+ 0.0750 * water_availability_score
+ 0.1375 * demand_market_score
+ 0.1125 * renewable_resource_score
```

The dashboard also groups the dimensions into explanation layers:

```text
Economic score =
  0.70 * delivered_cost_score
+ 0.30 * distance_score

Readiness score =
  0.40 * port_readiness_score
+ 0.35 * policy_infrastructure_score
+ 0.25 * water_availability_score

Strategic score =
  0.55 * demand_market_score
+ 0.45 * renewable_resource_score
```

Interpretation rules:

- Lower delivered cost receives a higher delivered-cost score.
- Shorter effective shipping distance receives a higher distance score.
- Higher water stress lowers water availability score.
- Demand, policy, port, and resource fields are screening indicators that should
  be replaced with project-specific evidence for diligence work.

## Indicator Dictionary And Calculation Details

This section defines the main metrics shown in the dashboard and the generated
processed table. All project units are kept explicit because ammonia trade
screening mixes hydrogen units, ammonia units, route units, and normalized
scores.

### Logistics and route indicators

| Indicator | Unit | Calculation or definition | Data basis and dashboard role |
| --- | --- | --- | --- |
| `export_lat`, `export_lon`, `import_lat`, `import_lon` | decimal degrees | Representative port coordinates. | Curated corridor input used for nodes, route baselines, and map interaction. |
| `haversine_distance_km` | km | Great-circle port distance from the Haversine formula using Earth radius `6,371.0088 km`. | Offline geometric baseline. It is retained for auditability and route-multiplier comparison. |
| `sea_distance_km` | km | Representative port-to-port maritime distance when a route row is available. | Loaded from `data/real_shipping_routes.csv`; preferred over Haversine for cost-driving distance. |
| `sea_distance_nm` | nautical miles | Representative sea-route distance in nautical-mile units. | Route context shown with route source, canal use, sailing-day proxy, and confidence. |
| `route_multiplier` | multiple | If sea-route distance exists: `sea_distance_km / haversine_distance_km`. Otherwise use the curated detour proxy for that corridor. | Explains how much straight-line geometry understates maritime distance. |
| `effective_shipping_distance_km` | km | `sea_distance_km` when available; otherwise `haversine_distance_km * route_multiplier`. | Shipping-cost and distance-score input in the Python base case. |
| Scenario effective distance | km | `base_route_distance_km * scenario_route_multiplier`, where `base_route_distance_km` is the available sea-route or route-adjusted fallback distance. | Browser-side route-stress sensitivity. It changes shipping cost and distance-dependent scoring. |
| `estimated_days_at_13kn` | days | Route-table sea distance divided by the screening vessel-speed proxy where supplied. | Route context only; it does not currently change cost equations. |
| `route_waypoints` | latitude/longitude sequence | Representative maritime polyline points. | Map visualization input. It shapes the displayed line but is not a navigational route. |

### Cost indicators

| Indicator | Unit | Calculation | Dashboard role |
| --- | --- | --- | --- |
| Renewable electricity price | USD/MWh | Curated corridor assumption, optionally multiplied in-browser by the electricity-price scenario percentage. | Primary production-cost sensitivity. |
| `electricity_cost_usd_per_kg_h2` | USD/kgH2 | `electricity_price_USD_per_MWh * electrolyser_kWh_per_kgH2 / 1,000`. | Electricity part of green hydrogen cost. |
| `electrolyser_cost_usd_per_kg_h2` | USD/kgH2 | `(annualized_CAPEX_USD_per_kW_year + fixed_O&M_USD_per_kW_year) / annual_H2_kg_per_kW + stack_replacement_adder`. | Financialized electrolyser contribution to hydrogen cost. |
| `water_and_om_usd_per_kg_h2` | USD/kgH2 | Central assumption in `src/config.py`. | Non-electricity screening adder inside LCOH. |
| `lcoh_usd_per_kg_h2` | USD/kgH2 | `electricity_cost + electrolyser_cost + water_and_O&M`. | Green hydrogen cost before ammonia synthesis. |
| `h2_input_cost_usd_per_tonne_nh3` | USD/tNH3 | `LCOH_USD_per_kgH2 * 176.5 kgH2/tNH3`. | Usually the dominant delivered-ammonia cost component. |
| `haber_bosch_cost_usd_per_tonne_nh3` | USD/tNH3 | Central synthesis assumption. | Ammonia conversion component in the stacked cost bar. |
| `storage_loading_cost_usd_per_tonne_nh3` | USD/tNH3 | Central storage/loading assumption. | Export-side ammonia handling component. |
| `production_cost_usd_per_tonne_nh3` | USD/tNH3 | `H2_input_cost + Haber_Bosch_cost + storage_loading_cost`. | Production subtotal before shipping and import terminal. |
| `shipping_cost_usd_per_tonne_nh3` | USD/tNH3 | `effective_shipping_distance_km / 1,000 * shipping_cost_USD_per_tNH3_per_1,000km`. | Route-length cost contribution. |
| `import_terminal_cost_usd_per_tonne_nh3` | USD/tNH3 | Central import-terminal assumption. | Import handling adder. |
| `delivered_cost_usd_per_tonne_nh3` | USD/tNH3 | `production_cost + shipping_cost + import_terminal_cost`. | Main delivered-ammonia ranking metric. |
| `delivered_cost_usd_per_kg_h2_equivalent` | USD/kgH2-eq | `delivered_cost_USD_per_tNH3 / 176.5`. | Hydrogen-equivalent comparison metric while ammonia remains the delivered carrier. |
| `delivered_h2_after_cracking_usd_per_kg_h2` | USD/kgH2 | `delivered_cost_USD_per_kgH2_equivalent + cracking_cost_USD_per_kgH2`. | Hydrogen cracking scenario metric. |
| `avoided_tco2_per_tonne_nh3` | tCO2/tNH3 | Central comparison assumption for conventional ammonia intensity avoided. | Optional context field; not a full lifecycle carbon accounting result. |

### Screening-input indicators

| Indicator | Scale | Calculation or definition | Current evidence basis |
| --- | --- | --- | --- |
| `renewable_resource_score` | 0-100 | Curated renewable export-potential screen for the corridor/export region. | Local fallback dataset. It is not directly replaced by national renewable-electricity output. |
| `port_readiness_score` | 0-100 | Curated assessment of port and ammonia-handling readiness for screening comparison. | Local fallback dataset. |
| `policy_infrastructure_score` | 0-100 | Base case uses curated policy/infrastructure score. When World Bank renewable-electricity output is available, `0.9 * fallback_policy_score + 0.1 * linear_score(renewable_electricity_pct, 0, 80)`. | Local fallback plus light national deployment proxy enrichment. |
| `demand_market_score` | 0-100 | Base case uses curated importer demand score. When World Bank GDP is available, `0.75 * fallback_demand_score + 0.25 * linear_score(log10(GDP_USD), 10.0, 13.8)`. | Local fallback plus light importer market-size proxy enrichment. |
| `water_stress_penalty` | 0-100 penalty | Base case uses curated corridor penalty. When World Bank water stress is available, `0.8 * fallback_penalty + 0.2 * clipped_WDI_water_stress_pct`. | Local fallback plus light exporter national water-stress proxy enrichment. |
| `water_availability_score` | 0-100 | `100 - water_stress_penalty`, clipped to `0-100`. | Water dimension used in feasibility scoring. |
| `main_end_use_option` | text | Curated end-use framing for the corridor. | Used for explanation and scenario interpretation rather than as a direct cost equation. |

`linear_score(value, worst, best)` maps a high-is-better indicator onto
`0-100`, clipped at the bounds. The online WDI enrichments are deliberately
small because national indicators are only proxies for project-specific port,
resource, water, and offtake conditions.

### Score indicators

| Indicator | Scale | Calculation | Interpretation |
| --- | --- | --- | --- |
| `delivered_cost_score` | 0-100 | `inverse_linear_score(delivered_cost, 450, 1,050)`. | Lower delivered ammonia cost scores higher. |
| `distance_score` | 0-100 | `inverse_linear_score(effective_shipping_distance_km, 500, 20,000)`. | Shorter route-adjusted shipping distance scores higher. |
| `economic_score` | 0-100 | `0.70 * delivered_cost_score + 0.30 * distance_score`. | Cost and logistics burden. |
| `readiness_score` | 0-100 | `0.40 * port_readiness_score + 0.35 * policy_infrastructure_score + 0.25 * water_availability_score`. | Implementation screen. |
| `strategic_score` | 0-100 | `0.55 * demand_market_score + 0.45 * renewable_resource_score`. | Resource-market fit screen. |
| `feasibility_score` | 0-100 | Weighted composite defined in the scoring section above. | Main route ranking score. |
| `feasibility_band` | text | `High` for `>=80`; `Competitive` for `>=65`; `Watchlist` for `>=50`; otherwise `Early-stage`. | Qualitative screen label, not a bankability rating. |

`inverse_linear_score(value, best, worst)` returns `100` at or below the
best-value anchor, `0` at or above the worst-value anchor, and a clipped linear
interpolation between those anchors.

### Scenario, uncertainty, and risk indicators

| Indicator | Calculation | Meaning |
| --- | --- | --- |
| Electricity-price scenario | `corridor_base_electricity_price * electricity_multiplier_pct / 100`. | Re-tests production cost under cheaper or more expensive renewable power. |
| Shipping-cost scenario | Replaces the base `USD/tNH3 per 1,000 km` shipping adder in the browser. | Re-tests route economics under freight-cost stress. |
| Electrolyser-efficiency scenario | Replaces `kWh/kgH2` in electricity cost and browser-side electrolyser CAPEX contribution. | Re-tests H2 production economics and conversion sensitivity. |
| Route-multiplier scenario | Multiplies the base route distance used by the browser scenario. | Tests route detours or stress beyond the stored corridor route assumption. |
| Cracking-cost scenario | Adds `USD/kgH2` after import. | Matters when interpreting ammonia as a hydrogen carrier rather than a direct ammonia product. |
| Screening uncertainty | Starts at `10%`, then adds `4%` for fallback-only online-data status, `3%` for scenario distance above `10,000 km`, `2.5%` for port readiness below `70`, and `1.5%` for delivered cost above `USD 800/tNH3`; clipped to `10-24%`. | Creates the displayed screening delivered-cost range. |
| Confidence label | `High` if uncertainty `<=12%`; `Medium` if `<=18%`; otherwise `Low`. | Communicates screening-data confidence, not statistical confidence. |
| Risk tags | Rule-based labels from water availability, long/short route, delivered cost, cracking exposure, and port readiness thresholds. | Presentation aid for discussing what drives caution or attractiveness. |

Scenario controls recalculate delivered cost, H2-equivalent cost, delivered H2
after cracking, the cost breakdown, the cost range, `delivered_cost_score`,
`distance_score`, and all score aggregates that depend on those two score
components. They do not overwrite the curated data files or automatically
replace resource, port, demand, policy, or water screening inputs.

## Corridor Selection

The corridor map is curated around representative future international trade
axes rather than every announced ammonia project.

The starting set covers:

- Australia to Northeast Asia
- Middle East and North Africa to Europe
- Atlantic exporters serving Europe
- Long-haul Pacific cases
- North Sea regional benchmark routes

Four additional corridors broaden the comparison:

- `Australia -> East China` adds a Northeast Asia import case while leaving
  China's domestic production competition outside this import screen.
- `Oman -> Japan` adds Middle East to Northeast Asia diversification.
- `Namibia -> Rotterdam / Northwest Europe` adds an emerging Southern Africa
  export route for Europe.
- `Australia -> Singapore` adds a shorter Asia-Pacific hub case for port,
  power, and ammonia bunkering discussions.

The same rationale appears inside the dashboard under `Other`.

## Data Sources And Assumptions

The repository is fallback-first so it runs reliably offline.

### Version-controlled local inputs

| File | Purpose |
| --- | --- |
| `data/fallback_corridors.csv` | Corridor identifiers, representative ports, coordinates, electricity-price assumptions, readiness scores, policy signals, demand signals, water-stress penalties, and end-use labels. |
| `data/fallback_export_regions.csv` | Export-region resource context and fallback potential scores. |
| `data/real_shipping_routes.csv` | Auditable representative sea-route distance rows, source labels, canal use, sailing-day estimate, and confidence. |
| `data/shipping_route_geometries.json` | Waypoint polylines for map route rendering. |

### Optional online enrichment

Normal runs attempt to fetch:

- Rest Countries country metadata.
- World Bank WDI `ER.H2O.FWST.ZS` as an exporter water-stress proxy.
- World Bank WDI `EG.ELC.RNEW.ZS` as an exporter renewable-electricity
  deployment proxy.
- World Bank WDI `NY.GDP.MKTP.CD` as an importer market-size proxy.

Live values are cached under `data/raw/` during local runs. Generated caches are
ignored from the public source tree because they vary by run date and network
availability.

World Bank indicators are national screening proxies. They are blended lightly
with curated assumptions and should not be interpreted as project-site resource,
water, permitting, or offtake diligence.

### Shipping realism boundary

Shipping support is more realistic than a straight-line world map:

- Cost distance can use a representative sea-route row instead of Haversine.
- Route records show canal context, sailing-day proxy, route source, and
  confidence.
- Map lines follow representative maritime waypoints to avoid obvious land
  crossings in the visual story.

It is still not a commercial voyage model:

- It is not live AIS.
- It is not a navigational route.
- It does not model canal fees, weather rerouting, piracy/security premiums,
  berth waiting time, vessel boil-off/fuel curves, charter rates, or port
  congestion.

Routes are representative maritime waypoints for screening visualization, not
AIS-derived vessel tracks or navigational routes.

## Repository Layout

```text
green_ammonia_trade_corridor_simulator/
├── main.py
├── requirements.txt
├── README.md
├── LICENSE
├── data/
│   ├── fallback_corridors.csv
│   ├── fallback_export_regions.csv
│   ├── real_shipping_routes.csv
│   ├── shipping_route_geometries.json
│   ├── raw/                 # Optional online caches, ignored except .gitkeep
│   └── processed/           # Generated audit artifacts, ignored except .gitkeep
├── docs/
│   └── screenshots/         # Public showcase images for README and posts
├── output/
│   └── green_ammonia_trade_corridor_simulator.html
└── src/
    ├── config.py
    ├── data_loader.py
    ├── distance.py
    ├── cost_model.py
    ├── scoring.py
    ├── visualization.py
    └── utils.py
```

## How To Run

Create a virtual environment if desired, then install dependencies:

```bash
pip install -r requirements.txt
```

Build the dashboard with optional online enrichment:

```bash
python main.py
```

Build the dashboard fully offline from curated local inputs:

```bash
python main.py --skip-online
```

Write to a different HTML path:

```bash
python main.py --output output/custom_dashboard.html
```

Open the generated HTML file in a browser:

```text
output/green_ammonia_trade_corridor_simulator.html
```

The dashboard is not a Dash server. The HTML can be opened locally. The map UI
uses Leaflet plus public tiled basemaps to match the intended professional GIS
look, so an internet connection is needed for polished map tiles and CDN-hosted
Leaflet assets.

## Generated Outputs

| Output | Meaning |
| --- | --- |
| `output/green_ammonia_trade_corridor_simulator.html` | Shareable interactive dashboard. |
| `data/processed/corridor_results.csv` | Local tabular model output for inspection or downstream charts. |
| `data/processed/data_lineage.json` | Local audit object describing sources and enrichment status used in the HTML. |
| `data/raw/*.json` | Optional online caches created during network-enabled builds. |

Only the final dashboard HTML and curated source inputs are intended as public
repository artifacts by default. Generated cache and QA files are ignored.

## Online Demo With GitHub Pages

The repository includes `.github/workflows/pages.yml`. On each push to `main`,
GitHub Actions uploads the tracked `output/` directory as the Pages artifact and
deploys it to the repository GitHub Pages site. `output/index.html` redirects
the Pages root URL to the standalone interactive dashboard.

After publication, the README live-demo callout should be updated to the final
Pages URL, typically:

```text
https://<github-user>.github.io/<repository-name>/
```

For this project, the intended repository slug is:

```text
green-ammonia-trade-corridor-simulator
```

Pages for custom workflows must be enabled for the repository if GitHub does
not enable the workflow deployment automatically.

## Maintenance Notes

- Change assumptions and score weights in `src/config.py`.
- Add corridors in `data/fallback_corridors.csv`.
- Add auditable sea-route distance rows in `data/real_shipping_routes.csv`.
- Add or refine route map geometry in `data/shipping_route_geometries.json`.
- Keep source notes and data-lineage behavior in `src/data_loader.py`.
- Keep dashboard interaction, language strings, layout, and browser-side
  sensitivity logic in `src/visualization.py`.
- Keep techno-economic calculations out of the visualization layer unless a
  browser-only scenario control explicitly needs the equivalent calculation.

## Limitations

This is not an investment-grade project finance, FEED, vessel scheduling, or
port engineering model. It excludes:

- Hourly renewable generation, curtailment, storage, and electrolyser dispatch
- Grid connection, land, desalination, brine management, and site permitting
- EPC contingency, taxes, depreciation, financing structure, and offtake credit
- Detailed import/export terminal expansion CAPEX
- Certification, subsidy, carbon-price, and regulation pathways by market
- AIS-derived vessel routing, freight quotes, weather routing, canal fees, and
  port waiting time
- Safety zoning and ammonia risk engineering
- Domestic production competition inside importer regions

## Future Improvements

Useful next extensions:

- Carrier comparison across ammonia, methanol, liquid hydrogen, LOHC, and green
  iron / DRI
- Project-site solar/wind, water, grid, and permitting datasets
- Vessel-class shipping model with charter, canal, fuel, and terminal waiting
  assumptions
- Policy and certification scoring by importing market
- Carbon-price and avoided-emissions cases
- Scenario export to CSV, JSON, and presentation-ready figures
- Automated tests for cost equations, score normalization, translation coverage,
  and route-geometry validation

## Disclaimer

This simulator is for comparative screening, education, and portfolio
demonstration. It is not investment advice, a shipping instruction, or a
substitute for engineering, commercial, environmental, legal, and safety due
diligence.

## License

This project is released under the MIT License. See `LICENSE`. External data
sources, APIs, map tiles, and referenced websites remain subject to their own
terms and attribution requirements.
