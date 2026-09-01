-- ============================================================
-- STAGING LAYER: Raw data as extracted from sources
-- ============================================================
-- Run order: 1
-- Purpose: Immutable raw landing tables, one per source
-- ============================================================

CREATE SCHEMA IF NOT EXISTS staging;

-- Rural Health Statistics (RHS) bulletin data
-- One row per district per year as extracted from PDF
CREATE TABLE IF NOT EXISTS staging.rhs_raw (
    id BIGSERIAL PRIMARY KEY,
    source_file TEXT NOT NULL,
    source_year INT NOT NULL,
    state_name TEXT NOT NULL,
    district_name_raw TEXT NOT NULL,
    -- Infrastructure
    phc_count INT,
    chc_count INT,
    sc_count INT,  -- Sub-centres
    dh_count INT,  -- District hospitals
    -- Human resources (sanctioned vs in-position)
    sanctioned_doctors INT,
    in_position_doctors INT,
    sanctioned_nurses INT,
    in_position_nurses INT,
    sanctioned_pharmacists INT,
    in_position_pharmacists INT,
    sanctioned_lab_tech INT,
    in_position_lab_tech INT,
    -- Vacancies
    doctor_vacancy INT GENERATED ALWAYS AS (sanctioned_doctors - in_position_doctors) STORED,
    nurse_vacancy INT GENERATED ALWAYS AS (sanctioned_nurses - in_position_nurses) STORED,
    -- Facility amenities (from NHM infrastructure reports)
    phc_with_electricity INT,
    phc_with_water INT,
    phc_with_lab INT,
    phc_with_ot INT,  -- Operation theatre
    chc_with_specialists INT,
    -- Metadata
    extracted_at TIMESTAMPTZ DEFAULT NOW(),
    extraction_method TEXT,  -- 'camelot', 'manual', 'api'
    page_number INT,
    table_index INT,
    raw_json JSONB  -- Full row as extracted for audit
);

CREATE INDEX idx_rhs_raw_state_district ON staging.rhs_raw (state_name, district_name_raw);
CREATE INDEX idx_rhs_raw_year ON staging.rhs_raw (source_year);

