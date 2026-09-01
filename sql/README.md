# SQL Data Warehouse & Analytics Engine

**Database:** `data/rhagm.db` (SQLite 3.45+ / PostgreSQL compatible)  
**Architecture:** Multi-layered Analytics Data Warehouse (Staging -> Clean Dimensional -> Analytic Window Models -> Dashboard Presentation Views)

---

## 🏗️ Layered SQL Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                       STAGING LAYER                         │
│  - staging_rhs_raw (RHS facility & staffing data)           │
│  - staging_census_pop_raw (Census demographics & area)      │
│  - staging_nhm_infra_raw (NHM amenity quality audit)        │
│  - staging_travel_time_raw (OSRM road routing & speeds)     │
│  - staging_iphs_standards (IPHS 2022 population norms)      │
└──────────────────────────────┬──────────────────────────────┘
                               │  SQL ETL, Cleaning & Joins
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                        CLEAN LAYER                          │
│  - clean_district_registry (Canonical district master)      │
│  - clean_census_population (2011 + 2024 population models)  │
│  - clean_rhs_district (Validated RHS counts & vacancies)    │
│  - clean_travel_time (Road distances & tortuosity mins)     │
│  - clean_nhm_infra_district (Amenity percentage metrics)    │
└──────────────────────────────┬──────────────────────────────┘
                               │  SQL Analytics & Window Functions
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                      ANALYTIC LAYER                         │
│  - analytic_district_components (PERCENT_RANK normalization)│
│  - analytic_access_gap_index (Composite AGI & sub-indices)  │
│  - analytic_what_if_scenarios (Doctor/PHC/Budget simulation)│
│  - analytic_correlations (Pearson r association matrix)     │
│  - pilot_subcentre_catchment (Phase 2 village drilldown)    │
└──────────────────────────────┬──────────────────────────────┘
                               │  DirectQuery Presentation Views
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                  DASHBOARD PRESENTATION VIEWS               │
│  - v_district_summary (Master denormalized star view)       │
│  - v_state_summary (State-level KPI aggregates)             │
│  - v_top_districts (Ranked underserved priority table)      │
│  - v_what_if_summary (Intervention scenario planner)        │
│  - v_component_breakdown (5-component stacked weights)      │
│  - v_infra_vs_staffing (Diagnostic quadrant scatter)        │
│  - v_pilot_subcentre_summary (Section 6a within-disparity)  │
│  - v_data_quality (Validation and completeness metrics)     │
└─────────────────────────────────────────────────────────────┘
```

---

## 📊 SQL Analytics Formulations

### 1. Component Percentile Normalization (`PERCENT_RANK()`)
Each component is calculated from raw ratios and mapped to a robust `0–100` score using window functions:
$$\text{Score} = \text{PERCENT\_RANK}() \text{ OVER }(\text{ORDER BY } \text{Metric}) \times 100$$
* Higher score indicates greater deficit / worse access.

### 2. Composite Access Gap Index (AGI)
$$\text{AGI} = 0.30 \times \text{Doctor\_Gap} + 0.25 \times \text{PHC\_Density} + 0.20 \times \text{Travel\_Time} + 0.15 \times \text{Vacancy\_Rate} + 0.10 \times \text{Quality\_Deficit}$$

### 3. Sub-Indices (Infra vs Staffing Separation)
* **Infrastructure Gap Sub-Index (55%):**
  $$\text{Infra\_Gap} = \frac{0.25 \times \text{PHC\_Density} + 0.20 \times \text{Travel\_Time} + 0.10 \times \text{Quality\_Deficit}}{0.55}$$
* **Staffing Gap Sub-Index (45%):**
  $$\text{Staffing\_Gap} = \frac{0.30 \times \text{Doctor\_Gap} + 0.15 \times \text{Vacancy\_Rate}}{0.45}$$

---

## 🔍 Master Showcase Queries

Refer to [master_analytics_showcase.sql](file:///c:/Users/anjum/OneDrive/Desktop/Rural%20Healthcare%20Access%20Gap%20Mapper/sql/master_analytics_showcase.sql) for queries demonstrating:
1. **National Ranking & Priority Cohorts**
2. **State Aggregate Summaries & Burden Ranking**
3. **Infrastructure vs. Staffing Diagnostic Quadrants**
4. **5-Component Mathematical Contributions**
5. **What-If Intervention Budgeting (₹ Lakhs & Crores)**
6. **Section 6a Pilot Village Disparities**
