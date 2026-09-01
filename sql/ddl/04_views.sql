-- ============================================================
-- VIEWS: Dashboard-ready denormalized tables
-- ============================================================
-- Run order: 4 (after analytic)
-- Purpose: DirectQuery targets for Power BI / Streamlit
-- ============================================================

CREATE SCHEMA IF NOT EXISTS dashboard;

-- Main dashboard view: everything in one row per district
CREATE OR REPLACE VIEW dashboard.v_district_summary AS
SELECT
    dr.district_code,
    dr.state_code,
    dr.state_name,
    dr.district_name_canonical AS district_name,
    dr.is_tribal_district,
    dr.is_hilly_district,
    dr.centroid_lat,
    dr.centroid_lon,
    
    -- Population
    cp.projected_2024_rural AS population_2024_rural,
    cp.projected_2024_total AS population_2024_total,
    cp.area_sqkm,
    
    -- RHS Infrastructure
    rhs.phc_count,
    rhs.chc_count,
    rhs.sc_count,
    rhs.dh_count,
    
    -- RHS Staffing
    rhs.sanctioned_doctors,
    rhs.in_position_doctors,
    rhs.doctor_vacancy,
    rhs.sanctioned_nurses,
    rhs.in_position_nurses,
    rhs.sanctioned_pharmacists,
    rhs.in_position_pharmacists,
    
    -- Travel time
    tt.travel_time_minutes,
    tt.road_distance_km,
    tt.nearest_phc_name,
    tt.used_fallback,
    
    -- Facility quality
    nhm.phc_with_electricity,
    nhm.phc_with_water,
    nhm.phc_with_lab,
    nhm.phc_with_ot,
    nhm.total_phc_beds,
    
    -- AGI & Components
    agi.access_gap_index,
    agi.infra_gap_index,
    agi.staffing_gap_index,
    agi.agi_national_percentile,
    agi.agi_state_percentile,
    agi.agi_tier,
    agi.infra_tier,
    agi.staffing_tier,
    agi.problem_type,
    agi.national_rank,
    agi.state_rank,
    
    -- Component scores
    dc.doctor_gap_score,
    dc.phc_density_score,
    dc.travel_time_score,
    dc.vacancy_score,
    dc.facility_quality_score,
    
    -- Raw component values
    dc.doctor_gap_per_10k,
    dc.phc_population_ratio,
    dc.vacancy_rate_pct,
    dc.facility_quality_score_raw

FROM clean.district_registry dr
LEFT JOIN clean.census_population cp ON cp.district_code = dr.district_code
LEFT JOIN clean.rhs_district rhs ON rhs.district_code = dr.district_code
LEFT JOIN clean.travel_time tt ON tt.district_code = dr.district_code
LEFT JOIN clean.nhm_infra_district nhm ON nhm.district_code = dr.district_code
LEFT JOIN analytic.district_components dc ON dc.district_code = dr.district_code
LEFT JOIN analytic.access_gap_index agi ON agi.district_code = dr.district_code;

-- Top N worst districts (parameterized via WHERE)
CREATE OR REPLACE VIEW dashboard.v_top_districts AS
SELECT *
FROM dashboard.v_district_summary
WHERE access_gap_index IS NOT NULL
ORDER BY access_gap_index DESC;

-- State-level aggregates
CREATE OR REPLACE VIEW dashboard.v_state_summary AS
SELECT
    state_name,
    COUNT(*) AS total_districts,
    COUNT(access_gap_index) AS districts_with_agi,
    ROUND(AVG(access_gap_index)::numeric, 1) AS avg_agi,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY access_gap_index)::numeric, 1) AS median_agi,
    COUNT(*) FILTER (WHERE agi_tier = 'Critical') AS critical_count,
    COUNT(*) FILTER (WHERE agi_tier = 'Serious') AS serious_count,
    COUNT(*) FILTER (WHERE agi_tier = 'Moderate') AS moderate_count,
    COUNT(*) FILTER (WHERE agi_tier = 'Adequate') AS adequate_count,
    COUNT(*) FILTER (WHERE problem_type = 'infra_critical') AS infra_critical_count,
    COUNT(*) FILTER (WHERE problem_type = 'staffing_critical') AS staffing_critical_count,
    COUNT(*) FILTER (WHERE problem_type = 'dual_critical') AS dual_critical_count,
    SUM(population_2024_rural) AS total_rural_population
FROM dashboard.v_district_summary
GROUP BY state_name
ORDER BY avg_agi DESC;