-- Census population data
CREATE TABLE IF NOT EXISTS staging.census_pop_raw (
    id BIGSERIAL PRIMARY KEY,
    census_year INT NOT NULL DEFAULT 2011,
    state_code TEXT NOT NULL,
    state_name TEXT NOT NULL,
    district_code TEXT NOT NULL,
    district_name_raw TEXT NOT NULL,
    total_population BIGINT,
    rural_population BIGINT,
    urban_population BIGINT,
    male_population BIGINT,
    female_population BIGINT,
    area_sqkm NUMERIC(10,2),
    density_per_sqkm NUMERIC(10,2),
    is_tribal_district BOOLEAN DEFAULT FALSE,
    is_hilly_district BOOLEAN DEFAULT FALSE,
    source_url TEXT,
    extracted_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE UNIQUE INDEX idx_census_pop_district ON staging.census_pop_raw (census_year, district_code);

-- NHM Infrastructure Reports
CREATE TABLE IF NOT EXISTS staging.nhm_infra_raw (
    id BIGSERIAL PRIMARY KEY,
    source_file TEXT NOT NULL,
    source_year INT NOT NULL,
    state_name TEXT NOT NULL,
    district_name_raw TEXT NOT NULL,
    facility_type TEXT NOT NULL,  -- 'PHC', 'CHC', 'SC', 'DH'
    facility_name TEXT,
    facility_code TEXT,
    -- Coordinates (may be missing)
    latitude NUMERIC(10,7),
    longitude NUMERIC(10,7),
    -- Infrastructure status
    has_electricity BOOLEAN,
    has_water_supply BOOLEAN,
    has_lab BOOLEAN,
    has_operation_theatre BOOLEAN,
    has_blood_storage BOOLEAN,
    has_functional_fridge BOOLEAN,
    num_beds INT,
    num_doctors_posted INT,
    num_nurses_posted INT,
    -- Metadata
    extracted_at TIMESTAMPTZ DEFAULT NOW(),
    raw_json JSONB
);

CREATE INDEX idx_nhm_infra_state_district ON staging.nhm_infra_raw (state_name, district_name_raw);
CREATE INDEX idx_nhm_infra_facility_type ON staging.nhm_infra_raw (facility_type);

-- PHC Master List (from RHS appendix or NHM portal)
CREATE TABLE IF NOT EXISTS staging.phc_master_raw (
    id BIGSERIAL PRIMARY KEY,
    source_file TEXT NOT NULL,
    source_year INT NOT NULL,
    state_name TEXT NOT NULL,
    district_name_raw TEXT NOT NULL,
    phc_name TEXT NOT NULL,
    phc_code TEXT,
    block_name TEXT,
    latitude NUMERIC(10,7),
    longitude NUMERIC(10,7),
    is_functional BOOLEAN DEFAULT TRUE,
    extracted_at TIMESTAMPTZ DEFAULT NOW(),
    raw_json JSONB
);

CREATE INDEX idx_phc_master_state_district ON staging.phc_master_raw (state_name, district_name_raw);

-- IPHS Standards Reference (static lookup)
CREATE TABLE IF NOT EXISTS staging.iphs_standards (
    id SERIAL PRIMARY KEY,
    facility_type TEXT NOT NULL,  -- 'PHC', 'CHC', 'SC', 'DH'
    parameter TEXT NOT NULL,      -- 'doctors_per_10k', 'beds_per_phc', etc.
    norm_value NUMERIC(10,2) NOT NULL,
    unit TEXT NOT NULL,
    category TEXT,  -- 'staffing', 'infrastructure', 'equipment'
    is_mandatory BOOLEAN DEFAULT TRUE,
    notes TEXT,
    UNIQUE (facility_type, parameter)
);

-- Insert IPHS norms
INSERT INTO staging.iphs_standards (facility_type, parameter, norm_value, unit, category, is_mandatory) VALUES
('PHC', 'doctors_per_10k_pop', 1.0, 'doctors per 10,000 population', 'staffing', TRUE),
('PHC', 'nurses_per_phc', 3.0, 'nurses per PHC', 'staffing', TRUE),
('PHC', 'pharmacist_per_phc', 1.0, 'pharmacist per PHC', 'staffing', TRUE),
('PHC', 'lab_tech_per_phc', 1.0, 'lab technician per PHC', 'staffing', TRUE),
('PHC', 'beds_per_phc', 6.0, 'beds per PHC', 'infrastructure', TRUE),
('PHC', 'population_per_phc_plains', 30000, 'population per PHC', 'infrastructure', TRUE),
('PHC', 'population_per_phc_tribal_hilly', 20000, 'population per PHC', 'infrastructure', TRUE),
('CHC', 'specialists_per_chc', 4.0, 'specialists per CHC (surgeon, physician, OBGY, pediatrician)', 'staffing', TRUE),
('CHC', 'beds_per_chc', 30.0, 'beds per CHC', 'infrastructure', TRUE),
('CHC', 'population_per_chc', 120000, 'population per CHC', 'infrastructure', TRUE),
('SC', 'anm_per_sc', 1.0, 'ANM per Sub-centre', 'staffing', TRUE),
('SC', 'population_per_sc_plains', 5000, 'population per SC', 'infrastructure', TRUE),
('SC', 'population_per_sc_tribal_hilly', 3000, 'population per SC', 'infrastructure', TRUE)
ON CONFLICT (facility_type, parameter) DO UPDATE SET
    norm_value = EXCLUDED.norm_value,
    unit = EXCLUDED.unit,
    category = EXCLUDED.category,
    is_mandatory = EXCLUDED.is_mandatory;