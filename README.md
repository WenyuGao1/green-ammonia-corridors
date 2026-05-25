# Green Ammonia Trade Corridor Simulator

Interactive feasibility dashboard for future green ammonia trade corridors and
renewable-energy commodity trade.

> **Live demo:** Open the interactive dashboard on
> [GitHub Pages](https://wenyugao1.github.io/green-ammonia-corridors/).
> The Pages root redirects to the standalone HTML artifact in `output/`.

The project combines a techno-economic cost model, representative maritime
routes, geospatial corridor comparison, conventional-ammonia parity checks,
ammonia-to-power parity checks, scenario controls, and transparent data lineage
in one browser-openable HTML file:

```text
output/green_ammonia_trade_corridor_simulator.html
```

It is designed as a portfolio-quality analysis project rather than an
investment-grade engineering study. The dashboard helps answer an early-stage
question:

> Can green ammonia become a practical carrier for global renewable-energy
> trade, and under what delivered-cost, carbon-price, power-market, and end-use
> assumptions does that claim start to look credible?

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
| Route hover and selected-corridor detail | Connects each line to delivered cost, green premium versus carbon-adjusted grey ammonia, implied ammonia-to-power cost, power gap, and a plain-language parity status. | Hover for quick comparison; click or select a corridor for the detailed panel. |
| Trade corridor ranking with cost bars | Opens directly as a delivered-cost ranking from low to high. Each corridor row also shows green premium, power-parity gap, parity status, and a horizontal cost bar. | Open the Trade Corridors accordion to compare route economics and select a corridor without moving to a separate ranking panel. |
| Conventional-ammonia benchmark panel | Compares green ammonia delivered cost with grey ammonia and carbon-adjusted grey ammonia reference levels. | Use it to discuss whether green ammonia is still a premium product or can approach commodity parity under a carbon-price case. |
| Power-use benchmark panel | Converts delivered ammonia into an implied USD/MWh electricity cost and compares it with LNG-to-power and clean-firm power benchmarks. | Use it to test the stronger claim that ammonia can move renewable energy globally, not just move ammonia as a chemical. |
| Cost breakdown | Separates H2 input, Haber-Bosch, storage/loading, shipping, and import terminal contributions. | Use it to identify whether a route is dominated by electricity/H2 economics or logistics. |
| Combined corridor analysis workbench | Places cost/parity analysis on the left and five scenario sliders on the right, so users can adjust electricity price, carbon price, electrolyser efficiency, clean-firm power benchmark, and shipping cost while watching the selected route update. | Select a corridor, open Analysis mode, and move one slider at a time to see commodity-parity and power-parity results change in-browser. |
| English / Chinese language switcher | Makes the dashboard easier to present to different audiences. | Use the language dropdown in the sidebar header. Reference names and source URLs stay in their original form where translation would be misleading. |
| Expandable sidebar | Preserves the map-first layout while giving dense analysis room on smaller screens. | Use compact/analysis controls and panel accordions instead of trying to read every panel at once. |
| `Other` accordion | Groups methodology, screening indicators, simulator context, corridor-selection rationale, data lineage, sources, and disclaimers. | Open it when presenting assumptions, data quality, or limitations. |
| Data lineage display | Exposes which inputs are curated, which indicators were fetched online, and which sources affected the current build. | Use it to discuss evidence quality and reproducibility before interpreting results. |

## How To Read The Dashboard

1. Start with the map to understand trade geography and route concentration.
2. Select one corridor from the map or corridor list.
3. Read delivered cost, green premium, power-parity gap, and carrier viability
   together. Delivered cost is not enough by itself; the core question is
   whether green ammonia is close to a real destination-market benchmark.
4. Open the benchmark comparison to see whether the route is closer to
   conventional ammonia parity, power-use parity, or neither.
5. Open the cost breakdown to see whether production or logistics dominates.
6. Change one scenario variable at a time. The public workbench exposes five
   headline controls: electricity price, carbon price, electrolyser efficiency,
   clean-firm power benchmark, and shipping cost. Electricity and electrolyser
   efficiency mostly affect H2 input cost; carbon price changes grey-ammonia
   parity; clean-firm power value changes the power-generation case; shipping
   cost exposes logistics sensitivity.
7. Open `Other` before making claims about realism, source quality, or corridor
   selection.

## Methodology

The model is a screening-level geospatial and techno-economic workflow:

1. Load curated corridor, export-region, sea-route, and route-geometry datasets.
2. Optionally fetch live country metadata and World Bank WDI indicators.
3. Preserve Haversine port-to-port distance as an offline geometric baseline.
4. Prefer representative sea-route distance where a route record exists.
5. Attach maritime waypoint geometry for map visualization.
6. Calculate hydrogen, ammonia, shipping, terminal, and cracking-related costs.
7. Attach conventional ammonia and import-market power benchmark tables.
8. Calculate green premium, carbon-price parity, implied ammonia-to-power cost,
   and power-market parity gaps.
9. Score each corridor with explainable route-readiness and carrier-viability
   dimensions.
10. Write a standalone HTML dashboard plus local processed audit artifacts.

The model separates three layers:

- **Economic layer:** delivered ammonia cost, H2-equivalent cost, route-adjusted
  distance, cracking sensitivity, and cost breakdown.
- **Readiness layer:** port readiness, policy/infrastructure signal, and water
  availability signal.
- **Strategic layer:** demand-market fit and renewable resource quality.
- **Benchmark layer:** grey/blue ammonia parity, carbon-adjusted grey ammonia
  parity, implied ammonia-to-power cost, and local power-benchmark gap.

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

For conventional-ammonia parity:

```text
carbon_adjusted_grey_NH3_USD_per_tNH3 =
    grey_NH3_delivered_benchmark_USD_per_tNH3
  + carbon_price_USD_per_tCO2
  * grey_NH3_carbon_intensity_tCO2_per_tNH3

green_premium_vs_grey_USD_per_tNH3 =
    delivered_green_NH3_USD_per_tNH3
  - grey_NH3_delivered_benchmark_USD_per_tNH3

green_premium_vs_carbon_adjusted_grey_USD_per_tNH3 =
    delivered_green_NH3_USD_per_tNH3
  - carbon_adjusted_grey_NH3_USD_per_tNH3

carbon_price_required_for_grey_parity_USD_per_tCO2 =
    green_premium_vs_grey_USD_per_tNH3
  / grey_NH3_carbon_intensity_tCO2_per_tNH3
```

For ammonia-to-power parity:

```text
MWh_e_per_tNH3 =
    NH3_LHV_MWh_per_tNH3
  * ammonia_power_generation_efficiency

ammonia_to_power_cost_USD_per_MWh =
    delivered_green_NH3_USD_per_tNH3 / MWh_e_per_tNH3
  + ammonia_power_variable_O&M_USD_per_MWh
  + NOx_or_retrofit_adder_USD_per_MWh

power_gap_vs_clean_firm_USD_per_MWh =
    ammonia_to_power_cost_USD_per_MWh
  - clean_firm_power_benchmark_USD_per_MWh

break_even_delivered_NH3_for_power_parity_USD_per_tNH3 =
    (clean_firm_power_benchmark_USD_per_MWh - generation_adders_USD_per_MWh)
  * MWh_e_per_tNH3
```

## Feasibility And Carrier-Viability Scoring Model

The dashboard front end is intentionally simplified around one question:
how close is each corridor to commodity or power-use parity?

The map and route list use a compact parity-proximity score derived from two
benchmark gaps:

```text
commodity_competitiveness_score =
    inverse_linear_score(
      green_premium_vs_carbon_adjusted_grey,
      best = -50 USD/tNH3,
      worst = 500 USD/tNH3
    )

power_competitiveness_score =
    inverse_linear_score(
      power_gap_vs_clean_firm,
      best = -20 USD/MWh,
      worst = 260 USD/MWh
    )

displayed_parity_score =
  0.56 * commodity_competitiveness_score
+ 0.44 * power_competitiveness_score
```

The selected-corridor panel reports the result as a plain-language status:

```text
Competitive:
  green premium vs carbon-adjusted grey <= 0
  OR power gap vs clean firm <= 0

Near parity:
  green premium vs carbon-adjusted grey <= 100 USD/tNH3
  OR power gap vs clean firm <= 75 USD/MWh

Premium market:
  green premium vs carbon-adjusted grey <= 260 USD/tNH3
  OR power gap vs clean firm <= 180 USD/MWh

Not yet competitive:
  all gaps are above those thresholds
```

The backend still calculates the fuller route-readiness and end-use scores for
audit and future extension, but they are no longer foregrounded in the main UI.
This keeps the presentation focused on the project thesis rather than on a
large scoring framework.

The route-readiness score ranges from 0 to 100. It is designed for transparent
relative ranking if a maintainer wants to inspect or reuse it later.

```text
Route-readiness score =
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

End-use viability is still generated in `data/processed/corridor_results.csv`
because green ammonia may be more plausible first as fertiliser/chemical
feedstock or marine fuel than as a large-scale power fuel:

```text
fertiliser_viability_score =
  0.55 * commodity_competitiveness_score
+ 0.25 * demand_market_score
+ 0.20 * port_readiness_score

marine_fuel_viability_score =
  0.45 * commodity_competitiveness_score
+ 0.25 * port_readiness_score
+ 0.30 * policy_infrastructure_score

power_viability_score =
  0.60 * power_competitiveness_score
+ 0.25 * policy_infrastructure_score
+ 0.15 * demand_market_score

hydrogen_carrier_viability_score =
  0.60 * cracked_H2_cost_score
+ 0.25 * policy_infrastructure_score
+ 0.15 * demand_market_score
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
| Browser effective distance | km | `base_route_distance_km * route_multiplier_state`, where `base_route_distance_km` is the available sea-route or route-adjusted fallback distance. The public workbench currently keeps `route_multiplier_state = 1`; the hook remains for future route-stress scenarios. | Browser-side distance used by shipping cost and distance-dependent scoring. |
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

### Benchmark and parity indicators

| Indicator | Unit | Calculation | Dashboard role |
| --- | --- | --- | --- |
| `conv_grey_nh3_delivered_usd_per_tonne` | USD/tNH3 | Import-market benchmark from `data/conventional_ammonia_benchmarks.csv`. | Reference cost for conventional grey ammonia. |
| `conv_blue_nh3_delivered_usd_per_tonne` | USD/tNH3 | Import-market benchmark from `data/conventional_ammonia_benchmarks.csv`. | Reference cost for blue ammonia comparison. |
| `conv_grey_nh3_carbon_intensity_tco2_per_tonne` | tCO2/tNH3 | Screening carbon-intensity proxy disclosed in the benchmark table. | Converts carbon price into a carbon-adjusted grey-ammonia benchmark. |
| `carbon_adjusted_grey_nh3_cost_usd_per_tonne` | USD/tNH3 | `grey_NH3_benchmark + carbon_price * grey_NH3_carbon_intensity`. | Tests whether green ammonia approaches fossil ammonia under a carbon-cost case. |
| `green_premium_vs_grey_usd_per_tonne` | USD/tNH3 | `delivered_green_NH3 - grey_NH3_benchmark`. | Plain green premium before carbon-price adjustment. |
| `green_premium_vs_carbon_adjusted_grey_usd_per_tonne` | USD/tNH3 | `delivered_green_NH3 - carbon_adjusted_grey_NH3`. | Main commodity-parity signal shown in the UI. Lower or negative is better. |
| `green_premium_vs_blue_usd_per_tonne` | USD/tNH3 | `delivered_green_NH3 - blue_NH3_benchmark`. | Helps compare green ammonia against a lower-carbon conventional alternative. |
| `carbon_price_required_for_grey_parity_usd_per_tco2` | USD/tCO2 | `green_premium_vs_grey / grey_NH3_carbon_intensity`, clipped at zero. | Break-even carbon-price diagnostic for grey-ammonia parity. |
| `power_clean_firm_power_benchmark_usd_per_mwh` | USD/MWh | Import-market benchmark from `data/import_market_power_benchmarks.csv`. | Reference value for clean, firm, dispatchable power. |
| `power_lng_power_benchmark_usd_per_mwh` | USD/MWh | Import-market benchmark from `data/import_market_power_benchmarks.csv`. | Reference value for LNG-to-power comparison. |
| `ammonia_to_power_cost_usd_per_mwh` | USD/MWh | `delivered_green_NH3 / (NH3_LHV * power_efficiency) + power_generation_adders`. | Converts delivered ammonia into an implied electricity cost. |
| `power_gap_vs_clean_firm_usd_per_mwh` | USD/MWh | `ammonia_to_power_cost - clean_firm_power_benchmark`. | Main power-use parity signal. Lower or negative is better. |
| `power_gap_vs_lng_usd_per_mwh` | USD/MWh | `ammonia_to_power_cost - LNG_power_benchmark`. | Shows how far ammonia power remains from fossil fuel power economics. |
| `break_even_delivered_nh3_for_power_parity_usd_per_tonne` | USD/tNH3 | `(clean_firm_power_benchmark - generation_adders) * MWh_e_per_tNH3`. | Delivered-ammonia cost target required for power parity. |
| `break_even_power_price_for_power_parity_usd_per_mwh` | USD/MWh renewable electricity | Solves the delivered-cost equation for renewable electricity price using the power-parity delivered-NH3 target. | Shows how low production electricity must become for ammonia power to compete. |
| `break_even_power_price_for_grey_parity_usd_per_mwh` | USD/MWh renewable electricity | Solves the delivered-cost equation for renewable electricity price using the carbon-adjusted grey-ammonia target. | Shows how low production electricity must become for commodity parity. |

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
| `feasibility_score` | 0-100 | Route-readiness weighted composite defined in the scoring section above. | Supporting route-quality diagnostic. |
| `commodity_competitiveness_score` | 0-100 | Inverse score of `green_premium_vs_carbon_adjusted_grey_usd_per_tonne` using the configured best/worst anchors. | Commodity-parity score. |
| `power_competitiveness_score` | 0-100 | Inverse score of `power_gap_vs_clean_firm_usd_per_mwh` using the configured best/worst anchors. | Power-use parity score. |
| `energy_carrier_viability_score` | 0-100 | `0.45 * commodity_competitiveness + 0.40 * power_competitiveness + 0.15 * policy_infrastructure`. | Backend diagnostic retained for audit and future extension; the main UI now uses the simpler parity status. |
| `fertiliser_viability_score` | 0-100 | Commodity competitiveness plus demand and port readiness weighting. | Direct ammonia end-use signal. |
| `marine_fuel_viability_score` | 0-100 | Commodity competitiveness plus port and policy weighting. | Maritime fuel / bunkering signal. |
| `power_viability_score` | 0-100 | Power competitiveness plus policy and demand weighting. | Ammonia-to-power signal. |
| `hydrogen_carrier_viability_score` | 0-100 | Cracked-H2 cost score plus policy and demand weighting. | Imported hydrogen carrier signal. |
| `best_fit_end_use` | text | Highest score among the four end-use viability scores. | Helps explain where the corridor is most plausible first. |
| `feasibility_band` / `energy_carrier_viability_band` | text | `High` for `>=80`; `Competitive` for `>=65`; `Watchlist` for `>=50`; otherwise `Early-stage`. | Qualitative screen label, not a bankability rating. |

`inverse_linear_score(value, best, worst)` returns `100` at or below the
best-value anchor, `0` at or above the worst-value anchor, and a clipped linear
interpolation between those anchors.

### Scenario, uncertainty, and risk indicators

| Indicator | Calculation | Meaning |
| --- | --- | --- |
| Electricity-price scenario | `corridor_base_electricity_price * electricity_multiplier_pct / 100`. | Re-tests production cost under cheaper or more expensive renewable power. |
| Shipping-cost scenario | Replaces the base `USD/tNH3 per 1,000 km` shipping adder in the browser. | Re-tests route economics under freight-cost stress. |
| Electrolyser-efficiency scenario | Replaces `kWh/kgH2` in electricity cost and browser-side electrolyser CAPEX contribution. | Re-tests H2 production economics and conversion sensitivity. |
| Carbon-price scenario | Adjusts the carbon price applied to grey-ammonia carbon intensity. | Tests whether carbon pricing can close the commodity green premium. |
| Clean-firm power benchmark scenario | Adjusts the local clean-firm power value benchmark. | Tests whether ammonia power is being compared against a low-value or high-value electricity service. |
| Screening uncertainty | Starts at `10%`, then adds `4%` for fallback-only online-data status, `3%` for scenario distance above `10,000 km`, `2.5%` for port readiness below `70`, and `1.5%` for delivered cost above `USD 800/tNH3`; clipped to `10-24%`. | Creates the displayed screening delivered-cost range. |
| Confidence label | `High` if uncertainty `<=12%`; `Medium` if `<=18%`; otherwise `Low`. | Communicates screening-data confidence, not statistical confidence. |
| Risk tags | Rule-based labels from water availability, long/short route, delivered cost, cracking exposure, and port readiness thresholds. | Presentation aid for discussing what drives caution or attractiveness. |

Scenario controls recalculate delivered cost, green premium, carbon-price
parity, ammonia-to-power cost, power-parity gaps, the cost breakdown, and the
plain-language parity status. They do not overwrite the curated data files or
automatically replace resource, port, demand, policy, water, or benchmark
screening inputs.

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
| `data/conventional_ammonia_benchmarks.csv` | Destination-market grey ammonia, blue ammonia, carbon-intensity, source-note, and data-quality benchmark table. |
| `data/import_market_power_benchmarks.csv` | Destination-market wholesale power, industrial power, LNG-to-power, clean-firm power, carbon-price, source-note, and data-quality benchmark table. |

### Benchmark sources

The benchmark tables are version-controlled so the dashboard remains
reproducible, and every row includes a source name, URL, note, and quality flag.
They are deliberately labelled as screening proxies:

- Conventional ammonia context references the IEA Ammonia Technology Roadmap.
- Import-market power context references the IEA Electricity 2026 prices page.
- The dashboard discloses these sources under `Other -> Sources` and in the
  generated data-lineage section.
- Investment-grade work should replace these rows with current contract,
  project, market quotation, or licensed price data.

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
green-ammonia-corridors/
├── main.py
├── requirements.txt
├── README.md
├── LICENSE
├── data/
│   ├── fallback_corridors.csv
│   ├── fallback_export_regions.csv
│   ├── real_shipping_routes.csv
│   ├── shipping_route_geometries.json
│   ├── conventional_ammonia_benchmarks.csv
│   ├── import_market_power_benchmarks.csv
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
    ├── benchmark_model.py
    ├── power_model.py
    ├── parity_model.py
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

The live demo is published at:

```text
https://wenyugao1.github.io/green-ammonia-corridors/
```

Pages for custom workflows must be enabled for the repository if GitHub does
not enable the workflow deployment automatically.

## Maintenance Notes

- Change assumptions and score weights in `src/config.py`.
- Add corridors in `data/fallback_corridors.csv`.
- Add auditable sea-route distance rows in `data/real_shipping_routes.csv`.
- Add or refine route map geometry in `data/shipping_route_geometries.json`.
- Update conventional ammonia benchmarks in
  `data/conventional_ammonia_benchmarks.csv`.
- Update import-market power benchmarks in
  `data/import_market_power_benchmarks.csv`.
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
- Live ammonia contract prices, freight quotes, and power-market dispatch value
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
