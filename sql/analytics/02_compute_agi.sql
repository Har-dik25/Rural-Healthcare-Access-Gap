-- ============================================================
-- ANALYTICS: Compute Access Gap Index (AGI)
-- ============================================================
-- Run order: 2 (after components)
-- Purpose: Composite AGI + infra/staffing sub-indices + tiers + ranks
-- ============================================================

INSERT INTO analytic.access_gap_index (
    district_code,
    state_name,
    district_name,
    access_gap_index,
    infra_gap_index,
    staffing_gap_index,
    agi_national_percentile,
    agi_state_percentile,
    infra_national_percentile,
    staffing_national_percentile,
    agi_tier,
    infra_tier,
    staffing_tier,
    problem_type,
    national_rank,
    state_rank,
    computation_version
)
WITH weighted AS (
    SELECT
        dc.district_code,
        dc.state_name,
        dc.district_name,
        -- Composite AGI
        ROUND(
            dc.weight_doctor_gap * dc.doctor_gap_score +
            dc.weight_phc_density * dc.phc_density_score +
            dc.weight_travel_time * dc.travel_time_score +
            dc.weight_vacancy * dc.vacancy_score +
            dc.weight_facility_quality * dc.facility_quality_score
        , 1) AS access_gap_index,
        -- Infra sub-index (PHC density 25% + Travel 20% + Facility 10% = 55% total)
        ROUND(
            (dc.weight_phc_density * dc.phc_density_score +
             dc.weight_travel_time * dc.travel_time_score +
             dc.weight_facility_quality * dc.facility_quality_score) / 0.55
        , 1) AS infra_gap_index,
        -- Staffing sub-index (Doctor gap 30% + Vacancy 15% = 45% total)
        ROUND(
            (dc.weight_doctor_gap * dc.doctor_gap_score +
             dc.weight_vacancy * dc.vacancy_score) / 0.45
        , 1) AS staffing_gap_index
    FROM analytic.district_components dc
),
percentiled AS (
    SELECT
        *,
        -- National percentiles
        PERCENT_RANK() OVER (ORDER BY access_gap_index) * 100 AS agi_national_percentile,
        PERCENT_RANK() OVER (ORDER BY infra_gap_index) * 100 AS infra_national_percentile,
        PERCENT_RANK() OVER (ORDER BY staffing_gap_index) * 100 AS staffing_national_percentile,
        -- State percentiles
        PERCENT_RANK() OVER (PARTITION BY state_name ORDER BY access_gap_index) * 100 AS agi_state_percentile
    FROM weighted
),
tiered AS (
    SELECT
        *,
        -- National tier (percentile-based)
        CASE
            WHEN agi_national_percentile >= 80 THEN 'Critical'
            WHEN agi_national_percentile >= 60 THEN 'Serious'
            WHEN agi_national_percentile >= 40 THEN 'Moderate'
            ELSE 'Adequate'
        END AS agi_tier,
        CASE
            WHEN infra_national_percentile >= 70 THEN 'Critical'
            WHEN infra_national_percentile >= 50 THEN 'Serious'
            WHEN infra_national_percentile >= 30 THEN 'Moderate'
            ELSE 'Adequate'
        END AS infra_tier,
        CASE
            WHEN staffing_national_percentile >= 70 THEN 'Critical'
            WHEN staffing_national_percentile >= 50 THEN 'Serious'
            WHEN staffing_national_percentile >= 30 THEN 'Moderate'
            ELSE 'Adequate'
        END AS staffing_tier,
        -- Problem classification
        CASE
            WHEN infra_national_percentile >= 70 AND staffing_national_percentile >= 70 THEN 'dual_critical'
            WHEN infra_national_percentile >= 70 THEN 'infra_critical'
            WHEN staffing_national_percentile >= 70 THEN 'staffing_critical'
            ELSE 'adequate'
        END AS problem_type,
        -- National rank
        RANK() OVER (ORDER BY access_gap_index DESC) AS national_rank
    FROM percentiled
),
state_ranked AS (
    SELECT
        *,
        RANK() OVER (PARTITION BY state_name ORDER BY access_gap_index DESC) AS state_rank
    FROM tiered
)
SELECT
    district_code,
    state_name,
    district_name,
    access_gap_index,
    infra_gap_index,
    staffing_gap_index,
    agi_national_percentile,
    agi_state_percentile,
    infra_national_percentile,
    staffing_national_percentile,
    agi_tier,
    infra_tier,
    staffing_tier,
    problem_type,
    national_rank,
    state_rank,
    'v1.0'
FROM state_ranked
ON CONFLICT (district_code) DO UPDATE SET
    state_name = EXCLUDED.state_name,
    district_name = EXCLUDED.district_name,
    access_gap_index = EXCLUDED.access_gap_index,
    infra_gap_index = EXCLUDED.infra_gap_index,
    staffing_gap_index = EXCLUDED.staffing_gap_index,
    agi_national_percentile = EXCLUDED.agi_national_percentile,
    agi_state_percentile = EXCLUDED.agi_state_percentile,
    infra_national_percentile = EXCLUDED.infra_national_percentile,
    staffing_national_percentile = EXCLUDED.staffing_national_percentile,
    agi_tier = EXCLUDED.agi_tier,
    infra_tier = EXCLUDED.infra_tier,
    staffing_tier = EXCLUDED.staffing_tier,
    problem_type = EXCLUDED.problem_type,
    national_rank = EXCLUDED.national_rank,
    state_rank = EXCLUDED.state_rank,
    computed_at = NOW(),
    computation_version = EXCLUDED.computation_version;