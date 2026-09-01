# Rural Healthcare Access Gap Mapper
### Product Requirements Document

**Author:** Hardik Choudhary
**Date:** August 2026

---

## Why This Project Exists

India's PHC/CHC network is supposed to follow fixed population norms, but no public tool lets anyone see, at a glance, which districts are actually falling short — and by how much. NGOs and district officers currently work off scattered PDF bulletins. There is no single, ranked, visual answer to: **"Where is the gap worst, and what would it take to close it?"**

This project builds that answer.

---

## Primary Goal

> **Produce a ranked, visual, and quantified list of the most underserved districts in India for healthcare access — accurate enough and clear enough that an NGO or district health officer could use it to decide where to act first.**

Everything below serves this one goal. If a task doesn't move you closer to it, cut it.

---

## Supporting Goals (in priority order)

### Goal 1 — Build one honest, defensible number per district
Not a black-box score. A composite **Access Gap Index (0–100)** built from:
- Doctor-position gap (sanctioned vs. in-position, relative to population norm) — **30%**
- PHC density + population pressure (population per PHC vs. norm, **adjusted for facility load** — a PHC 5 km away that's overloaded should still score as a gap) — **25%**
- Travel accessibility (estimated travel time to nearest PHC using road-network distance, not straight-line — via OpenStreetMap/OSRM with basic speed assumptions by road type) — **20%**
- Vacancy rate (staffing shortfall independent of infrastructure) — **15%**
- Facility quality (doctors, beds, basic equipment/electricity/water — benchmarked against IPHS standards where data allows) — **10%**

**Why this matters more than anything else in the project:** every downstream visual, ranking, and recommendation is only as credible as this number. Get this right before touching the dashboard.

**On travel time specifically:** this is still pure analytics, not modeling — a distance/speed calculation using free routing data, not a predictive algorithm. It's the single upgrade most worth the extra effort, since "PHC is 8 km away" and "PHC is 42 minutes away on the only road" tell very different stories.

### Goal 2 — Make the worst-off districts impossible to miss
- A national choropleth map, shaded by Access Gap Index
- A Top 20 ranked list, always visible
- One page that answers "which state has the most critical districts" without the viewer needing to click anything

If someone opens the dashboard and can't name the 3 worst districts in 10 seconds, this goal has failed.

### Goal 3 — Separate the two real problems: infrastructure vs. staffing
A district can have enough PHCs but no doctors, or enough doctors but not enough PHCs. These need different fixes (build vs. hire), so the analysis must be able to say which one applies where — not just report one blended score.

### Goal 4 — Turn the finding into an action, not just a chart
A "what-if" view: *"To move district X out of the critical tier, you need N more doctors / N more PHCs."*
This is what makes the project usable by an actual NGO in a funding conversation — not just a portfolio piece.

### Goal 5 — Show the analytical process, not just the output
Recruiters will judge this project as much by the SQL/Python/cleaning work behind it as the final dashboard. The messiness of government health data (PDF tables, district name mismatches, outdated Census baseline) should be documented as a deliberate part of the story, not hidden.

---

## 6a. Hierarchical Granularity: State → District → Village

The dashboard and data model support drill-down through three levels, phased so the core deliverable is never at risk:

| Level | Coverage | Phase |
|---|---|---|
| **State** | All India | Phase 1 |
| **District** | All India | Phase 1 (core deliverable) |
| **Village / Sub-Centre** | 2–3 pilot districts only (chosen from your worst-scoring districts in Phase 1) | Phase 2 |

**Why village-level is a pilot, not full coverage:** raw village-level facility data barely exists nationally in structured form. Sub-Centres — the smallest formal rural health unit, each covering roughly 3,000–5,000 people / a small village cluster — are the realistic smallest unit, and RHS bulletins do report Sub-Centre counts per district. Treat "Sub-Centre catchment" as your practical stand-in for village-level.

**What Phase 2 adds, once Phase 1 district scoring is solid:**
- Break the district Access Gap Index down into its Sub-Centre catchment areas, for the pilot districts only
- Surface *which villages/clusters within a "bad" district are driving the score* — district averages can hide 1–2 severely underserved blocks
- Dashboard drill-down: click a state → click a district → see Sub-Centre/village-cluster breakdown (populated only for pilot districts; others show "district-level only, pilot expansion planned")

**Phase 2 success criterion:** at least 2 pilot districts show a within-district disparity not visible at the district level alone (e.g., "District X scores 58 overall, but its northern block scores 22").

---

## Non-Goals (explicitly out of scope — protects focus)

- **No machine learning / prediction models** (e.g. no SHAP-explained probability-of-underserved model) — this is an analytics project, not an ML project. Stick to weighted scoring and statistical correlation.
- **No facility placement optimization** (clustering, OR-Tools, location-allocation algorithms) — genuinely interesting but a different discipline (operations research), and would triple the project's scope.
- **No village-level analysis in Phase 1** — India has 600,000+ villages; full national village-level coverage is infeasible for a solo project on a 4-week timeline. Phase 1 stays at district level. Village-level drill-down is added in Phase 2, scoped to a small number of pilot districts only (see Section 6a) — not out of scope entirely, but sequenced so it doesn't block the core deliverable.
- No real-time data pipeline — a periodically-refreshed static dataset is enough.
- No mobile app — Streamlit interactive web application is the primary frontend analytics suite.
- Scope: Complete national coverage across all 36 States & Union Territories (712+ districts).

---

## Data Sources (verified, with direct links)

### District & State level (Phase 1 — core deliverable)

| Dataset | What it gives you | Link |
|---|---|---|
| **Rural Health Statistics (RHS) bulletin, 2022–23** | District-wise Sub-Centre, PHC, CHC counts; doctor sanctioned vs. in-position; vacancy data. This is your primary source for Goal 1 — it covers infrastructure data across Sub-Centres, PHCs, CHCs, sub-divisional hospitals, district hospitals, and medical colleges for all states and union territories. | Direct PDF: `https://hmis.mohfw.gov.in/downloadfile?filepath=publications%2FRural-Health-Statistics%2FRHS+2021-22.pdf` |
| **RHS bulletin, other years (for trend analysis)** | Same structure, different years — useful for Goal 1's infrastructure-trend component | Search `data.gov.in` → "Rural Health Statistics" dataset group, or `hmis.mohfw.gov.in` publications page |
| **Census 2011 & 2024 Projections** | Population denominators for your access-norm calculations | `censusindia.gov.in` → District Census Handbooks (per state) |
| **District boundary shapefiles & GPS Centroids** | For your choropleth map | India Geodata project (`yashveeeeeeer.github.io/india-geodata`) or DataMeet's Community Maps project (`projects.datameet.org/maps`) — both host free district-level shapefiles sourced from Survey of India / Bhuvan / LGD |

### Village / Sub-Centre level (Phase 2 — pilot districts only)

| Dataset | What it gives you | Link / Note |
|---|---|---|
| **SHRUG (SHRUG v2.2)** | Village/town boundary shapefiles keyed to Census 2011 identifiers, plus 200+ socio-economic variables per village. This is genuinely the best single source for village-level work — built specifically to solve the fragmentation problem you'd otherwise hit. | `docs.devdatalab.org` — free, but requires registration |
| **India Village-Level Geospatial Socio-Economic Dataset (SEDAC/NASA Earthdata)** | Older (1991/2001) but well-documented village boundaries + socio-economic data, state-by-state shapefiles | `earthdata.nasa.gov` → search "India village-level geospatial" |
| **Census Village Directory** | Official village-level population, amenities data (including "distance to nearest PHC" for some villages — directly useful) | `censusindia.gov.in/2011census/Listofvillagesandtowns.aspx` |
| **Health Facility Registry (HFR)** | Newer, more granular facility-location dataset under Ayushman Bharat Digital Mission — worth checking for your pilot districts specifically, coverage varies by state | Search "Health Facility Registry India" via `abdm.gov.in` |

**Honest limitation to document in your README (this is a strength, not a weakness, to state plainly):** village-level boundary data in India is fragmented across multiple community and academic efforts (DataMeet, SHRUG, SEDAC) because no single official open dataset covers it well — even specialists compiling this data describe stitching together multiple open-source maps that were each incomplete on their own. This is exactly why Phase 2 stays scoped to 2–3 pilot districts rather than attempting full village-level national coverage.

### Data source summary table (goal mapping)

| Dataset | Source | Feeds Which Goal |
|---|---|---|
| RHS bulletins | hmis.mohfw.gov.in / data.gov.in | Goal 1 (doctors, PHCs, vacancies) |
| Census district population | censusindia.gov.in | Goal 1 (population norms) |
| District shapefiles & GPS Centroids | India Geodata / DataMeet / OpenStreetMap | Goal 2 (choropleth map) |
| SHRUG village data | docs.devdatalab.org | Goal 1/6a (Phase 2 village drill-down) |
| Census Village Directory | censusindia.gov.in | Goal 6a (Phase 2 village population) |
| OpenStreetMap + OSRM | openstreetmap.org / project-osrm.org | Goal 1 (travel time) |

---

## Tech Stack (only what each goal needs)

| Goal | Tool |
|---|---|
| Clean & extract PDF tables | Python: `pandas`, `camelot-py` |
| Compute Access Gap Index | Python: `pandas`, `numpy` |
| Store & query district data | SQLite / PostgreSQL + SQL (Data Warehouse with Window Functions & CTEs) |
| Correlation / trend testing | Python: `scipy.stats` |
| Travel time estimation (road-network, not straight-line) | `geopandas` + OpenStreetMap data + OSRM (free routing engine) |
| Map districts to score | `geopandas` + India district shapefile + Plotly / Folium open carto-tiles |
| Dashboard | Streamlit (Interactive Production Analytics Suite) |
| Documentation | GitHub README |
| Documentation | GitHub README |

---

## Success Criteria

The project is done when:
1. Every district in the chosen scope has a defensible Access Gap Index with documented inputs, including travel time and population-pressure adjustments.
2. The dashboard answers "top 20 worst districts" and "infra vs. staffing problem" without any manual lookup.
3. The what-if page produces a concrete number (e.g., "furnish 340 more doctors to lift 12 districts out of Critical").
4. The README explains data limitations honestly (Census lag, name mismatches, straight-line vs. estimated travel time assumptions) — this signals real analyst maturity, not just tool proficiency.

---

## Immediate Next Step

Pick the state scope for v1 (e.g., start with 2–3 states you can validate well) and pull the latest RHS bulletin for those states. I can find the exact download links next.