-- What-if summary for critical districts
CREATE OR REPLACE VIEW dashboard.v_what_if_summary AS
SELECT
    ds.district_code,
    ds.state_name,
    ds.district_name,
    ds.access_gap_index,
    ds.agi_tier,
    ds.problem_type,
    ds.population_2024_rural,
    
    -- To reach 'Serious' tier
    wis_s.doctors_needed AS doctors_to_serious,
    wis_s.phcs_needed AS phcs_to_serious,
    wis_s.combined_cost_lakhs AS cost_to_serious_lakhs,
    
    -- To reach 'Moderate' tier
    wis_m.doctors_needed AS doctors_to_moderate,
    wis_m.phcs_needed AS phcs_to_moderate,
    wis_m.combined_cost_lakhs AS cost_to_moderate_lakhs,
    
    -- To reach 'Adequate' tier
    wis_a.doctors_needed AS doctors_to_adequate,
    wis_a.phcs_needed AS phcs_to_adequate,
    wis_a.combined_cost_lakhs AS cost_to_adequate_lakhs

FROM dashboard.v_district_summary ds
LEFT JOIN analytic.what_if_scenarios wis_s ON wis_s.district_code = ds.district_code AND wis_s.target_tier = 'Serious'
LEFT JOIN analytic.what_if_scenarios wis_m ON wis_m.district_code = ds.district_code AND wis_m.target_tier = 'Moderate'
LEFT JOIN analytic.what_if_scenarios wis_a ON wis_a.district_code = ds.district_code AND wis_a.target_tier = 'Adequate'
WHERE ds.agi_tier IN ('Critical', 'Serious')
ORDER BY ds.access_gap_index DESC;

-- Component breakdown for stacked bar charts
CREATE OR REPLACE VIEW dashboard.v_component_breakdown AS
SELECT
    district_code,
    state_name,
    district_name,
    access_gap_index,
    agi_tier,
    problem_type,
    'Doctor Gap (30%)' AS component,
    doctor_gap_score * 0.30 AS weighted_score
FROM dashboard.v_district_summary
WHERE doctor_gap_score IS NOT NULL

UNION ALL

SELECT
    district_code,
    state_name,
    district_name,
    access_gap_index,
    agi_tier,
    problem_type,
    'PHC Density (25%)' AS component,
    phc_density_score * 0.25 AS weighted_score
FROM dashboard.v_district_summary
WHERE phc_density_score IS NOT NULL

UNION ALL

SELECT
    district_code,
    state_name,
    district_name,
    access_gap_index,
    agi_tier,
    problem_type,
    'Travel Time (20%)' AS component,
    travel_time_score * 0.20 AS weighted_score
FROM dashboard.v_district_summary
WHERE travel_time_score IS NOT NULL

UNION ALL

SELECT
    district_code,
    state_name,
    district_name,
    access_gap_index,
    agi_tier,
    problem_type,
    'Vacancy Rate (15%)' AS component,
    vacancy_score * 0.15 AS weighted_score
FROM dashboard.v_district_summary
WHERE vacancy_score IS NOT NULL

UNION ALL

SELECT
    district_code,
    state_name,
    district_name,
    access_gap_index,
    agi_tier,
    problem_type,
    'Facility Quality (10%)' AS component,
    facility_quality_score * 0.10 AS weighted_score
FROM dashboard.v_district_summary
WHERE facility_quality_score IS NOT NULL

ORDER BY district_code, component;

-- Infra vs Staffing scatter data
CREATE OR REPLACE VIEW dashboard.v_infra_vs_staffing AS
SELECT
    district_code,
    state_name,
    district_name,
    access_gap_index,
    infra_gap_index,
    staffing_gap_index,
    problem_type,
    population_2024_rural,
    CASE
        WHEN infra_gap_index >= 70 AND staffing_gap_index >= 70 THEN 'Dual Critical'
        WHEN infra_gap_index >= 70 THEN 'Infra Critical'
        WHEN staffing_gap_index >= 70 THEN 'Staffing Critical'
        ELSE 'Adequate'
    END AS quadrant
FROM dashboard.v_district_summary
WHERE infra_gap_index IS NOT NULL AND staffing_gap_index IS NOT NULL;

-- Data quality summary for dashboard footer
CREATE OR REPLACE VIEW dashboard.v_data_quality AS
SELECT
    'district_registry' AS table_name,
    COUNT(*) AS total_records,
    COUNT(*) FILTER (WHERE confidence_score < 0.9) AS low_confidence_count
FROM clean.district_registry
UNION ALL
SELECT 'rhs_district', COUNT(*), COUNT(*) FILTER (WHERE rhs_match_confidence < 0.85) FROM clean.rhs_district
UNION ALL
SELECT 'travel_time', COUNT(*), COUNT(*) FILTER (WHERE used_fallback) FROM clean.travel_time
UNION ALL
SELECT 'phc_locations', COUNT(*), COUNT(*) FILTER (WHERE geocoded) FROM clean.phc_locations;