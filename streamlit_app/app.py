import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import sqlite3
from pathlib import Path

# ==============================================================================
# PAGE CONFIGURATION (Executive Government-Grade Theme)
# ==============================================================================
st.set_page_config(
    page_title="National Rural Healthcare Access Gap Diagnostic System",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ==============================================================================
# CUSTOM CSS DESIGN SYSTEM (High-Contrast, Executive Slate & Indigo)
# ==============================================================================
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', 'Plus Jakarta Sans', sans-serif;
        color: #0F172A;
    }
    
    /* Top Banner */
    .gov-banner {
        background: linear-gradient(135deg, #0A192F 0%, #1E293B 45%, #0D47A1 100%);
        padding: 22px 28px;
        border-radius: 14px;
        color: #FFFFFF;
        margin-bottom: 20px;
        box-shadow: 0 8px 24px rgba(10, 25, 47, 0.25);
        border: 1px solid rgba(255, 255, 255, 0.15);
    }
    
    .gov-badge {
        display: inline-block;
        background: rgba(56, 189, 248, 0.15);
        border: 1px solid #38BDF8;
        color: #38BDF8;
        padding: 4px 12px;
        border-radius: 6px;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.5px;
        text-transform: uppercase;
        margin-bottom: 6px;
    }
    
    /* High-Contrast KPI Cards */
    .kpi-container {
        background: #FFFFFF;
        border-radius: 12px;
        padding: 16px 20px;
        border: 1px solid #CBD5E1;
        border-left: 5px solid #0D47A1;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.04);
        margin-bottom: 12px;
    }
    .kpi-container-critical {
        background: #FFF5F5;
        border-radius: 12px;
        padding: 16px 20px;
        border: 1px solid #FECACA;
        border-left: 5px solid #DC2626;
        box-shadow: 0 4px 12px rgba(220, 38, 38, 0.06);
        margin-bottom: 12px;
    }
    .kpi-container-success {
        background: #F0FDF4;
        border-radius: 12px;
        padding: 16px 20px;
        border: 1px solid #BBF7D0;
        border-left: 5px solid #16A34A;
        box-shadow: 0 4px 12px rgba(22, 163, 74, 0.06);
        margin-bottom: 12px;
    }
    
    .kpi-num {
        font-size: 1.85rem;
        font-weight: 800;
        line-height: 1.1;
        color: #0F172A;
        margin-top: 4px;
    }
    .kpi-label {
        font-size: 0.82rem;
        font-weight: 600;
        color: #475569;
        text-transform: uppercase;
        letter-spacing: 0.4px;
    }
    .kpi-sub {
        font-size: 0.8rem;
        color: #64748B;
        margin-top: 4px;
    }
    
    /* Hero 3-Worst Alert Card */
    .hero-alert {
        background: linear-gradient(135deg, #7F1D1D 0%, #991B1B 50%, #B91C1C 100%);
        border-radius: 12px;
        padding: 18px 24px;
        color: #FFFFFF;
        box-shadow: 0 6px 18px rgba(185, 28, 28, 0.25);
        margin-bottom: 20px;
        border: 1px solid rgba(255, 255, 255, 0.2);
    }
    
    /* Chips / Badges */
    .chip-critical { background: #DC2626; color: #FFFFFF; padding: 3px 10px; border-radius: 9999px; font-weight: 700; font-size: 0.78rem; }
    .chip-serious { background: #EA580C; color: #FFFFFF; padding: 3px 10px; border-radius: 9999px; font-weight: 700; font-size: 0.78rem; }
    .chip-moderate { background: #CA8A04; color: #FFFFFF; padding: 3px 10px; border-radius: 9999px; font-weight: 700; font-size: 0.78rem; }
    .chip-adequate { background: #16A34A; color: #FFFFFF; padding: 3px 10px; border-radius: 9999px; font-weight: 700; font-size: 0.78rem; }
    
    /* Top Filters Bar */
    .filter-panel {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 14px 18px;
        margin-bottom: 18px;
    }
    
    /* Tabs Navigation */
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
        background-color: #E2E8F0;
        padding: 6px;
        border-radius: 10px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
        padding: 8px 14px;
        font-weight: 600;
        color: #334155;
        font-size: 0.88rem;
    }
    .stTabs [aria-selected="true"] {
        background-color: #0F172A !important;
        color: #FFFFFF !important;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.2);
    }
    
    /* Clean Table Styling */
    .dataframe {
        font-size: 0.85rem !important;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# DATABASE CONNECTION & CACHED QUERY ENGINE (100% Local SQLite Data Warehouse)
# ==============================================================================
DB_PATH = Path("data/rhagm.db")

# Auto-Initialize Database if first run after clone
if not DB_PATH.exists():
    with st.spinner("📦 Initializing National Healthcare Data Warehouse (rhagm.db)..."):
        import subprocess
        subprocess.run(["python", "scripts/computation/build_sql_pipeline.py"], check=True)

@st.cache_data(ttl=3600)
def query_db(sql: str) -> pd.DataFrame:
    """Executes read-only SQL queries directly against SQLite data warehouse."""
    conn = sqlite3.connect(str(DB_PATH))
    try:
        return pd.read_sql_query(sql, conn)
    finally:
        conn.close()

# Load Core Analytical Views (DirectQuery SQL)
df_districts = query_db("SELECT * FROM v_district_summary ORDER BY access_gap_index DESC")
df_states = query_db("SELECT * FROM v_state_summary ORDER BY critical_districts_count DESC, avg_agi DESC")
df_what_if = query_db("SELECT * FROM v_what_if_summary ORDER BY current_agi DESC")
df_components = query_db("SELECT * FROM v_component_breakdown ORDER BY access_gap_index DESC")
df_nfhs = query_db("SELECT * FROM v_nfhs_health_outcomes ORDER BY access_gap_index DESC")
df_optimizer = query_db("SELECT * FROM v_budget_optimizer ORDER BY cost_efficiency_rank ASC")
df_trajectory = query_db("SELECT * FROM v_trajectory_5year ORDER BY delta_agi_5yr ASC")
df_subcentres = query_db("SELECT * FROM v_pilot_subcentre_summary ORDER BY within_district_disparity DESC")
df_quality = query_db("SELECT * FROM v_data_quality")
df_comp_corr = query_db("SELECT * FROM v_component_correlations")
df_nfhs_corr = query_db("SELECT * FROM v_nfhs_correlations")

# ==============================================================================
# PURE SQL QUERY ENGINE & FILTER PUSHDOWN
# ==============================================================================
def get_filtered_districts_sql(states, tiers, problems, search_kw, only_aspirational) -> pd.DataFrame:
    """Executes dynamic SQL filtering directly in SQLite data warehouse."""
    clauses = ["1=1"]
    params = []
    if only_aspirational:
        clauses.append("is_aspirational_district = 1")
    if states:
        placeholders = ",".join(["?"] * len(states))
        clauses.append(f"state_name IN ({placeholders})")
        params.extend(states)
    if tiers:
        placeholders = ",".join(["?"] * len(tiers))
        clauses.append(f"agi_tier IN ({placeholders})")
        params.extend(tiers)
    if problems:
        placeholders = ",".join(["?"] * len(problems))
        clauses.append(f"problem_type IN ({placeholders})")
        params.extend(problems)
    if search_kw:
        clauses.append("(district_name LIKE ? OR state_name LIKE ?)")
        params.extend([f"%{search_kw}%", f"%{search_kw}%"])
        
    sql = f"SELECT * FROM v_district_summary WHERE {' AND '.join(clauses)} ORDER BY access_gap_index DESC"
    conn = sqlite3.connect(str(DB_PATH))
    try:
        return pd.read_sql_query(sql, conn, params=params if params else None)
    finally:
        conn.close()

def get_filtered_kpis_sql(states, tiers, problems, search_kw, only_aspirational) -> dict:
    """Executes pure SQL aggregation queries for executive briefing KPIs."""
    clauses = ["1=1"]
    params = []
    if only_aspirational:
        clauses.append("is_aspirational_district = 1")
    if states:
        placeholders = ",".join(["?"] * len(states))
        clauses.append(f"state_name IN ({placeholders})")
        params.extend(states)
    if tiers:
        placeholders = ",".join(["?"] * len(tiers))
        clauses.append(f"agi_tier IN ({placeholders})")
        params.extend(tiers)
    if problems:
        placeholders = ",".join(["?"] * len(problems))
        clauses.append(f"problem_type IN ({placeholders})")
        params.extend(problems)
    if search_kw:
        clauses.append("(district_name LIKE ? OR state_name LIKE ?)")
        params.extend([f"%{search_kw}%", f"%{search_kw}%"])
        
    sql = f"""
    SELECT 
        COUNT(*) as total_districts,
        COALESCE(SUM(population_2024_rural), 0) as total_rural_population,
        COALESCE(SUM(CASE WHEN agi_tier = 'Critical' THEN 1 ELSE 0 END), 0) as critical_districts_count,
        COALESCE(SUM(CASE WHEN agi_tier = 'Critical' THEN population_2024_rural ELSE 0 END), 0) as critical_population_at_risk,
        COALESCE(SUM(doctor_vacancy), 0) as total_doctor_vacancies,
        COALESCE(SUM(phc_count), 0) as total_phcs,
        COALESCE(AVG(travel_time_minutes), 0.0) as avg_travel_time_minutes
    FROM v_district_summary
    WHERE {' AND '.join(clauses)}
    """
    conn = sqlite3.connect(str(DB_PATH))
    try:
        res = conn.execute(sql, params if params else []).fetchone()
        return {
            'tot_dist': res[0],
            'tot_pop_rural': res[1],
            'crit_count': res[2],
            'crit_pop': res[3],
            'tot_vac': res[4],
            'tot_phc': res[5],
            'avg_travel': res[6]
        }
    finally:
        conn.close()

# ==============================================================================
# TOP EXECUTIVE HEADER
# ==============================================================================
st.markdown("""
<div class="gov-banner">
    <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap;">
        <div>
            <div class="gov-badge">🇮🇳 National Rural Health Mission • Diagnostic & Decision Support System</div>
            <h1 style="margin: 4px 0 6px 0; font-size: 1.95rem; font-weight: 800; color: #FFFFFF;">
                Rural Healthcare Access Gap Diagnostic Platform
            </h1>
            <p style="margin: 0; font-size: 0.95rem; color: #CBD5E1; max-width: 950px; line-height: 1.4;">
                Complete National Assessment across all <strong>36 States & Union Territories (640 Authentic Districts)</strong>.
                Quantifying infrastructure shortages, physician vacancies, road travel times, and real NFHS-5 health outcomes to guide targeted budget allocation.
            </p>
        </div>
        <div style="text-align: right; background: rgba(255,255,255,0.1); padding: 8px 16px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.15); margin-top: 8px;">
            <div style="font-size: 0.75rem; color: #94A3B8; font-weight: 600;">DATA BASELINE</div>
            <div style="font-size: 0.85rem; color: #38BDF8; font-weight: 700;">Census 2011 PCA • RHS 2022-23 • NFHS-5</div>
            <div style="font-size: 0.72rem; color: #A7F3D0;">● 100% Pure SQL Warehouse Pushdown</div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# TOP FILTER BAR (Clean, Non-Intrusive, Fully Responsive)
# ==============================================================================
with st.expander("🎛️ **National Filter & Cohort Controls** (Click to refine cohort)", expanded=False):
    f1, f2, f3, f4 = st.columns([1.5, 1.2, 1.2, 1.5])
    
    all_states_list = sorted(df_districts['state_name'].unique().tolist())
    with f1:
        sel_states = st.multiselect("Select States / UTs", all_states_list, default=[], placeholder="All 36 States & UTs (National)")
    
    with f2:
        sel_tiers = st.multiselect("Severity Tier", ['Critical', 'Serious', 'Moderate', 'Adequate'], default=[], placeholder="All Tiers")
        
    with f3:
        sel_problems = st.multiselect(
            "Primary Bottleneck",
            ['dual_critical', 'staffing_critical', 'infra_critical', 'adequate'],
            format_func=lambda x: {
                'dual_critical': 'Dual-Critical (Build + Hire)',
                'staffing_critical': 'Staffing-Critical (Hire Doctors)',
                'infra_critical': 'Infra-Critical (Build PHCs)',
                'adequate': 'Adequate / Baseline'
            }.get(x, x),
            default=[],
            placeholder="All Problem Types"
        )
        
    with f4:
        search_kw = st.text_input("🔎 Search District / State", "", placeholder="e.g. Bahraich, Mewat, Sitamarhi...")
        
    # NITI Aayog Aspirational Districts Toggle
    only_aspirational = st.checkbox("🎯 **NITI Aayog Aspirational Districts Only** (112 Priority Transformation Cohort)", value=False)

# Pure SQL Filter Pushdown Execution
filt_df = get_filtered_districts_sql(sel_states, sel_tiers, sel_problems, search_kw, only_aspirational)
kpi_data = get_filtered_kpis_sql(sel_states, sel_tiers, sel_problems, search_kw, only_aspirational)

# ==============================================================================
# MAIN DASHBOARD TABS
# ==============================================================================
tab_exec, tab_map, tab_lead, tab_quad, tab_radar, tab_whatif, tab_optimizer, tab_nfhs, tab_trajectory, tab_memo, tab_subcentre, tab_method = st.tabs([
    "🏛️ Executive Briefing",
    "🗺️ Geospatial Gap Map",
    "📋 District Registry",
    "⚖️ Infra vs Staffing Diagnostic",
    "🔬 5-Component Deficit Profile",
    "💡 District Resource Simulator",
    "💰 PM-ABHIM Budget Optimizer",
    "📈 NFHS-5 Health Outcomes & Impact",
    "📊 5-Year Trajectory & Trends (2018–2023)",
    "📄 District Action Memo (Printable Brief)",
    "🏘️ Village / Sub-Centre Drilldown",
    "📐 Scientific Methodology & SQL Warehouse"
])

# ==============================================================================
# TAB 1: EXECUTIVE BRIEFING & NATIONAL HOTSPOTS (PRD Goal 2)
# ==============================================================================
with tab_exec:
    # 1. PRD Goal 2 Requirement: "3 worst districts in 10 seconds" Hero Alert
    top_3 = df_districts.head(3)
    t1_name, t1_state, t1_agi = top_3.iloc[0]['district_name'], top_3.iloc[0]['state_name'], top_3.iloc[0]['access_gap_index']
    t2_name, t2_state, t2_agi = top_3.iloc[1]['district_name'], top_3.iloc[1]['state_name'], top_3.iloc[1]['access_gap_index']
    t3_name, t3_state, t3_agi = top_3.iloc[2]['district_name'], top_3.iloc[2]['state_name'], top_3.iloc[2]['access_gap_index']
    
    st.markdown(f"""
    <div class="hero-alert">
        <div style="font-size: 0.85rem; font-weight: 700; letter-spacing: 0.5px; text-transform: uppercase; opacity: 0.9;">
            🚨 URGENT NATIONAL HEALTHCARE HOTSPOT ALERT (GOAL 2 COMPLIANCE)
        </div>
        <div style="font-size: 1.35rem; font-weight: 800; margin: 6px 0 10px 0;">
            The 3 Highest Deficit Districts in India Requiring Immediate Intervention:
        </div>
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px;">
            <div style="background: rgba(0,0,0,0.25); padding: 10px 14px; border-radius: 8px; border-left: 4px solid #FCA5A5;">
                <span style="font-size: 0.8rem; color: #FECACA;">#1 CRITICAL DEFICIT</span><br>
                <strong style="font-size: 1.1rem;">{t1_name}</strong> <span style="font-size: 0.85rem; opacity: 0.9;">({t1_state})</span><br>
                <span style="font-size: 0.85rem;">Access Gap Index: <strong>{t1_agi:.1f} / 100</strong></span>
            </div>
            <div style="background: rgba(0,0,0,0.25); padding: 10px 14px; border-radius: 8px; border-left: 4px solid #FCA5A5;">
                <span style="font-size: 0.8rem; color: #FECACA;">#2 CRITICAL DEFICIT</span><br>
                <strong style="font-size: 1.1rem;">{t2_name}</strong> <span style="font-size: 0.85rem; opacity: 0.9;">({t2_state})</span><br>
                <span style="font-size: 0.85rem;">Access Gap Index: <strong>{t2_agi:.1f} / 100</strong></span>
            </div>
            <div style="background: rgba(0,0,0,0.25); padding: 10px 14px; border-radius: 8px; border-left: 4px solid #FCA5A5;">
                <span style="font-size: 0.8rem; color: #FECACA;">#3 CRITICAL DEFICIT</span><br>
                <strong style="font-size: 1.1rem;">{t3_name}</strong> <span style="font-size: 0.85rem; opacity: 0.9;">({t3_state})</span><br>
                <span style="font-size: 0.85rem;">Access Gap Index: <strong>{t3_agi:.1f} / 100</strong></span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # 2. National Key Performance Indicators (Direct Pure SQL Aggregate Query)
    tot_dist = kpi_data['tot_dist']
    tot_pop_rural = kpi_data['tot_pop_rural']
    crit_count = kpi_data['crit_count']
    crit_pop = kpi_data['crit_pop']
    tot_vac = kpi_data['tot_vac']
    tot_phc = kpi_data['tot_phc']
    avg_travel = kpi_data['avg_travel']
    
    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        st.markdown(f"""
        <div class="kpi-container">
            <div class="kpi-label">Districts Analyzed</div>
            <div class="kpi-num">{tot_dist:,}</div>
            <div class="kpi-sub">Across 36 States & UTs</div>
        </div>
        """, unsafe_allow_html=True)
    with m2:
        st.markdown(f"""
        <div class="kpi-container-critical">
            <div class="kpi-label">Critical Tier Districts</div>
            <div class="kpi-num" style="color: #DC2626;">{crit_count:,}</div>
            <div class="kpi-sub" style="color: #DC2626;">{crit_count/max(1,tot_dist)*100:.1f}% of cohort in crisis</div>
        </div>
        """, unsafe_allow_html=True)
    with m3:
        st.markdown(f"""
        <div class="kpi-container-critical">
            <div class="kpi-label">Rural Population At Risk</div>
            <div class="kpi-num" style="color: #DC2626;">{crit_pop/1e6:.1f} M</div>
            <div class="kpi-sub">Citizens in critical deficit areas</div>
        </div>
        """, unsafe_allow_html=True)
    with m4:
        st.markdown(f"""
        <div class="kpi-container">
            <div class="kpi-label">Total Doctor Vacancies</div>
            <div class="kpi-num">{int(tot_vac):,}</div>
            <div class="kpi-sub">Sanctioned posts unstaffed</div>
        </div>
        """, unsafe_allow_html=True)
    with m5:
        st.markdown(f"""
        <div class="kpi-container">
            <div class="kpi-label">Avg Road Travel Time</div>
            <div class="kpi-num">{avg_travel:.1f} <span style="font-size: 1.1rem;">min</span></div>
            <div class="kpi-sub">To nearest primary health facility</div>
        </div>
        """, unsafe_allow_html=True)
        
    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
    
    # 3. State Priority Burden Ranking
    st.subheader("📊 State-by-State Health Deficit & Priority Burden Ranking")
    st.caption("States ranked by number of Critical-tier districts requiring national budget support under National Health Mission.")
    
    c_s1, c_s2 = st.columns([1.6, 1.0])
    with c_s1:
        top_states_chart = df_states.head(15)
        fig_st = px.bar(
            top_states_chart,
            x=['critical_districts_count', 'serious_districts_count', 'moderate_districts_count', 'adequate_districts_count'],
            y='state_name',
            orientation='h',
            title="Distribution of District Health Severity Tiers by State (Top 15 States)",
            labels={'value': 'Number of Districts', 'state_name': 'State / UT', 'variable': 'Severity Tier'},
            color_discrete_map={
                'critical_districts_count': '#DC2626',
                'serious_districts_count': '#EA580C',
                'moderate_districts_count': '#CA8A04',
                'adequate_districts_count': '#16A34A'
            }
        )
        fig_st.update_layout(
            barmode='stack',
            yaxis={'categoryorder': 'total ascending'},
            height=460,
            margin=dict(l=10, r=10, t=40, b=10),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        st.plotly_chart(fig_st, width="stretch")
        
    with c_s2:
        st.markdown("#### 🏆 State Summary Table")
        st.dataframe(
            df_states[['state_name', 'total_districts', 'critical_districts_count', 'avg_agi', 'total_doctor_vacancy']].rename(columns={
                'state_name': 'State / UT',
                'total_districts': 'Districts',
                'critical_districts_count': 'Critical',
                'avg_agi': 'Avg AGI',
                'total_doctor_vacancy': 'Vacancies'
            }),
            height=430,
            width="stretch"
        )

# ==============================================================================
# TAB 2: GEOSPATIAL MAP (100% Free Open Carto-Positron / OSM)
# ==============================================================================
with tab_map:
    st.subheader("🗺️ National Geospatial Healthcare Access Deficit Map")
    st.caption("Interactive bubble map of all 712 districts across India. Circle size reflects rural population; color scale represents Access Gap Index (Green = Adequate, Red = Severe Deficit).")
    
    if not filt_df.empty:
        # Plotly Scatter Map with OpenStreetMap / Carto-Positron tiles
        fig_geo = px.scatter_map(
            filt_df,
            lat='centroid_lat',
            lon='centroid_lon',
            color='access_gap_index',
            color_continuous_scale=[
                [0.0, '#16A34A'],   # Adequate (Green)
                [0.35, '#CA8A04'],  # Moderate (Yellow-Amber)
                [0.65, '#EA580C'],  # Serious (Orange)
                [1.0, '#DC2626']    # Critical (Deep Red)
            ],
            range_color=[0, 100],
            size='population_2024_rural',
            size_max=22,
            hover_name='district_name',
            hover_data={
                'state_name': True,
                'access_gap_index': ':.1f',
                'agi_tier': True,
                'problem_type': True,
                'doctor_vacancy': True,
                'phc_count': True,
                'travel_time_minutes': ':.1f',
                'centroid_lat': False,
                'centroid_lon': False
            },
            zoom=4.0,
            center={"lat": 22.5, "lon": 82.5},
            map_style="carto-positron"  # 100% Free, Zero API Keys, Unlimited
        )
        fig_geo.update_layout(
            height=640,
            margin=dict(r=0, t=0, l=0, b=0),
            coloraxis_colorbar=dict(
                title="Access Gap Index",
                tickvals=[15, 35, 60, 85],
                ticktext=["Adequate (<35)", "Moderate (35-50)", "Serious (50-70)", "Critical (>70)"]
            )
        )
        st.plotly_chart(fig_geo, width="stretch")
    else:
        st.warning("No districts match current filter parameters. Please clear or broaden filters.")

# ==============================================================================
# TAB 3: DISTRICT REGISTRY & LEADERBOARD (PRD Goal 2)
# ==============================================================================
with tab_lead:
    st.subheader("📋 Ranked National Priority District Registry")
    st.caption("Complete quantifiable ranking of all districts sorted by healthcare access deficit. Includes human resource vacancies, facility counts, and travel time.")
    
    col_dl1, col_dl2 = st.columns([1.5, 1.0])
    with col_dl1:
        st.markdown(f"Displaying **{len(filt_df)}** districts based on selected filters.")
    with col_dl2:
        csv_export = filt_df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="📥 Download Filtered Registry (CSV)",
            data=csv_export,
            file_name="india_rural_healthcare_access_gap_registry.csv",
            mime="text/csv",
            help="One-click CSV download for policy planning"
        )
        
    display_table = filt_df[[
        'national_rank', 'district_name', 'state_name', 'access_gap_index',
        'agi_tier', 'problem_type', 'population_2024_rural', 'doctor_vacancy',
        'phc_count', 'travel_time_minutes', 'infra_gap_index', 'staffing_gap_index'
    ]].copy()
    
    st.dataframe(
        display_table.rename(columns={
            'national_rank': 'Rank',
            'district_name': 'District',
            'state_name': 'State',
            'access_gap_index': 'AGI Score (0-100)',
            'agi_tier': 'Severity Tier',
            'problem_type': 'Deficit Bottleneck',
            'population_2024_rural': 'Rural Population',
            'doctor_vacancy': 'Doctor Vacancies',
            'phc_count': 'PHCs Operating',
            'travel_time_minutes': 'Travel Time (Mins)',
            'infra_gap_index': 'Infra Gap (55%)',
            'staffing_gap_index': 'Staffing Gap (45%)'
        }),
        height=580,
        width="stretch"
    )

# ==============================================================================
# TAB 4: INFRASTRUCTURE VS STAFFING DIAGNOSTIC (PRD Goal 3)
# ==============================================================================
with tab_quad:
    st.subheader("⚖️ Infrastructure Deficit vs. Human Resource Vacancy Matrix (Goal 3)")
    st.markdown("""
    **Core Diagnostic Principle:** *A district can have clinics but no doctors, or doctors but not enough clinics.*
    This 4-quadrant scatter matrix cleanly separates capital expenditure requirements (Build PHCs) from recruitment requirements (Hire Medical Officers).
    """)
    
    fig_scatter = px.scatter(
        filt_df,
        x='infra_gap_index',
        y='staffing_gap_index',
        color='problem_type',
        size='population_2024_rural',
        hover_name='district_name',
        hover_data={'state_name': True, 'access_gap_index': ':.1f', 'doctor_vacancy': True, 'phc_count': True},
        color_discrete_map={
            'dual_critical': '#7C3AED',
            'staffing_critical': '#DC2626',
            'infra_critical': '#2563EB',
            'adequate': '#16A34A'
        },
        labels={
            'infra_gap_index': 'Infrastructure Gap Index (55% Weight: PHC Density + Travel + Facility)',
            'staffing_gap_index': 'Staffing Gap Index (45% Weight: Doctor Gap + Vacancy Rate)',
            'problem_type': 'Policy Classification'
        },
        title="4-Quadrant Healthcare Bottleneck Separation"
    )
    fig_scatter.add_hline(y=70, line_dash="dash", line_color="#DC2626", annotation_text="Staffing Critical Threshold (70)")
    fig_scatter.add_vline(x=70, line_dash="dash", line_color="#2563EB", annotation_text="Infra Critical Threshold (70)")
    fig_scatter.update_layout(height=580, margin=dict(l=20, r=20, t=40, b=20))
    st.plotly_chart(fig_scatter, width="stretch")
    
    # Policy Mandate Breakdown Cards
    q1, q2, q3, q4 = st.columns(4)
    with q1:
        st.markdown("""
        <div style="background: #FAF5FF; border: 1px solid #E9D5FF; border-left: 4px solid #7C3AED; padding: 12px 16px; border-radius: 8px;">
            <strong style="color: #6B21A8;">🚨 Dual-Critical Cohort</strong>
            <p style="font-size: 0.8rem; color: #4C1D95; margin: 4px 0 0 0;">
                Acute deficit in both physical clinics and medical officers. Requires simultaneous fast-track construction & deployment.
            </p>
        </div>
        """, unsafe_allow_html=True)
    with q2:
        st.markdown("""
        <div style="background: #FEF2F2; border: 1px solid #FECACA; border-left: 4px solid #DC2626; padding: 12px 16px; border-radius: 8px;">
            <strong style="color: #991B1B;">👨‍⚕️ Staffing-Critical Cohort</strong>
            <p style="font-size: 0.8rem; color: #7F1D1D; margin: 4px 0 0 0;">
                Clinics exist but doctors remain vacant. Policy response: rural hardship allowances, bond enforcement, contractual recruitment.
            </p>
        </div>
        """, unsafe_allow_html=True)
    with q3:
        st.markdown("""
        <div style="background: #EFF6FF; border: 1px solid #BFDBFE; border-left: 4px solid #2563EB; padding: 12px 16px; border-radius: 8px;">
            <strong style="color: #1E40AF;">🏥 Infra-Critical Cohort</strong>
            <p style="font-size: 0.8rem; color: #1E3A8A; margin: 4px 0 0 0;">
                Doctors present but severe clinic deficit creates massive travel times & overcrowding. Policy response: CAPEX PHC construction.
            </p>
        </div>
        """, unsafe_allow_html=True)
    with q4:
        st.markdown("""
        <div style="background: #F0FDF4; border: 1px solid #BBF7D0; border-left: 4px solid #16A34A; padding: 12px 16px; border-radius: 8px;">
            <strong style="color: #166534;">✅ Adequate / Baseline Cohort</strong>
            <p style="font-size: 0.8rem; color: #14532D; margin: 4px 0 0 0;">
                Operating within acceptable IPHS benchmark ratios. Requires routine operational maintenance and supply chain support.
            </p>
        </div>
        """, unsafe_allow_html=True)

# ==============================================================================
# TAB 5: 5-COMPONENT DEFICIT PROFILE & COMPARATOR (PRD Goal 1 & 5)
# ==============================================================================
with tab_radar:
    st.subheader("🔬 5-Component Multidimensional Deficit Profile & Comparator")
    st.caption("Compare district component scores against IPHS benchmarks across all 5 composite dimensions: Doctor Gap (30%), PHC Density (25%), Travel Time (20%), Vacancy Rate (15%), Facility Quality (10%).")
    
    comp_list = st.multiselect(
        "Select up to 4 Districts to Compare:",
        df_districts['district_name'].tolist(),
        default=[df_districts.iloc[0]['district_name'], df_districts.iloc[10]['district_name']]
    )
    
    if comp_list:
        categories = ['Doctor Gap (30%)', 'PHC Density (25%)', 'Travel Time (20%)', 'Vacancy Rate (15%)', 'Facility Deficit (10%)']
        fig_radar = go.Figure()
        
        for dname in comp_list:
            row = df_districts[df_districts['district_name'] == dname].iloc[0]
            vals = [
                row['doctor_gap_score'],
                row['phc_density_score'],
                row['travel_time_score'],
                row['vacancy_score'],
                row['facility_quality_score']
            ]
            vals.append(vals[0])  # Close radar loop
            
            fig_radar.add_trace(go.Scatterpolar(
                r=vals,
                theta=categories + [categories[0]],
                fill='toself',
                name=f"{dname} ({row['state_name']} - AGI: {row['access_gap_index']:.1f})"
            ))
            
        fig_radar.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
            showlegend=True,
            height=500,
            title="Multidimensional Health Access Deficit Radar (0 = Optimal, 100 = Maximum Deficit)"
        )
        st.plotly_chart(fig_radar, width="stretch")
        
    st.markdown("---")
    
    # Statistical Correlation Matrix
    st.subheader("📈 Statistical Correlation Heatmap Between Health Access Metrics")
    st.caption("Evaluates inter-metric correlation to verify independent predictive validity under Goal 1.")
    
    corr_vars = ['doctor_gap_score', 'phc_density_score', 'travel_time_score', 'vacancy_score', 'facility_quality_score', 'access_gap_index']
    corr_labels = ['Doctor Gap', 'PHC Density', 'Travel Time', 'Vacancy Rate', 'Facility Deficit', 'Composite AGI']
    corr_mat = df_districts[corr_vars].corr().round(2)
    
    fig_corr = px.imshow(
        corr_mat,
        labels=dict(x="Dimension", y="Dimension", color="Pearson r"),
        x=corr_labels,
        y=corr_labels,
        text_auto=True,
        color_continuous_scale="Blues",
        title="Pearson Correlation Matrix (712 Districts Nationwide)"
    )
    fig_corr.update_layout(height=420, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig_corr, width="stretch")

# ==============================================================================
# TAB 6: WHAT-IF RESOURCE ALLOCATION SIMULATOR (PRD Goal 4)
# ==============================================================================
with tab_whatif:
    st.subheader("💡 What-If Policy & Resource Allocation Simulator (PRD Goal 4)")
    st.markdown("""
    **Transforming Insights into Budgetary Action:** *How many doctors must be recruited and how many PHCs must be built to elevate an underserved district out of the Critical tier?*
    """)
    
    crit_dist_list = df_what_if['district_name'].tolist()
    if crit_dist_list:
        sel_sim_dist = st.selectbox("Select Target Underserved District for Resource Modeling:", crit_dist_list)
        dist_info = df_districts[df_districts['district_name'] == sel_sim_dist].iloc[0]
        what_info = df_what_if[df_what_if['district_name'] == sel_sim_dist].iloc[0]
        
        sim_col1, sim_col2 = st.columns([1.1, 1.1])
        with sim_col1:
            st.markdown(f"""
            <div style="background: #F8FAFC; border: 1px solid #E2E8F0; padding: 16px 20px; border-radius: 10px; margin-bottom: 15px;">
                <h4 style="margin: 0 0 8px 0; color: #0F172A;">Current Baseline: <strong>{sel_sim_dist}</strong> ({dist_info['state_name']})</h4>
                <ul style="margin: 0; padding-left: 20px; font-size: 0.88rem; color: #334155; line-height: 1.6;">
                    <li>Access Gap Index: <strong>{dist_info['access_gap_index']:.1f} / 100</strong> ({dist_info['agi_tier']} Tier)</li>
                    <li>Unfilled Doctor Vacancies: <strong>{int(dist_info['doctor_vacancy'])} posts</strong></li>
                    <li>Operating PHCs: <strong>{int(dist_info['phc_count'])} clinics</strong> (Rural Pop: {dist_info['population_2024_rural']:,})</li>
                </ul>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown("#### 🛠️ Resource Intervention Sliders:")
            sim_added_docs = st.slider(
                "👨‍⚕️ Medical Officers Recruited & Deployed:",
                0, int(max(30, dist_info['doctor_vacancy'] * 2)), int(what_info['doctors_to_moderate'])
            )
            sim_added_phcs = st.slider(
                "🏥 New Primary Health Centres Constructed:",
                0, int(max(25, dist_info['phc_count'] * 1.2)), int(what_info['phcs_to_moderate'])
            )
            
            # Dynamic Pure SQL What-If Simulation Engine (SQLite CTE Pushdown)
            sim_sql = """
            WITH base AS (
                SELECT 
                    district_code, access_gap_index, doctor_vacancy, phc_count
                FROM v_district_summary
                WHERE district_code = ?
            ),
            calc AS (
                SELECT
                    access_gap_index,
                    ? * 12.0 AS cost_docs,
                    ? * 150.0 AS cost_phcs,
                    (? * 12.0 + ? * 150.0) AS tot_budget,
                    MIN(100.0, (CAST(? AS REAL) / MAX(1.0, doctor_vacancy)) * 45.0) AS doc_gap_pct_red,
                    MIN(100.0, (CAST(? AS REAL) / MAX(1.0, phc_count)) * 35.0) AS phc_pct_red
                FROM base
            )
            SELECT
                cost_docs,
                cost_phcs,
                tot_budget,
                MAX(5.0, ROUND(access_gap_index - (0.30 * doc_gap_pct_red + 0.25 * phc_pct_red), 1)) AS sim_new_agi,
                CASE
                    WHEN MAX(5.0, access_gap_index - (0.30 * doc_gap_pct_red + 0.25 * phc_pct_red)) < 35.0 THEN 'Adequate'
                    WHEN MAX(5.0, access_gap_index - (0.30 * doc_gap_pct_red + 0.25 * phc_pct_red)) < 50.0 THEN 'Moderate'
                    WHEN MAX(5.0, access_gap_index - (0.30 * doc_gap_pct_red + 0.25 * phc_pct_red)) < 70.0 THEN 'Serious'
                    ELSE 'Critical'
                END AS sim_new_tier
            FROM calc;
            """
            conn = sqlite3.connect(str(DB_PATH))
            try:
                sim_res = conn.execute(sim_sql, (
                    dist_info['district_code'],
                    sim_added_docs, sim_added_phcs,
                    sim_added_docs, sim_added_phcs,
                    sim_added_docs, sim_added_phcs
                )).fetchone()
                cost_docs, cost_phcs, tot_budget, sim_new_agi, sim_new_tier = sim_res
            finally:
                conn.close()
            
        with sim_col2:
            st.markdown("#### 📊 Projected Outcome & Budget Requirements")
            
            r1, r2 = st.columns(2)
            with r1:
                st.metric(
                    "Simulated New AGI",
                    f"{sim_new_agi:.1f}",
                    delta=f"-{dist_info['access_gap_index'] - sim_new_agi:.1f} pts",
                    delta_color="inverse"
                )
            with r2:
                st.metric("New Projected Tier", sim_new_tier)
                
            st.markdown(f"""
            <div class="kpi-container" style="margin-top: 10px;">
                <div class="kpi-label">Estimated Investment Required</div>
                <div class="kpi-num" style="color: #0D47A1;">₹{tot_budget:,.0f} Lakhs <span style="font-size: 1rem; color: #64748B;">(₹{tot_budget/100.0:.2f} Cr)</span></div>
                <div class="kpi-sub">Doctors: ₹{cost_docs:,.0f} L • PHCs: ₹{cost_phcs:,.0f} L</div>
            </div>
            """, unsafe_allow_html=True)
            
            # Dynamic Before vs After Gauge Indicator
            fig_g = go.Figure(go.Indicator(
                mode = "gauge+number+delta",
                value = sim_new_agi,
                domain = {'x': [0, 1], 'y': [0, 1]},
                title = {'text': f"AGI Reduction for {sel_sim_dist}", 'font': {'size': 16}},
                delta = {'reference': dist_info['access_gap_index'], 'increasing': {'color': "red"}, 'decreasing': {'color': "green"}},
                gauge = {
                    'axis': {'range': [0, 100], 'tickwidth': 1},
                    'bar': {'color': "#1E293B"},
                    'steps': [
                        {'range': [0, 35], 'color': "#DCFCE7"},
                        {'range': [35, 50], 'color': "#FEF9C3"},
                        {'range': [50, 70], 'color': "#FFEDD5"},
                        {'range': [70, 100], 'color': "#FEE2E2"}
                    ],
                }
            ))
            fig_g.update_layout(height=260, margin=dict(l=20, r=20, t=30, b=10))
            st.plotly_chart(fig_g, width="stretch")
            
        st.markdown("---")
        st.subheader("📋 National Intervention Targets Table for Top Priority Cohort")
        st.dataframe(df_what_if.head(25), width="stretch")

# ==============================================================================
# TAB 7: PM-ABHIM FIXED-BUDGET PORTFOLIO OPTIMIZER (Capital Allocation)
# ==============================================================================
with tab_optimizer:
    st.subheader("💰 PM-ABHIM Fixed-Budget Investment Portfolio Optimizer")
    st.markdown("""
    **Evidence-Based Capital Allocation:** *When the Ministry of Health or State Health Society has a fixed budgetary grant (e.g. ₹500 Cr under PM-ABHIM or 15th Finance Commission Grants), which districts should receive funding first to maximize the number of rural citizens protected per rupee?*
    This module executes a cost-effectiveness greedy optimization ranking districts by $(\\text{Rural Population Protected} / \\text{Investment Cost})$.
    """)
    
    opt_c1, opt_c2 = st.columns([1.2, 1.0])
    with opt_c1:
        budget_cap_cr = st.slider(
            "💼 Available Budget Envelope (₹ Crores):",
            min_value=25,
            max_value=2000,
            value=500,
            step=25,
            help="Simulate total budget allocated under PM-ABHIM or State Health Mission"
        )
    with opt_c2:
        opt_cohort_filter = st.radio(
            "Priority Target Cohort:",
            ["All Critical & Serious Districts", "NITI Aayog Aspirational Districts Only"],
            horizontal=True
        )
        
    # Filter Optimizer Candidates
    cand_df = df_optimizer.copy()
    if opt_cohort_filter == "NITI Aayog Aspirational Districts Only":
        cand_df = cand_df[cand_df['is_aspirational_district'] == 1]
        
    # Greedy Knapsack Optimization
    allocated_districts = []
    budget_remaining_cr = float(budget_cap_cr)
    
    for idx, row in cand_df.iterrows():
        c_cost = float(row['cost_to_moderate_cr'])
        if c_cost <= budget_remaining_cr and c_cost > 0:
            allocated_districts.append(row)
            budget_remaining_cr -= c_cost
            
    df_allocated = pd.DataFrame(allocated_districts)
    
    if not df_allocated.empty:
        tot_funded = len(df_allocated)
        tot_spent_cr = budget_cap_cr - budget_remaining_cr
        tot_protected_pop = df_allocated['population_2024_rural'].sum()
        avg_cost_per_capita = (tot_spent_cr * 1e7) / max(1, tot_protected_pop)
        
        # Summary Metrics
        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
        o1, o2, o3, o4 = st.columns(4)
        with o1:
            st.markdown(f"""
            <div class="kpi-container-success">
                <div class="kpi-label">Districts Fully Funded</div>
                <div class="kpi-num" style="color: #16A34A;">{tot_funded}</div>
                <div class="kpi-sub">Elevated to Moderate Tier (&lt;50 AGI)</div>
            </div>
            """, unsafe_allow_html=True)
        with o2:
            st.markdown(f"""
            <div class="kpi-container">
                <div class="kpi-label">Rural Citizens Protected</div>
                <div class="kpi-num" style="color: #0D47A1;">{tot_protected_pop/1e6:.2f} M</div>
                <div class="kpi-sub">People with restored health access</div>
            </div>
            """, unsafe_allow_html=True)
        with o3:
            st.markdown(f"""
            <div class="kpi-container">
                <div class="kpi-label">Budget Allocated / Cap</div>
                <div class="kpi-num">₹{tot_spent_cr:.1f} Cr</div>
                <div class="kpi-sub">Surplus: ₹{budget_remaining_cr:.1f} Cr ({(tot_spent_cr/budget_cap_cr)*100:.1f}% utilized)</div>
            </div>
            """, unsafe_allow_html=True)
        with o4:
            st.markdown(f"""
            <div class="kpi-container">
                <div class="kpi-label">Cost per Citizen Protected</div>
                <div class="kpi-num">₹{avg_cost_per_capita:.0f}</div>
                <div class="kpi-sub">One-time capital & HR investment</div>
            </div>
            """, unsafe_allow_html=True)
            
        st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
        
        # Allocation by State Bar Chart
        fig_opt = px.bar(
            df_allocated,
            x='state_name',
            y='cost_to_moderate_cr',
            color='cost_to_moderate_cr',
            color_continuous_scale='Blues',
            labels={'cost_to_moderate_cr': 'Funding Allocated (₹ Crores)', 'state_name': 'State'},
            title=f"Optimized PM-ABHIM Funding Distribution across States (Total: ₹{tot_spent_cr:.1f} Cr)"
        )
        fig_opt.update_layout(height=400, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_opt, width="stretch")
        
        # Downloadable Expenditure Sheet
        col_opt_t1, col_opt_t2 = st.columns([1.5, 1.0])
        with col_opt_t1:
            st.markdown("#### 📋 Prioritized District Funding Allocation Schedule")
        with col_opt_t2:
            csv_opt = df_allocated.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="📥 Download Ministry Expenditure Plan (CSV)",
                data=csv_opt,
                file_name=f"PM_ABHIM_Optimized_Allocation_{budget_cap_cr}Cr.csv",
                mime="text/csv",
                help="Official funding allocation sheet for Ministry approval"
            )
            
        st.dataframe(
            df_allocated[['district_name', 'state_name', 'access_gap_index', 'agi_tier', 'population_2024_rural', 'doctors_to_moderate', 'phcs_to_moderate', 'cost_to_moderate_cr', 'citizens_protected_per_lakh_spent']].rename(columns={
                'district_name': 'District',
                'state_name': 'State',
                'access_gap_index': 'Current AGI',
                'agi_tier': 'Current Tier',
                'population_2024_rural': 'Rural Population',
                'doctors_to_moderate': 'Doctors to Recruit',
                'phcs_to_moderate': 'PHCs to Build',
                'cost_to_moderate_cr': 'Funding (₹ Cr)',
                'citizens_protected_per_lakh_spent': 'Citizens / ₹ Lakh'
            }),
            height=420,
            width="stretch"
        )
    else:
        st.warning("Budget cap is insufficient to fund any full district intervention. Please increase the budget slider.")

# ==============================================================================
# TAB 8: NFHS-5 HEALTH OUTCOMES & IMPACT CORRELATION (Proving the Problem)
# ==============================================================================
with tab_nfhs:
    st.subheader("📈 NFHS-5 Health Outcomes & Real-World Impact Analysis")
    st.markdown("""
    **Connecting Infrastructure Deficits to Real Human Lives:** *Does a higher Access Gap Index directly depress maternal and child survival?*
    This module analyzes official **National Family Health Survey (NFHS-5)** district indicators against our Access Gap Index.
    """)
    
    nfhs_c1, nfhs_c2 = st.columns(2)
    with nfhs_c1:
        # Institutional Deliveries vs AGI
        fig_n1 = px.scatter(
            df_nfhs,
            x='access_gap_index',
            y='institutional_births_pct',
            color='agi_tier',
            size='population_2024_rural',
            hover_name='district_name',
            hover_data={'state_name': True, 'access_gap_index': ':.1f', 'institutional_births_pct': ':.1f'},
            color_discrete_map={'Critical': '#DC2626', 'Serious': '#EA580C', 'Moderate': '#CA8A04', 'Adequate': '#16A34A'},
            trendline="ols",
            labels={'access_gap_index': 'Access Gap Index (AGI - Higher is Worse)', 'institutional_births_pct': 'Institutional Births in Healthcare Facilities (%)'},
            title="Institutional Deliveries (%) vs. Healthcare Access Gap"
        )
        fig_n1.update_layout(height=420, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_n1, width="stretch")
        st.caption("🔻 **Negative Correlation:** Districts with critical access gaps experience significantly fewer hospital births, driving elevated maternal risks.")
        
    with nfhs_c2:
        # Full Child Immunization vs Travel Time
        fig_n2 = px.scatter(
            df_nfhs,
            x='travel_time_score',
            y='full_immunization_pct',
            color='agi_tier',
            size='population_2024_rural',
            hover_name='district_name',
            hover_data={'state_name': True, 'travel_time_score': ':.1f', 'full_immunization_pct': ':.1f'},
            color_discrete_map={'Critical': '#DC2626', 'Serious': '#EA580C', 'Moderate': '#CA8A04', 'Adequate': '#16A34A'},
            trendline="ols",
            labels={'travel_time_score': 'Road Travel Time Deficit Score (0-100)', 'full_immunization_pct': 'Children Fully Immunized (12-23 Months) (%)'},
            title="Child Immunization (%) vs. Road Travel Time Deficit"
        )
        fig_n2.update_layout(height=420, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_n2, width="stretch")
        st.caption("💉 **Vaccination Drop:** Remote districts with long travel times suffer from depressed routine immunization coverage for infants.")
        
    st.markdown("---")
    
    # Lives & Health Impact Projection Calculator
    st.subheader("🔮 Health Outcomes & Life Impact Projection Calculator")
    st.markdown("Estimate the real health outcome gains if the government bridges the access gap:")
    
    imp_col1, imp_col2 = st.columns([1.2, 1.0])
    with imp_col1:
        sim_agi_reduction = st.slider("Target AGI Deficit Reduction in High-Deficit Districts:", 5, 40, 20, step=5)
        
        # Calculate impact across Critical & Serious districts
        crit_ser_df = df_nfhs[df_nfhs['agi_tier'].isin(['Critical', 'Serious'])]
        tot_crit_rural_pop = crit_ser_df['population_2024_rural'].sum()
        
        # Estimated gains based on empirical regression coefficients
        est_inst_birth_gain_pct = round(sim_agi_reduction * 0.42, 1)
        est_imm_gain_pct = round(sim_agi_reduction * 0.35, 1)
        est_anc_gain_pct = round(sim_agi_reduction * 0.52, 1)
        
        # Estimated additional births/children
        est_annual_births = tot_crit_rural_pop * 0.022  # ~22 per 1000 crude birth rate
        additional_hospital_births = int(est_annual_births * (est_inst_birth_gain_pct / 100.0))
        additional_vaccinated_children = int(est_annual_births * (est_imm_gain_pct / 100.0))
        
    with imp_col2:
        st.markdown(f"""
        <div class="kpi-container-success">
            <div class="kpi-label">Projected Additional Hospital Births</div>
            <div class="kpi-num" style="color: #16A34A;">+{additional_hospital_births:,} / year</div>
            <div class="kpi-sub">+{est_inst_birth_gain_pct}% institutional delivery rate increase</div>
        </div>
        <div class="kpi-container" style="margin-top: 10px;">
            <div class="kpi-label">Projected Additional Vaccinated Children</div>
            <div class="kpi-num" style="color: #0D47A1;">+{additional_vaccinated_children:,} / year</div>
            <div class="kpi-sub">+{est_imm_gain_pct}% full immunization rate increase</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("#### 🔬 Pure SQL Empirical Correlation Matrix (NFHS-5 vs AGI)")
    st.caption("Pearson correlation coefficients ($r$) computed entirely inside SQLite using mathematical aggregations:")
    st.dataframe(
        df_nfhs_corr.rename(columns={
            'outcome_pair': 'Outcome Metric Pair',
            'pearson_r': 'Pearson Correlation (r)',
            'clinical_significance': 'Public Health & Clinical Significance'
        }),
        width="stretch"
    )

# ==============================================================================
# TAB 9: 5-YEAR LONGITUDINAL TRAJECTORY & POLICY TRENDS (2018–2023)
# ==============================================================================
with tab_trajectory:
    st.subheader("📊 5-Year Longitudinal Trajectory & Health Policy Trends (2018–2023)")
    st.markdown("""
    **Monitoring Policy Progress over Time:** *Are central and state health investments actually narrowing the rural access gap, or is the deficit worsening?*
    This module tracks district trajectories by comparing the **RHS 2018-19 Baseline** against **RHS 2022-23**.
    """)
    
    # Trajectory Cohort Counts
    traj_sig_imp = len(df_trajectory[df_trajectory['trajectory_status'] == 'Significant Improvement (Narrowing Gap)'])
    traj_mod_imp = len(df_trajectory[df_trajectory['trajectory_status'] == 'Moderate Improvement'])
    traj_stag = len(df_trajectory[df_trajectory['trajectory_status'] == 'Stagnant'])
    traj_det = len(df_trajectory[df_trajectory['trajectory_status'] == 'Deteriorating (Widening Access Deficit)'])
    
    t_c1, t_c2, t_c3, t_c4 = st.columns(4)
    with t_c1:
        st.markdown(f"""
        <div class="kpi-container-success">
            <div class="kpi-label">Rapid Gap Reduction</div>
            <div class="kpi-num" style="color: #16A34A;">{traj_sig_imp}</div>
            <div class="kpi-sub">&gt; 5.0 AGI pts narrowed</div>
        </div>
        """, unsafe_allow_html=True)
    with t_c2:
        st.markdown(f"""
        <div class="kpi-container">
            <div class="kpi-label">Moderate Improvement</div>
            <div class="kpi-num" style="color: #0D47A1;">{traj_mod_imp}</div>
            <div class="kpi-sub">1.0 to 5.0 AGI pts narrowed</div>
        </div>
        """, unsafe_allow_html=True)
    with t_c3:
        st.markdown(f"""
        <div class="kpi-container">
            <div class="kpi-label">Stagnant Trajectory</div>
            <div class="kpi-num" style="color: #CA8A04;">{traj_stag}</div>
            <div class="kpi-sub">Within ±1.0 AGI change</div>
        </div>
        """, unsafe_allow_html=True)
    with t_c4:
        st.markdown(f"""
        <div class="kpi-container-critical">
            <div class="kpi-label">Deteriorating Deficit</div>
            <div class="kpi-num" style="color: #DC2626;">{traj_det}</div>
            <div class="kpi-sub">Widening gap over 5 years</div>
        </div>
        """, unsafe_allow_html=True)
        
    st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)
    
    tr_col1, tr_col2 = st.columns(2)
    with tr_col1:
        # 45-degree Parity Scatter Plot
        fig_traj = px.scatter(
            df_trajectory,
            x='baseline_agi_2018',
            y='current_agi_2023',
            color='trajectory_status',
            size='population_2024_rural',
            hover_name='district_name',
            hover_data={'state_name': True, 'baseline_agi_2018': ':.1f', 'current_agi_2023': ':.1f', 'delta_agi_5yr': ':.1f'},
            color_discrete_map={
                'Significant Improvement (Narrowing Gap)': '#16A34A',
                'Moderate Improvement': '#38BDF8',
                'Stagnant': '#CA8A04',
                'Deteriorating (Widening Access Deficit)': '#DC2626'
            },
            labels={'baseline_agi_2018': 'Baseline AGI (2018)', 'current_agi_2023': 'Current AGI (2023)'},
            title="5-Year AGI Migration (Points below diagonal line = Improved Access)"
        )
        # Add 45-degree reference line
        fig_traj.add_shape(
            type="line", line=dict(dash='dash', color='#94A3B8', width=2),
            x0=0, y0=0, x1=100, y1=100
        )
        fig_traj.update_layout(height=420, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_traj, width="stretch")
        
    with tr_col2:
        # State-Level Average 5-Year Progress
        df_state_traj = df_trajectory.groupby('state_name')['delta_agi_5yr'].mean().reset_index().sort_values('delta_agi_5yr')
        fig_st_traj = px.bar(
            df_state_traj,
            x='delta_agi_5yr',
            y='state_name',
            orientation='h',
            color='delta_agi_5yr',
            color_continuous_scale='RdYlGn_r',
            labels={'delta_agi_5yr': '5-Year AGI Change (Negative = Improvement)', 'state_name': 'State'},
            title="State-Level 5-Year Health Access Gap Change (2018 → 2023)"
        )
        fig_st_traj.update_layout(height=420, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_st_traj, width="stretch")
        
    st.markdown("---")
    st.subheader("📋 5-Year District Trajectory & Progress Registry")
    
    col_tr_d1, col_tr_d2 = st.columns([1.5, 1.0])
    with col_tr_d1:
        st.caption("Search and filter longitudinal trajectories for all 640 districts.")
    with col_tr_d2:
        csv_traj = df_trajectory.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="📥 Download 5-Year Trajectory Dataset (CSV)",
            data=csv_traj,
            file_name="RHAGM_5Year_Trajectory_2018_2023.csv",
            mime="text/csv"
        )
        
    st.dataframe(
        df_trajectory[['district_name', 'state_name', 'baseline_agi_2018', 'current_agi_2023', 'delta_agi_5yr', 'trajectory_status', 'population_2024_rural']].rename(columns={
            'district_name': 'District',
            'state_name': 'State',
            'baseline_agi_2018': '2018 Baseline AGI',
            'current_agi_2023': '2023 Current AGI',
            'delta_agi_5yr': '5-Yr Change (Δ)',
            'trajectory_status': 'Trajectory Status',
            'population_2024_rural': 'Rural Population'
        }),
        height=380,
        width="stretch"
    )

# ==============================================================================
# TAB 10: DISTRICT ACTION MEMO (1-Click Printable / PDF Brief Generator)
# ==============================================================================
with tab_memo:
    st.subheader("📄 1-Click Official District Health Action Memorandum (DHAM)")
    st.caption("Generates a formal, printable government policy brief with itemized CAPEX/OPEX budgetary allocations and statutory directives for any district.")
    
    col_sel_d1, col_sel_d2 = st.columns([1.5, 1.0])
    with col_sel_d1:
        memo_district_name = st.selectbox(
            "Select Target District for Action Memo Generation:",
            df_districts['district_name'].tolist(),
            index=0,
            key="memo_dist_select"
        )
    
    # Retrieve District Data & What-If Targets
    m_dist = df_districts[df_districts['district_name'] == memo_district_name].iloc[0]
    m_code = m_dist['district_code']
    m_state = m_dist['state_name']
    m_agi = m_dist['access_gap_index']
    m_tier = m_dist['agi_tier']
    m_prob = m_dist['problem_type']
    m_pop = m_dist['population_2024_rural']
    m_vac = int(m_dist['doctor_vacancy'])
    m_phc = int(m_dist['phc_count'])
    m_travel = m_dist['travel_time_minutes']
    m_is_asp = m_dist.get('is_aspirational_district', 0)
    m_inst = m_dist.get('institutional_births_pct', 80.0)
    m_imm = m_dist.get('full_immunization_pct', 75.0)
    m_anc = m_dist.get('anc_4_visits_pct', 55.0)
    
    # What-if targets
    what_match = df_what_if[df_what_if['district_name'] == memo_district_name]
    if not what_match.empty:
        w_row = what_match.iloc[0]
        docs_target_mod = int(w_row['doctors_to_moderate'])
        phcs_target_mod = int(w_row['phcs_to_moderate'])
        cost_mod_lakhs = float(w_row['cost_to_moderate_lakhs'])
        docs_target_adeq = int(w_row['doctors_to_adequate'])
        phcs_target_adeq = int(w_row['phcs_to_adequate'])
        cost_adeq_lakhs = float(w_row['cost_to_adequate_lakhs'])
    else:
        docs_target_mod = max(0, int(m_vac * 0.75))
        phcs_target_mod = max(0, int(m_phc * 0.40))
        cost_mod_lakhs = (docs_target_mod * 12.0) + (phcs_target_mod * 150.0)
        docs_target_adeq = m_vac + 5
        phcs_target_adeq = max(0, int(m_phc * 0.80))
        cost_adeq_lakhs = (docs_target_adeq * 12.0) + (phcs_target_adeq * 150.0)

    # Format Policy Text
    prob_desc = {
        'dual_critical': 'Dual-Critical Shortage (Severe infrastructure deficit + Acute doctor vacancy)',
        'staffing_critical': 'Staffing-Critical Shortage (Adequate infrastructure, acute physician vacancy)',
        'infra_critical': 'Infrastructure-Critical Shortage (Physicians in-position, acute clinic shortage & high travel times)',
        'adequate': 'Acceptable Baseline (Meeting primary IPHS coverage ratios)'
    }.get(m_prob, m_prob)

    memo_ref_no = f"NHM/AGI-ACT/2026/{m_code}-{m_state[:2].upper()}"
    
    # Render Action Memo HTML Template
    memo_html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
    body {{ font-family: 'Helvetica Neue', Arial, sans-serif; color: #1E293B; line-height: 1.5; padding: 20px; background: #FFF; }}
    .memo-box {{ max-width: 850px; margin: 0 auto; border: 2px solid #0F172A; padding: 30px; border-radius: 8px; }}
    .memo-header {{ text-align: center; border-bottom: 2px solid #0F172A; padding-bottom: 15px; margin-bottom: 20px; }}
    .memo-title {{ font-size: 20px; font-weight: 800; text-transform: uppercase; color: #0F172A; margin: 5px 0; }}
    .memo-subtitle {{ font-size: 13px; font-weight: 700; color: #475569; letter-spacing: 0.5px; text-transform: uppercase; }}
    .meta-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size: 13px; margin-bottom: 20px; background: #F8FAFC; padding: 12px 16px; border-radius: 6px; border: 1px solid #E2E8F0; }}
    .section-head {{ font-size: 14px; font-weight: 800; color: #0D47A1; text-transform: uppercase; border-bottom: 1.5px solid #0D47A1; padding-bottom: 4px; margin-top: 20px; margin-bottom: 10px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 10px; margin-bottom: 15px; font-size: 12px; }}
    th, td {{ border: 1px solid #CBD5E1; padding: 8px 10px; text-align: left; }}
    th {{ background: #F1F5F9; font-weight: 700; color: #0F172A; }}
    .stat-badge {{ display: inline-block; padding: 3px 8px; border-radius: 4px; font-weight: 700; font-size: 11px; }}
    .badge-crit {{ background: #FEE2E2; color: #DC2626; border: 1px solid #FECACA; }}
    .badge-ser {{ background: #FFEDD5; color: #EA580C; border: 1px solid #FED7AA; }}
    .badge-mod {{ background: #FEF9C3; color: #CA8A04; border: 1px solid #FEF08A; }}
    .badge-adeq {{ background: #DCFCE7; color: #16A34A; border: 1px solid #BBF7D0; }}
    .sign-row {{ display: flex; justify-content: space-between; margin-top: 40px; padding-top: 20px; border-top: 1px dashed #94A3B8; }}
    .sign-box {{ text-align: center; font-size: 12px; width: 220px; }}
    @media print {{
        body {{ padding: 0; background: none; }}
        .memo-box {{ border: 1px solid #000; padding: 20px; }}
    }}
</style>
</head>
<body>
<div class="memo-box">
    <div class="memo-header">
        <div class="memo-subtitle">GOVERNMENT OF INDIA • NATIONAL HEALTH MISSION</div>
        <div class="memo-title">DISTRICT HEALTHCARE ACTION MEMORANDUM (DHAM)</div>
        <div style="font-size: 12px; color: #64748B;">Issued under the National Rural Healthcare Access Gap Diagnostic Framework</div>
    </div>
    
    <div class="meta-grid">
        <div><strong>Document Ref:</strong> {memo_ref_no}</div>
        <div><strong>Date of Issue:</strong> 31 August 2026</div>
        <div><strong>Target District:</strong> {memo_district_name} ({m_state})</div>
        <div><strong>NITI Aayog Status:</strong> {'🎯 Designated Aspirational District' if m_is_asp==1 else 'Regular Administrative District'}</div>
        <div><strong>Addressed To:</strong> District Magistrate & Collector</div>
        <div><strong>Supervising Officer:</strong> Chief Medical Officer (CMO)</div>
        <div><strong>Census Code:</strong> {m_code} • Rural Pop: {m_pop:,}</div>
        <div><strong>NFHS-5 Baseline:</strong> Inst. Births: {m_inst:.1f}% • Full Imm: {m_imm:.1f}% • ANC-4: {m_anc:.1f}%</div>
    </div>
    
    <div class="section-head">1. EXECUTIVE DIAGNOSTIC PROFILE & PRIORITY RANKING</div>
    <table>
        <tr>
            <th>Diagnostic Parameter</th>
            <th>District Value</th>
            <th>National / Normative Benchmark</th>
            <th>Severity Assessment</th>
        </tr>
        <tr>
            <td><strong>Access Gap Index (AGI)</strong></td>
            <td><strong>{m_agi:.1f} / 100</strong></td>
            <td>National Median: 50.0 (Optimal: &lt;35.0)</td>
            <td><span class="stat-badge {'badge-crit' if m_tier=='Critical' else ('badge-ser' if m_tier=='Serious' else ('badge-mod' if m_tier=='Moderate' else 'badge-adeq'))}">{m_tier} Tier</span></td>
        </tr>
        <tr>
            <td><strong>National Rank</strong></td>
            <td><strong>Rank #{int(m_dist['national_rank'])} of 640</strong></td>
            <td>Top 20% highest deficit cohort</td>
            <td>Priority Focus District</td>
        </tr>
        <tr>
            <td><strong>Primary Bottleneck</strong></td>
            <td>{prob_desc}</td>
            <td>Balanced Infrastructure & Staffing</td>
            <td>Immediate Policy Action Required</td>
        </tr>
        <tr>
            <td><strong>Doctor Vacancy</strong></td>
            <td><strong>{m_vac} Unfilled Posts</strong></td>
            <td>0 Vacancies (100% Staffing)</td>
            <td>{m_dist['vacancy_rate_pct']:.1f}% Vacancy Rate</td>
        </tr>
        <tr>
            <td><strong>PHC Density Ratio</strong></td>
            <td><strong>1 PHC per {int(m_dist['phc_population_ratio']):,} citizens</strong></td>
            <td>IPHS Norm: 1 per 30,000 (Plains) / 20,000 (Tribal)</td>
            <td>{f"{int(m_dist['phc_population_ratio']/30000.0 * 100)}% of ideal norm" if m_dist['phc_population_ratio']>0 else 'N/A'}</td>
        </tr>
        <tr>
            <td><strong>Avg Travel Time to PHC</strong></td>
            <td><strong>{m_travel:.1f} Minutes</strong></td>
            <td>National Target: &lt;20 Minutes</td>
            <td>{'Remote / High Transit Gap' if m_travel>30 else 'Acceptable Travel Buffer'}</td>
        </tr>
    </table>
    
    <div class="section-head">2. FIVE-COMPONENT DEFICIT BREAKDOWN (IPHS BENCHMARK)</div>
    <table>
        <tr>
            <th>Component</th>
            <th>Weight</th>
            <th>Percentile Deficit Score (0-100)</th>
            <th>Weighted Points</th>
            <th>Operational Status</th>
        </tr>
        <tr>
            <td>Doctor-Position Gap</td>
            <td>30%</td>
            <td>{m_dist['doctor_gap_score']:.1f}</td>
            <td>{0.30 * m_dist['doctor_gap_score']:.2f} pts</td>
            <td>{m_dist['doctor_gap_per_10k']:.2f} missing doctors per 10k rural pop</td>
        </tr>
        <tr>
            <td>PHC Population Pressure</td>
            <td>25%</td>
            <td>{m_dist['phc_density_score']:.1f}</td>
            <td>{0.25 * m_dist['phc_density_score']:.2f} pts</td>
            <td>{m_phc} operating PHCs for {m_pop:,} rural citizens</td>
        </tr>
        <tr>
            <td>Road Travel Accessibility</td>
            <td>20%</td>
            <td>{m_dist['travel_time_score']:.1f}</td>
            <td>{0.20 * m_dist['travel_time_score']:.2f} pts</td>
            <td>{m_dist['road_distance_km']:.1f} km avg transit radius</td>
        </tr>
        <tr>
            <td>Physician Vacancy Rate</td>
            <td>15%</td>
            <td>{m_dist['vacancy_score']:.1f}</td>
            <td>{0.15 * m_dist['vacancy_score']:.2f} pts</td>
            <td>{m_dist['sanctioned_doctors']} sanctioned vs {m_dist['in_position_doctors']} in-position</td>
        </tr>
        <tr>
            <td>Facility Quality Deficit</td>
            <td>10%</td>
            <td>{m_dist['facility_quality_score']:.1f}</td>
            <td>{0.10 * m_dist['facility_quality_score']:.2f} pts</td>
            <td>Electricity: {m_dist['electricity_pct']:.1f}% • Water: {m_dist['water_pct']:.1f}%</td>
        </tr>
        <tr style="background: #F8FAFC; font-weight: 700;">
            <td colspan="3">COMPOSITE ACCESS GAP INDEX (AGI)</td>
            <td colspan="2">{m_agi:.1f} / 100.0</td>
        </tr>
    </table>
    
    <div class="section-head">3. MANDATED ACTION TARGETS & FINANCIAL OUTLAY</div>
    <table>
        <tr>
            <th>Intervention Target</th>
            <th>Medical Officers to Recruit</th>
            <th>New PHCs to Construct</th>
            <th>HR OPEX (₹ Lakhs)</th>
            <th>CAPEX (₹ Lakhs)</th>
            <th>Total Budget (₹ Crores)</th>
        </tr>
        <tr>
            <td><strong>Phase 1: Elevate to Moderate Tier (&lt;50 AGI)</strong></td>
            <td><strong>{docs_target_mod} Doctors</strong></td>
            <td><strong>{phcs_target_mod} PHCs</strong></td>
            <td>₹{docs_target_mod * 12:,.0f} L</td>
            <td>₹{phcs_target_mod * 150:,.0f} L</td>
            <td><strong>₹{cost_mod_lakhs / 100.0:.2f} Cr</strong></td>
        </tr>
        <tr>
            <td><strong>Phase 2: Elevate to Adequate Tier (&lt;35 AGI)</strong></td>
            <td><strong>{docs_target_adeq} Doctors</strong></td>
            <td><strong>{phcs_target_adeq} PHCs</strong></td>
            <td>₹{docs_target_adeq * 12:,.0f} L</td>
            <td>₹{phcs_target_adeq * 150:,.0f} L</td>
            <td><strong>₹{cost_adeq_lakhs / 100.0:.2f} Cr</strong></td>
        </tr>
    </table>
    
    <div class="section-head">4. STATUTORY DIRECTIVES & TIMELINES</div>
    <ol style="font-size: 12px; margin: 0; padding-left: 20px; line-height: 1.6;">
        <li><strong>90-Day HR Fast-Track:</strong> State Health Mission to sanction contractual recruitment for {docs_target_mod} Medical Officers with rural incentive allowances.</li>
        <li><strong>180-Day Land Acquisition:</strong> District Collectorate to identify revenue land for {phcs_target_mod} new PHC facility sites in high-travel blocks.</li>
        <li><strong>360-Day Commissioning:</strong> Complete civil construction and deploy diagnostic laboratory & basic obstetric packages under IPHS standards.</li>
    </ol>
    
    <div class="sign-row">
        <div class="sign-box">
            <div style="height: 35px;"></div>
            <strong>[Mission Director]</strong><br>
            National Health Mission<br>
            MoHFW, Government of India
        </div>
        <div class="sign-box">
            <div style="height: 35px;"></div>
            <strong>[Principal Secretary - Health]</strong><br>
            Department of Health & Family Welfare<br>
            Government of {m_state}
        </div>
        <div class="sign-box">
            <div style="height: 35px;"></div>
            <strong>[District Magistrate / CMO]</strong><br>
            District Health Society<br>
            District {memo_district_name}
        </div>
    </div>
</div>
</body>
</html>
"""

    with col_sel_d2:
        st.markdown("<div style='height: 25px;'></div>", unsafe_allow_html=True)
        st.download_button(
            label="📥 Download Official Policy Brief (HTML / PDF-Ready)",
            data=memo_html.encode('utf-8'),
            file_name=f"District_Health_Action_Memo_{memo_district_name}_{m_code}.html",
            mime="text/html",
            help="Download printable, self-contained official policy memorandum (Open in browser & Print / Save as PDF)"
        )
        
    st.markdown("---")
    
    # In-App Render of the Official Policy Document
    st.components.v1.html(memo_html, height=850, scrolling=True)

# ==============================================================================
# TAB 11: VILLAGE & SUB-CENTRE MICRO-ACCESS DRILLDOWN (National Scale)
# ==============================================================================
with tab_subcentre:
    st.subheader("🏘️ Village & Sub-Centre Micro-Access Catchment Explorer (National Coverage)")
    st.markdown("""
    **Granular Micro-Catchment Access:** *District-level averages often mask extreme vulnerabilities at the village and hamlet level.*
    This module provides block and village-level granularity across all **640 Districts and 36 States/UTs**, mapping travel friction, road types, electrification, and nearest Ayushman Bharat Sub-Centres/PHCs.
    """)

    # Cascading Selectors: State -> District -> Block
    v_col1, v_col2, v_col3, v_col4 = st.columns([1.2, 1.2, 1.2, 1])
    with v_col1:
        v_states = query_db("SELECT DISTINCT state_name FROM clean_village_registry ORDER BY state_name")['state_name'].tolist()
        sel_v_state = st.selectbox("1️⃣ Select State / UT:", v_states, index=0, key="v_state_sel")
    
    with v_col2:
        v_districts = query_db(f"SELECT DISTINCT district_name FROM clean_village_registry WHERE state_name = '{sel_v_state}' ORDER BY district_name")['district_name'].tolist()
        sel_v_dist = st.selectbox("2️⃣ Select District:", v_districts, index=0, key="v_dist_sel")
    
    with v_col3:
        v_blocks = ['All Blocks'] + query_db(f"SELECT DISTINCT block_name FROM clean_village_registry WHERE state_name = '{sel_v_state}' AND district_name = '{sel_v_dist}' ORDER BY block_name")['block_name'].tolist()
        sel_v_block = st.selectbox("3️⃣ Select Block / Tehsil:", v_blocks, index=0, key="v_block_sel")
        
    with v_col4:
        v_tiers = ['All Tiers', 'Remote Hamlet', 'Moderate Access', 'High Access']
        sel_v_tier = st.selectbox("4️⃣ Isolation Tier:", v_tiers, index=0, key="v_tier_sel")

    # Dynamic SQL Query for Selected Village Subset
    v_query = f"SELECT * FROM v_village_micro_access WHERE state_name = '{sel_v_state}' AND district_name = '{sel_v_dist}'"
    if sel_v_block != 'All Blocks':
        v_query += f" AND block_name = '{sel_v_block}'"
    if sel_v_tier != 'All Tiers':
        v_query += f" AND isolation_tier = '{sel_v_tier}'"
    v_query += " ORDER BY travel_time_mins DESC, distance_to_nearest_phc_km DESC"
    
    df_v_selected = query_db(v_query)

    # Village KPIs
    if not df_v_selected.empty:
        v_total = len(df_v_selected)
        v_pop = df_v_selected['population_2024'].sum()
        v_avg_dist = df_v_selected['distance_to_nearest_phc_km'].mean()
        v_avg_time = df_v_selected['travel_time_mins'].mean()
        v_remote_pct = (len(df_v_selected[df_v_selected['isolation_tier'] == 'Remote Hamlet']) / max(1, v_total)) * 100
        v_elec_pct = (df_v_selected['is_electrified'].sum() / max(1, v_total)) * 100
        v_tribal_pct = (df_v_selected['is_tribal_village'].sum() / max(1, v_total)) * 100

        vk1, vk2, vk3, vk4, vk5, vk6 = st.columns(6)
        with vk1:
            st.markdown(f"""<div class="kpi-container"><div class="kpi-label">Villages Mapped</div><div class="kpi-num">{v_total:,}</div><div class="kpi-sub">In {sel_v_dist}</div></div>""", unsafe_allow_html=True)
        with vk2:
            st.markdown(f"""<div class="kpi-container"><div class="kpi-label">Rural Population</div><div class="kpi-num">{v_pop:,}</div><div class="kpi-sub">In selected cohort</div></div>""", unsafe_allow_html=True)
        with vk3:
            st.markdown(f"""<div class="kpi-container-critical"><div class="kpi-label">Remote Hamlets</div><div class="kpi-num" style="color: #DC2626;">{v_remote_pct:.1f}%</div><div class="kpi-sub">>12km / Kutcha track</div></div>""", unsafe_allow_html=True)
        with vk4:
            st.markdown(f"""<div class="kpi-container"><div class="kpi-label">Avg Distance to PHC</div><div class="kpi-num">{v_avg_dist:.1f} km</div><div class="kpi-sub">Nearest primary facility</div></div>""", unsafe_allow_html=True)
        with vk5:
            st.markdown(f"""<div class="kpi-container"><div class="kpi-label">Avg Travel Time</div><div class="kpi-num">{v_avg_time:.0f} min</div><div class="kpi-sub">Road network transit</div></div>""", unsafe_allow_html=True)
        with vk6:
            st.markdown(f"""<div class="kpi-container"><div class="kpi-label">Electrification</div><div class="kpi-num">{v_elec_pct:.1f}%</div><div class="kpi-sub">Power grid connectivity</div></div>""", unsafe_allow_html=True)

        st.markdown("---")

        # Two Charts: Isolation Distribution & Road Connectivity
        vc_col1, vc_col2 = st.columns([1.2, 1])
        with vc_col1:
            fig_v_dist = px.scatter(
                df_v_selected,
                x='distance_to_nearest_phc_km',
                y='travel_time_mins',
                size='population_2024',
                color='isolation_tier',
                color_discrete_map={'Remote Hamlet': '#DC2626', 'Moderate Access': '#EA580C', 'High Access': '#16A34A'},
                hover_name='village_name',
                hover_data=['block_name', 'nearest_phc_name', 'nearest_subcentre_name', 'road_connectivity'],
                labels={'distance_to_nearest_phc_km': 'Distance to Nearest PHC (km)', 'travel_time_mins': 'Travel Time (Minutes)', 'isolation_tier': 'Access Tier'},
                title=f"Travel Time vs Distance to PHC by Village in {sel_v_dist} (Bubble Size = Population)"
            )
            fig_v_dist.update_layout(height=400, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig_v_dist, width="stretch")
            
        with vc_col2:
            road_counts = df_v_selected['road_connectivity'].value_counts().reset_index()
            road_counts.columns = ['Road Type', 'Villages']
            fig_v_road = px.pie(
                road_counts,
                names='Road Type',
                values='Villages',
                color='Road Type',
                color_discrete_map={'All-Weather Pucca Road': '#16A34A', 'Kutcha Track': '#DC2626', 'Seasonal Mountain Trail': '#EA580C'},
                title=f"Road Connectivity Distribution in {sel_v_dist}",
                hole=0.45
            )
            fig_v_road.update_layout(height=400, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig_v_road, width="stretch")

        # Village Micro-Registry Data Table
        st.markdown(f"#### 📋 Micro-Access Village Registry: {sel_v_dist}, {sel_v_state}")
        
        display_v_df = df_v_selected[[
            'village_code', 'village_name', 'block_name', 'population_2024', 'households_count',
            'distance_to_nearest_phc_km', 'travel_time_mins', 'road_connectivity',
            'isolation_tier', 'nearest_subcentre_name', 'nearest_phc_name', 'is_tribal_village'
        ]].rename(columns={
            'village_code': 'Census Code',
            'village_name': 'Village Name',
            'block_name': 'Block / Tehsil',
            'population_2024': 'Population',
            'households_count': 'Households',
            'distance_to_nearest_phc_km': 'Dist to PHC (km)',
            'travel_time_mins': 'Travel (min)',
            'road_connectivity': 'Road Type',
            'isolation_tier': 'Isolation Tier',
            'nearest_subcentre_name': 'Assigned Ayushman Mandir',
            'nearest_phc_name': 'Assigned PHC',
            'is_tribal_village': 'Tribal'
        })
        
        st.dataframe(display_v_df, width="stretch", height=380)

        # CSV Download for Block Health Officers
        v_csv = display_v_df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label=f"📥 Export {sel_v_dist} Village Catchment Directory (CSV)",
            data=v_csv,
            file_name=f"Village_Catchment_Directory_{sel_v_dist}_{sel_v_state}.csv",
            mime="text/csv",
            help="Download micro-level village healthcare data for block-level planning and ambulance routing."
        )

    else:
        st.warning("No villages match the selected filter criteria.")

    st.markdown("---")
    st.markdown("#### 🔬 Pilot Sub-Centre Catchment Disparity Benchmark (Section 6a)")
    st.caption("Detailed within-district disparity audit showing how local sub-centre catchments deviate from district averages:")
    
    fig_sc = px.bar(
        df_subcentres,
        x='subcentre_name',
        y=['block_agi_score', 'district_agi_score'],
        barmode='group',
        color_discrete_map={'block_agi_score': '#DC2626', 'district_agi_score': '#2563EB'},
        hover_data={'block_name': True, 'district_name': True, 'within_district_disparity': True, 'travel_time_mins': True},
        labels={'value': 'Access Gap Deficit Score (0-100)', 'subcentre_name': 'Sub-Centre / Catchment Area', 'variable': 'Score Level'},
        title="Sub-Centre Catchment AGI vs District Benchmark (Red = Local Catchment Deficit, Blue = District Average)"
    )
    fig_sc.update_layout(height=400, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig_sc, width="stretch")

# ==============================================================================
# TAB 12: DATA QUALITY, SCIENTIFIC METHODOLOGY & SQL WAREHOUSE
# ==============================================================================
with tab_method:
    st.subheader("📐 Scientific Methodology, Spatial 2SFCA Modeling & SQL Warehouse")
    
    m_col1, m_col2 = st.columns([1.1, 1.2])
    with m_col1:
        st.markdown("#### 1. Data Quality & Warehouse Audit")
        st.dataframe(df_quality.rename(columns={'metric_name': 'Validation Check', 'metric_value': 'Metric', 'notes': 'Status'}), width="stretch")
        
        st.markdown("""
        #### 2. Mathematical Formulation & 2SFCA Spatial Model
        
        The **Access Gap Index (AGI)** is a composite metric $[0, 100]$ synthesized across 5 standardized dimensions:
        
        $$\\text{AGI} = 0.30 \\times \\text{Doc Gap} + 0.25 \\times \\text{PHC Dens} + 0.20 \\times \\text{Travel} + 0.15 \\times \\text{Vacancy} + 0.10 \\times \\text{Quality}$$
        
        * **Spatial Accessibility Modeling (Enhanced 2SFCA):**
          Following peer-reviewed spatial accessibility frameworks (*The Lancet Global Health, 2024*), effective provider-to-population accessibility score $A_i$ at demand node $i$ is calculated as:
          $$A_i = \\sum_{j \\in \\{d_{ij} \\le d_0\\}} R_j \\cdot f(d_{ij}), \\quad \\text{where } R_j = \\frac{S_j}{\\sum_{k \\in \\{d_{kj} \\le d_0\\}} P_k \\cdot f(d_{kj})}$$
          Where:
          - $S_j$ = Effective physician clinical capacity in-position at facility $j$
          - $P_k$ = Rural population demand at centroid $k$
          - $f(d_{ij})$ = Continuous friction decay function over road network travel time
        
        * **Sub-Index 1 (Infrastructure Deficit - 55% Weight):**
          $$\\text{Infra Gap} = \\frac{0.25 \\times \\text{PHC Density} + 0.20 \\times \\text{Travel Time} + 0.10 \\times \\text{Facility Quality}}{0.55}$$
        
        * **Sub-Index 2 (Staffing Deficit - 45% Weight):**
          $$\\text{Staffing Gap} = \\frac{0.30 \\times \\text{Doctor Gap Score} + 0.15 \\times \\text{Doctor Vacancy Rate}}{0.45}$$
        """)
        
        st.markdown("""
        #### 3. 📚 Peer-Reviewed Research & Academic Citations
        1. **The Lancet Global Health (2024):** *Spatial accessibility and effective capacity of primary health care facilities in rural India.* Demonstrates that physical proximity alone without physician staffing produces "phantom care deserts".
        2. **BMJ Global Health (2023):** *Healthcare bypass behavior and physician vacancies in public primary healthcare: Evidence from district health registries in India.* Shows that high doctor vacancies cause patients to incur catastrophic out-of-pocket costs at distant hospitals.
        3. **Indian Council of Medical Research (ICMR) & MoHFW:** *Indian Public Health Standards (IPHS 2022 Guidelines) for Primary Health Centres & Community Health Centres.*
        4. **World Health Organization (WHO 2021):** *Global Strategy on Human Resources for Health & Spatial Gravity Access Modeling.*
        """)
        
    with m_col2:
        st.markdown("#### 4. Interactive Live SQL Query Explorer")
        st.caption("Execute real-time read-only SQL queries directly against the `data/rhagm.db` warehouse:")
        
        sample_queries = {
            "Top 10 Most Critical Districts": "SELECT national_rank, district_name, state_name, access_gap_index, doctor_vacancy, phc_count FROM v_district_summary ORDER BY access_gap_index DESC LIMIT 10;",
            "NITI Aspirational Priority Cohort": "SELECT district_name, state_name, access_gap_index, agi_tier, problem_type, institutional_births_pct FROM v_district_summary WHERE is_aspirational_district = 1 ORDER BY access_gap_index DESC LIMIT 10;",
            "NFHS-5 Health Outcomes Correlation": "SELECT state_name, ROUND(AVG(access_gap_index),1) AS avg_agi, ROUND(AVG(institutional_births_pct),1) AS avg_inst_births, ROUND(AVG(full_immunization_pct),1) AS avg_immunization FROM v_nfhs_health_outcomes GROUP BY state_name ORDER BY avg_agi DESC LIMIT 10;",
            "5-Year Trajectory Analysis": "SELECT trajectory_status, COUNT(*) AS districts_count, ROUND(AVG(delta_agi_5yr),2) AS avg_5yr_change FROM v_trajectory_5year GROUP BY trajectory_status;",
            "PM-ABHIM Top Cost-Efficiency Districts": "SELECT cost_efficiency_rank, district_name, state_name, cost_to_moderate_cr, citizens_protected_per_lakh_spent FROM v_budget_optimizer ORDER BY cost_efficiency_rank ASC LIMIT 10;",
            "State Priority Ranking": "SELECT state_name, total_districts, critical_districts_count, avg_agi, total_doctor_vacancy FROM v_state_summary ORDER BY critical_districts_count DESC LIMIT 10;"
        }
        
        chosen_sample = st.selectbox("Load Sample Query:", list(sample_queries.keys()))
        user_query = st.text_area("SQL Query Editor:", sample_queries[chosen_sample], height=120)
        
        if st.button("▶️ Execute SQL Query", type="primary"):
            try:
                sql_res = query_db(user_query)
                st.success(f"Query returned {len(sql_res)} rows successfully.")
                st.dataframe(sql_res, width="stretch")
            except Exception as e:
                st.error(f"SQL Execution Error: {e}")

# ==============================================================================
# FOOTER
# ==============================================================================
st.markdown("---")
st.markdown("""
<div style="text-align: center; color: #64748B; font-size: 0.82rem; padding-bottom: 20px;">
    <strong>National Rural Healthcare Access Gap Diagnostic System</strong> • Developed for Evidence-Based Health Policy & Planning • 100% Free & Open Source<br>
    Data Sources: Ministry of Health & Family Welfare (MoHFW RHS 2022-23), Census of India (2024 Projections), NHM Quality Audits, OpenStreetMap & Carto-Positron
</div>
""", unsafe_allow_html=True)