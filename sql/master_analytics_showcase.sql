-- =====================================================================
-- MASTER SQL ANALYTICS SHOWCASE QUERIES
-- Project: Rural Healthcare Access Gap Mapper
-- Database: rhagm.db (SQLite / PostgreSQL compliant)
-- Focus: Advanced SQL for Data Analytics (Window Functions, CTEs, 
--        Multi-level Aggregations, Case Expressions, What-If Simulation)
-- =====================================================================

-- ---------------------------------------------------------------------
-- QUERY 1: The Top 20 Most Underserved Districts Nationally (Goal 2)
-- Demonstrates: JOINs, Window Ranking, Percentile Ranks, Problem Classification
-- ---------------------------------------------------------------------
SELECT
    agi.national_rank,
    dr.district_name_canonical AS district_name,
    dr.state_name,
    agi.access_gap_index,
    agi.agi_tier,
    agi.problem_type,
    cp.projected_2024_rural AS rural_population_2024,
    rhs.doctor_vacancy,
    rhs.phc_count,
    ROUND(tt.travel_time_minutes, 1) AS travel_time_mins,
    agi.infra_gap_index,
    agi.staffing_gap_index
FROM clean_district_registry dr
JOIN clean_census_population cp ON cp.district_code = dr.district_code
JOIN clean_rhs_district rhs ON rhs.district_code = dr.district_code
JOIN clean_travel_time tt ON tt.district_code = dr.district_code
JOIN analytic_access_gap_index agi ON agi.district_code = dr.district_code
ORDER BY agi.national_rank ASC
LIMIT 20;


-- ---------------------------------------------------------------------
-- QUERY 2: State-Level Performance & Disparity Summary (Goal 2 & 3)
-- Demonstrates: Aggregate Functions (AVG, SUM, COUNT), Conditional Aggregation, 
--               Window Ranking of States by Critical District Burden
-- ---------------------------------------------------------------------
WITH state_aggregates AS (
    SELECT
        state_name,
        COUNT(*) AS total_districts_analyzed,
        ROUND(AVG(access_gap_index), 2) AS avg_state_agi,
        ROUND(AVG(infra_gap_index), 2) AS avg_infra_gap,
        ROUND(AVG(staffing_gap_index), 2) AS avg_staffing_gap,
        SUM(CASE WHEN agi_tier = 'Critical' THEN 1 ELSE 0 END) AS critical_districts_count,
        SUM(CASE WHEN agi_tier = 'Serious' THEN 1 ELSE 0 END) AS serious_districts_count,
        SUM(CASE WHEN problem_type = 'dual_critical' THEN 1 ELSE 0 END) AS dual_critical_count,
        SUM(CASE WHEN problem_type = 'infra_critical' THEN 1 ELSE 0 END) AS infra_critical_count,
        SUM(CASE WHEN problem_type = 'staffing_critical' THEN 1 ELSE 0 END) AS staffing_critical_count,
        SUM(population_2024_rural) AS total_rural_population,
        SUM(doctor_vacancy) AS total_unfilled_doctor_posts
    FROM v_district_summary
    GROUP BY state_name
)
SELECT
    DENSE_RANK() OVER (ORDER BY critical_districts_count DESC, avg_state_agi DESC) AS state_priority_rank,
    state_name,
    total_districts_analyzed,
    avg_state_agi,
    critical_districts_count,
    serious_districts_count,
    dual_critical_count,
    total_unfilled_doctor_posts,
    total_rural_population,
    ROUND(CAST(critical_districts_count AS REAL) / total_districts_analyzed * 100.0, 1) AS pct_districts_critical
FROM state_aggregates
ORDER BY state_priority_rank ASC;


