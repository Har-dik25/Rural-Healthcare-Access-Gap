-- ============================================================
-- ANALYTIC LAYER: Computed metrics, AGI, classifications
-- ============================================================
-- Run order: 3 (after clean)
-- Purpose: Derived tables for dashboards and analysis
-- ============================================================

CREATE SCHEMA IF NOT EXISTS analytic;

-- Component scores (0-100, higher = worse gap)
CREATE TABLE IF NOT EXISTS analytic.district_components (
    district_code TEXT PRIMARY KEY REFERENCES clean.district_registry(district_code),
    state_name TEXT NOT NULL,
    district_name TEXT NOT NULL,
    
    -- Raw component values (before normalization)
    doctor_gap_per_10k NUMERIC(8,2),          -- (sanctioned - in_position) / pop * 10000
    phc_population_ratio NUMERIC(10,2),       -- population / phc_count
    travel_time_minutes NUMERIC(8,2),         -- From clean.travel_time
    vacancy_rate_pct NUMERIC(5,2),            -- 1 - in_position/sanctioned
    facility_quality_score_raw NUMERIC(5,2),  -- 0-5 checklist score
    
    -- Normalized scores (percentile rank * 100)
    doctor_gap_score NUMERIC(5,2),
    phc_density_score NUMERIC(5,2),
    travel_time_score NUMERIC(5,2),
    vacancy_score NUMERIC(5,2),
    facility_quality_score NUMERIC(5,2),
    
    -- Weights from PRD
    weight_doctor_gap NUMERIC(3,2) DEFAULT 0.30,
    weight_phc_density NUMERIC(3,2) DEFAULT 0.25,
    weight_travel_time NUMERIC(3,2) DEFAULT 0.20,
    weight_vacancy NUMERIC(3,2) DEFAULT 0.15,
    weight_facility_quality NUMERIC(3,2) DEFAULT 0.10,
    
    computed_at TIMESTAMPTZ DEFAULT NOW(),
    computation_version TEXT DEFAULT 'v1.0'
);

-- Access Gap Index (AGI) - Main output
CREATE TABLE IF NOT EXISTS analytic.access_gap_index (
    district_code TEXT PRIMARY KEY REFERENCES clean.district_registry(district_code),
    state_name TEXT NOT NULL,
    district_name TEXT NOT NULL,
    
    -- Composite AGI (0-100)
    access_gap_index NUMERIC(5,2) NOT NULL,
    
    -- Sub-indices for infra vs staffing decomposition
    infra_gap_index NUMERIC(5,2) NOT NULL,    -- PHC density + Travel + Facility quality
    staffing_gap_index NUMERIC(5,2) NOT NULL, -- Doctor gap + Vacancy
    
    -- National/state percentiles
    agi_national_percentile NUMERIC(5,2),
    agi_state_percentile NUMERIC(5,2),
    infra_national_percentile NUMERIC(5,2),
    staffing_national_percentile NUMERIC(5,2),
    
    -- Tier classification
    agi_tier TEXT NOT NULL,  -- 'Critical', 'Serious', 'Moderate', 'Adequate'
    infra_tier TEXT NOT NULL,
    staffing_tier TEXT NOT NULL,
    
    -- Problem classification
    problem_type TEXT NOT NULL,  -- 'infra_critical', 'staffing_critical', 'dual_critical', 'adequate'
    
    -- Rank
    national_rank INT,
    state_rank INT,
    
    computed_at TIMESTAMPTZ DEFAULT NOW(),
    computation_version TEXT DEFAULT 'v1.0'
);

CREATE INDEX idx_agi_national_rank ON analytic.access_gap_index (national_rank);
CREATE INDEX idx_agi_tier ON analytic.access_gap_index (agi_tier);
CREATE INDEX idx_agi_problem_type ON analytic.access_gap_index (problem_type);
CREATE INDEX idx_agi_state ON analytic.access_gap_index (state_name);

-- What-if scenarios: intervention needed to reach target tier
CREATE TABLE IF NOT EXISTS analytic.what_if_scenarios (
    id BIGSERIAL PRIMARY KEY,
    district_code TEXT NOT NULL REFERENCES clean.district_registry(district_code),
    current_agi NUMERIC(5,2) NOT NULL,
    current_tier TEXT NOT NULL,
    target_tier TEXT NOT NULL,  -- 'Serious', 'Moderate', 'Adequate'
    target_agi_threshold NUMERIC(5,2) NOT NULL,
    
    -- Doctor intervention
    doctors_needed INT,
    doctor_cost_estimate_lakhs NUMERIC(10,2),  -- @ ₹10L/doctor/year
    
    -- PHC intervention
    phcs_needed INT,
    phc_cost_estimate_lakhs NUMERIC(10,2),  -- @ ₹50L/PHC setup
    
    -- Combined intervention (Pareto optimal)
    combined_doctors INT,
    combined_phcs INT,
    combined_cost_lakhs NUMERIC(10,2),
    
    -- Assumptions
    doctor_weight_per_unit NUMERIC(8,4),  -- AGI points per doctor added
    phc_weight_per_unit NUMERIC(8,4),     -- AGI points per PHC added
    assumption_notes TEXT,
    
    computed_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (district_code, target_tier)
);

CREATE INDEX idx_what_if_district ON analytic.what_if_scenarios (district_code);

-- Correlation analysis results
CREATE TABLE IF NOT EXISTS analytic.component_correlations (
    id SERIAL PRIMARY KEY,
    component_x TEXT NOT NULL,
    component_y TEXT NOT NULL,
    spearman_rho NUMERIC(6,4),
    p_value NUMERIC(8,6),
    n_districts INT,
    computed_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (component_x, component_y)
);

-- Data quality audit log
CREATE TABLE IF NOT EXISTS analytic.data_quality_log (
    id BIGSERIAL PRIMARY KEY,
    table_name TEXT NOT NULL,
    district_code TEXT REFERENCES clean.district_registry(district_code),
    check_name TEXT NOT NULL,
    check_result TEXT NOT NULL,  -- 'PASS', 'WARN', 'FAIL'
    details JSONB,
    checked_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_dq_log_table ON analytic.data_quality_log (table_name);
CREATE INDEX idx_dq_log_district ON analytic.data_quality_log (district_code);