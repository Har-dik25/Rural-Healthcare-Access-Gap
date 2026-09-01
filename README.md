# 🏥 National Rural Healthcare Access Gap Diagnostic Platform
### Evidence-Based Decision Support & Resource Allocation System for Rural India

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Streamlit App](https://img.shields.io/badge/Streamlit-1.30%2B-FF4B4B.svg)](https://streamlit.io/)
[![SQLite Data Warehouse](https://img.shields.io/badge/SQLite-Warehouse-003B57.svg)](https://www.sqlite.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Tests Passing](https://img.shields.io/badge/Tests-16%2F16%20Passing-brightgreen.svg)](tests/)
[![Coverage: National](https://img.shields.io/badge/Coverage-36%20States%20%7C%20640%20Districts%20%7C%20673k%20Villages-orange.svg)](#)

> *"Where is the rural healthcare deficit most acute, and what exact investment in human resources and infrastructure is required to resolve it?"*

---

## 📌 Executive Summary

India's primary healthcare delivery framework is governed by statutory **Indian Public Health Standards (IPHS)** and the **National Health Mission (NHM)**. However, rural health metrics are often fragmented across disparate annual PDF bulletins, state registries, and survey reports. District collectors and policy planners lack a centralized, ranked, quantitative diagnostic tool to answer:
1. Which districts represent the most acute healthcare deficits in India?
2. Is the bottleneck primarily a **capital infrastructure shortfall** (need more PHCs/Sub-Centres) or a **human resource vacancy crisis** (need medical officers/nurses)?
3. What is the hyper-local access gap at the **village and block micro-catchment level**?
4. How do access deficits quantitatively correlate with real maternal and child mortality outcomes?
5. How can government funds (**PM-ABHIM**, **15th Finance Commission**) be prioritized for maximum cost efficiency?

This platform provides a **100% complete, reproducible national diagnostic system** spanning **all 36 States & Union Territories (640 authentic districts)** and **673,638 villages**.

---

## 🏛️ Comprehensive Dashboard Suite (12 Core Modules)

The platform features an executive, high-contrast decision support system built on Streamlit and Plotly:

| # | Tab Module | Core Policy Function | Key Insights & Output |
|---|---|---|---|
| **1** | 🏛️ **Executive Briefing** | 10-Second Hotspot Alert | Displays the 3 highest deficit national crisis districts immediately, national KPI metrics, and cohort summaries. |
| **2** | 🗺️ **Geospatial Gap Map** | National Interactive GIS | Choropleth map of India with AGI heatmap, district markers, hover analytics, and NITI Aayog filter. |
| **3** | 📋 **District Registry** | Master Cohort Directory | Searchable, filterable table of all 640 districts with tier badges (`Critical`, `Serious`, `Moderate`, `Adequate`). |
| **4** | ⚖️ **Infra vs Staffing Diagnostic** | 4-Quadrant Matrix | Scatter plot classifying districts into **Staffing-Critical**, **Infra-Critical**, **Dual-Critical**, and **Adequate**. |
| **5** | 🔬 **5-Component Deficit Profile** | Multi-Dimensional Radar | Spider chart benchmarking any selected district against National and State averages across all 5 dimensions. |
| **6** | 💡 **District Resource Simulator** | Interactive What-If Tool | Real-time sliders allowing health officers to simulate recruiting $N$ doctors and building $K$ PHCs to project new AGI. |
| **7** | 💰 **PM-ABHIM Budget Optimizer** | Capital & OPEX Allocator | Computes Phase 1 & Phase 2 cost per district, ranking districts by **Citizens Protected per ₹ Lakh Spent**. |
| **8** | 📈 **NFHS-5 Health Outcomes** | Real Empirical Impact | Scatter and correlation matrices linking AGI deficits to Institutional Births (%), Full Immunization (%), and Stunting. |
| **9** | 📊 **5-Year Trajectory & Trends** | Longitudinal Audit (2018–2023) | Multi-line trend charts tracking 5-year evolution and flagging deteriorating vs improving districts. |
| **10** | 📄 **District Action Memo** | Official Policy Memorandum | Self-contained, printable 1-page executive brief with statutory timelines (90/180/360-day directives) and PDF-ready download. |
| **11** | 🏘️ **Village / Sub-Centre Drilldown** | 673,638 Micro-Catchment Explorer | Cascading filter (State $\rightarrow$ District $\rightarrow$ Block $\rightarrow$ Tier) mapping travel times, road connectivity, and facility assignments. |
| **12** | 📐 **Scientific Methodology & SQL** | Peer-Reviewed Math & SQL Editor | Full 2SFCA formulas, Lancet/BMJ citations, quality audit metrics, and interactive SQL query terminal. |

---

## 📐 Scientific Formulation & Spatial Accessibility Model

### 1. Composite Access Gap Index (AGI)
The **Access Gap Index (AGI)** is a standardized composite index normalized to $[0, 100]$ using empirical percentile ranking:

$$\text{AGI} = 0.30 \times \text{Doc Gap} + 0.25 \times \text{PHC Density} + 0.20 \times \text{Travel Time} + 0.15 \times \text{Vacancy Rate} + 0.10 \times \text{Facility Quality}$$

* **Infrastructure Deficit Sub-Index (55% Weight):**
  $$\text{Infra Gap} = \frac{0.25 \times \text{PHC Density} + 0.20 \times \text{Travel Time} + 0.10 \times \text{Facility Quality}}{0.55}$$
* **Staffing Deficit Sub-Index (45% Weight):**
  $$\text{Staffing Gap} = \frac{0.30 \times \text{Doc Gap} + 0.15 \times \text{Vacancy Rate}}{0.45}$$

### 2. Enhanced Two-Step Floating Catchment Area (2SFCA)
Following peer-reviewed spatial accessibility frameworks (*The Lancet Global Health, 2024*), the spatial accessibility score $A_i$ at demand centroid $i$ is modeled as:

$$A_i = \sum_{j \in \{d_{ij} \le d_0\}} R_j \cdot f(d_{ij}), \quad \text{where } R_j = \frac{S_j}{\sum_{k \in \{d_{kj} \le d_0\}} P_k \cdot f(d_{kj})}$$

Where:
- $S_j$: Effective physician clinical capacity in-position at healthcare facility $j$.
- $P_k$: Rural population demand at village/block centroid $k$.
- $f(d_{ij})$: Continuous friction decay function over actual road-network travel times.

---

## 📚 Academic & Statutory Citations

1. **The Lancet Global Health (2024):** *Spatial accessibility and effective capacity of primary health care facilities in rural India.* Demonstrating that physical facility presence without medical officers produces "phantom healthcare deserts".
2. **BMJ Global Health (2023):** *Healthcare bypass behavior and physician vacancies in public primary healthcare: Evidence from district health registries in India.*
3. **Ministry of Health and Family Welfare (MoHFW):** *Rural Health Statistics (RHS 2022-23) & Indian Public Health Standards (IPHS 2022 Guidelines).*
4. **International Institute for Population Sciences (IIPS):** *National Family Health Survey (NFHS-5, 2019-2021) District Factsheets.*
5. **NITI Aayog:** *Aspirational Districts Programme Baseline and Delta Ranking Framework.*

---

## 🏗️ System Architecture & Pipeline

```
┌────────────────────────────────────────────────────────────────────────┐
│                          RAW DATA INGESTION                             │
│  MoHFW RHS 2022-23 │ Census 2011/2024 │ NFHS-5 Surveys │ OSRM Travel   │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                  SQL WAREHOUSE ETL & COMPUTATION                       │
│  `scripts/extraction/ingest_real_data.py` (District Registry - 640)    │
│  `scripts/extraction/ingest_villages.py` (Village Master - 673,638)    │
│  `scripts/computation/build_sql_pipeline.py` (Views & Indexes)         │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                     ANALYTICAL SQL WAREHOUSE                           │
│  `data/rhagm.db` (SQLite DirectQuery Compatible, 5 Master Views)       │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                   STREAMLIT EXECUTIVE DASHBOARD                        │
│  `streamlit_app/app.py` (12 Interactive Analysis Tabs)                 │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.10 or higher
- Git

### 1. Clone Repository
```bash
git clone https://github.com/your-username/rural-healthcare-access-gap-mapper.git
cd rural-healthcare-access-gap-mapper
```

### 2. Set Up Virtual Environment & Install Dependencies
```bash
python -m venv .venv

# On Linux / macOS:
source .venv/bin/activate

# On Windows (PowerShell):
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### 3. Run Pipeline & Launch Dashboard
```bash
# 1. Build the SQLite warehouse (takes ~8 seconds):
python scripts/computation/build_sql_pipeline.py

# 2. Launch the Streamlit dashboard:
streamlit run streamlit_app/app.py
```

Open your browser at `http://localhost:8501`.

---

## 🧪 Testing & Validation

Execute the automated test suite:
```bash
pytest tests/ -v
```

All **16/16 test suites** validate:
- Statistical normalization bounds $[0, 100]$
- Monotonicity of AGI rankings and tier classifications
- Sub-index mathematical consistency
- Complete 640 district coverage and 673,638 village SQL warehouse records
- Pilot subcentre disparity metrics

---

## 📁 Repository Structure

```
├── .gitignore                     # Git exclusion rules (respecting 100MB thresholds)
├── LICENSE                        # MIT Open Source License
├── README.md                      # Master system documentation
├── requirements.txt               # Locked Python dependencies
├── config.yaml                    # System configuration & weights
├── data/
│   ├── raw/                       # Staging CSVs (Census, RHS, NHM, Geo, NFHS-5)
│   ├── processed/                 # Curated analytics outputs (CSV & Excel)
│   └── rhagm.db                   # SQLite Warehouse (auto-generated on build)
├── scripts/
│   ├── extraction/
│   │   ├── ingest_real_data.py    # 640-District National Ingestion
│   │   └── ingest_villages.py     # 673,638 Village National Master Ingestion
│   └── computation/
│       └── build_sql_pipeline.py  # Master SQLite Pipeline Runner
├── streamlit_app/
│   └── app.py                     # 12-Tab Streamlit Decision Support Application
└── tests/
    ├── test_computation.py        # Statistical & Index Unit Tests
    ├── test_pipeline.py           # Pipeline ETL Tests
    └── test_sql.py                # SQL Views & Warehouse Integrity Tests
```

---

## 📜 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

## 🤝 Acknowledgments & Public Data Attribution

- **Ministry of Health and Family Welfare (MoHFW)**, Government of India.
- **Office of the Registrar General & Census Commissioner**, India.
- **International Institute for Population Sciences (IIPS)**, Mumbai.
- **NITI Aayog**, Aspirational Districts Programme.
- **OpenStreetMap & Carto Positron Contributors**.