-- ---------------------------------------------------------------------
-- QUERY 3: Infrastructure vs. Staffing Diagnostic Cohorts (Goal 3)
-- Demonstrates: Multi-criteria CASE logic, Filtering by Cohort Type
-- ---------------------------------------------------------------------
SELECT
    problem_type,
    COUNT(*) AS district_count,
    ROUND(AVG(access_gap_index), 1) AS avg_agi,
    ROUND(AVG(infra_gap_index), 1) AS avg_infra_gap,
    ROUND(AVG(staffing_gap_index), 1) AS avg_staffing_gap,
    SUM(doctor_vacancy) AS total_doctor_shortfall,
    SUM(phc_count) AS total_phcs_operating,
    SUM(population_2024_rural) AS total_population_impacted,
    CASE 
        WHEN problem_type = 'dual_critical' THEN 'Urgent: Simultaneous PHC construction and physician recruitment drives'
        WHEN problem_type = 'staffing_critical' THEN 'HR Focus: Fill sanctioned doctor/nurse posts & offer rural retention incentives'
        WHEN problem_type = 'infra_critical' THEN 'Capital Focus: Build additional PHCs to reduce travel time and catchment load'
        ELSE 'Monitor: Facilities and staffing currently within acceptable benchmark ratios'
    END AS policy_recommendation
FROM v_district_summary
GROUP BY problem_type
ORDER BY avg_agi DESC;


-- ---------------------------------------------------------------------
-- QUERY 4: 5-Component Contribution Analysis (Goal 1 & 5)
-- Demonstrates: Mathematical Score Breakdown, Percentile Decomposition
-- ---------------------------------------------------------------------
SELECT
    district_name,
    state_name,
    access_gap_index,
    agi_tier,
    -- Individual weighted point contributions (must sum to AGI)
    ROUND(0.30 * doctor_gap_score, 2) AS doc_gap_contrib_pts,
    ROUND(0.25 * phc_density_score, 2) AS phc_density_contrib_pts,
    ROUND(0.20 * travel_time_score, 2) AS travel_time_contrib_pts,
    ROUND(0.15 * vacancy_score, 2) AS vacancy_contrib_pts,
    ROUND(0.10 * facility_quality_score, 2) AS facility_quality_contrib_pts,
    -- Dominant driver identification using CASE
    CASE 
        WHEN (0.30 * doctor_gap_score) >= (0.25 * phc_density_score) 
         AND (0.30 * doctor_gap_score) >= (0.20 * travel_time_score) THEN 'Doctor Shortage'
        WHEN (0.25 * phc_density_score) >= (0.20 * travel_time_score) THEN 'High Population Per PHC'
        ELSE 'Remote Travel Time / Terrain'
    END AS primary_gap_driver
FROM v_district_summary
WHERE agi_tier = 'Critical'
ORDER BY access_gap_index DESC;


-- ---------------------------------------------------------------------
-- QUERY 5: What-If Action & Resource Allocation Calculator (Goal 4)
-- Demonstrates: CROSS JOIN parameter simulation, Budgetary Estimation (₹ Lakhs & Crores)
-- ---------------------------------------------------------------------
SELECT
    w.state_name,
    w.district_name,
    w.current_agi,
    w.current_tier,
    -- Targets to reach 'Moderate' status
    w.doctors_to_moderate AS doctors_to_recruit,
    w.phcs_to_moderate AS phcs_to_construct,
    w.cost_to_moderate_lakhs AS estimated_cost_lakhs,
    ROUND(w.cost_to_moderate_lakhs / 100.0, 2) AS estimated_cost_crores
FROM v_what_if_summary w
WHERE w.current_tier = 'Critical'
ORDER BY w.cost_to_moderate_lakhs DESC;


-- ---------------------------------------------------------------------
-- QUERY 6: Phase 2 Pilot Village / Sub-Centre Within-District Disparity (Section 6a)
-- Demonstrates: Within-group variance, detecting underserved blocks masked by district averages
-- ---------------------------------------------------------------------
SELECT
    p.state_name,
    p.district_name,
    p.block_name,
    p.subcentre_name,
    p.population_covered,
    p.phc_distance_km,
    p.travel_time_mins,
    p.block_agi_score,
    p.district_agi_score,
    p.within_district_disparity,
    CASE 
        WHEN p.within_district_disparity > 10.0 THEN 'Severe within-district disparity (Hidden Hotspot)'
        WHEN p.within_district_disparity > 0.0 THEN 'Slightly worse than district average'
        ELSE 'Better served than district average'
    END AS equity_assessment
FROM v_pilot_subcentre_summary p
ORDER BY p.within_district_disparity DESC;
