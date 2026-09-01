-- ============================================================
-- ANALYTICS: Compute Component Scores
-- ============================================================
-- Run order: 1
-- Purpose: Calculate raw component values and normalized scores (0-100)
-- ============================================================

-- Step 1: Compute raw component values per district
CREATE TEMP TABLE tmp_raw_components AS
SELECT
    dr.district_code,
    dr.state_name,
    dr.district_name_canonical AS district_name,
    dr.is_tribal_district,
    dr.is_hilly_district,
    
    -- Population (2024 rural projection)
    cp.projected_2024_rural AS population_rural,
    
    -- RHS data
    rhs.phc_count,
    rhs.sanctioned_doctors,
    rhs.in_position_doctors,
    rhs.sanctioned_nurses,
    rhs.in_position_nurses,
    
    -- Travel time
    tt.travel_time_minutes,
    
    -- Facility quality from NHM
    nhm.phc_total,
    nhm.phc_with_electricity,
    nhm.phc_with_water,
    nhm.phc_with_lab,
    nhm.phc_with_ot,
    nhm.total_phc_beds,
    
    -- IPHS norms
    CASE 
        WHEN dr.is_tribal_district OR dr.is_hilly_district 
        THEN 20000 
        ELSE 30000 
    END AS phc_population_norm,
    1.0 AS doctors_per_10k_norm

FROM clean.district_registry dr
LEFT JOIN clean.census_population cp ON cp.district_code = dr.district_code
LEFT JOIN clean.rhs_district rhs ON rhs.district_code = dr.district_code
LEFT JOIN clean.travel_time tt ON tt.district_code = dr.district_code
LEFT JOIN clean.nhm_infra_district nhm ON nhm.district_code = dr.district_code
WHERE cp.projected_2024_rural IS NOT NULL
  AND rhs.phc_count IS NOT NULL
  AND rhs.phc_count > 0
  AND rhs.sanctioned_doctors IS NOT NULL;

-- Step 2: Calculate raw component values
CREATE TEMP TABLE tmp_component_values AS
SELECT
    district_code,
    state_name,
    district_name,
    
    -- Doctor gap: (sanctioned - in_position) per 10k rural population
    CASE 
        WHEN population_rural > 0 
        THEN GREATEST(0, (sanctioned_doctors - in_position_doctors)) * 10000.0 / population_rural
        ELSE NULL
    END AS doctor_gap_per_10k,
    
    -- PHC density: rural population per PHC
    CASE 
        WHEN phc_count > 0 
        THEN population_rural::numeric / phc_count
        ELSE NULL
    END AS phc_population_ratio,
    
    -- Travel time (already in minutes)
    travel_time_minutes,
    
    -- Vacancy rate: 1 - in_position/sanctioned
    CASE 
        WHEN sanctioned_doctors > 0 
        THEN (1 - in_position_doctors::numeric / sanctioned_doctors) * 100
        ELSE NULL
    END AS vacancy_rate_pct,
    
    -- Facility quality: 5-point checklist (electricity, water, lab, OT, beds>=6)
    -- Each PHC gets 0-5, then average across PHCs
    CASE 
        WHEN phc_total > 0 
        THEN (
            (phc_with_electricity::numeric / phc_total) +
            (phc_with_water::numeric / phc_total) +
            (phc_with_lab::numeric / phc_total) +
            (phc_with_ot::numeric / phc_total) +
            CASE WHEN total_phc_beds / NULLIF(phc_total, 0) >= 6 THEN 1 ELSE 0 END
        ) / 5.0 * 5.0  -- Scale to 0-5
        ELSE NULL
    END AS facility_quality_score_raw,
    
    -- Norms for normalization
    phc_population_norm,
    doctors_per_10k_norm

FROM tmp_raw_components;

-- Step 3: Normalize to percentile ranks (0-100)
-- Using PERCENT_RANK() for robustness to outliers
INSERT INTO analytic.district_components (
    district_code,
    state_name,
    district_name,
    doctor_gap_per_10k,
    phc_population_ratio,
    travel_time_minutes,
    vacancy_rate_pct,
    facility_quality_score_raw,
    doctor_gap_score,
    phc_density_score,
    travel_time_score,
    vacancy_score,
    facility_quality_score,
    weight_doctor_gap,
    weight_phc_density,
    weight_travel_time,
    weight_vacancy,
    weight_facility_quality,
    computation_version
)
SELECT
    district_code,
    state_name,
    district_name,
    doctor_gap_per_10k,
    phc_population_ratio,
    travel_time_minutes,
    vacancy_rate_pct,
    facility_quality_score_raw,
    -- Percentile normalization (higher raw = worse gap = higher score)
    PERCENT_RANK() OVER (ORDER BY doctor_gap_per_10k) * 100 AS doctor_gap_score,
    PERCENT_RANK() OVER (ORDER BY phc_population_ratio) * 100 AS phc_density_score,
    PERCENT_RANK() OVER (ORDER BY travel_time_minutes) * 100 AS travel_time_score,
    PERCENT_RANK() OVER (ORDER BY vacancy_rate_pct) * 100 AS vacancy_score,
    PERCENT_RANK() OVER (ORDER BY facility_quality_score_raw) * 100 AS facility_quality_score,
    0.30, 0.25, 0.20, 0.15, 0.10,
    'v1.0'
FROM tmp_component_values
WHERE doctor_gap_per_10k IS NOT NULL
  AND phc_population_ratio IS NOT NULL
  AND travel_time_minutes IS NOT NULL
  AND vacancy_rate_pct IS NOT NULL
  AND facility_quality_score_raw IS NOT NULL
ON CONFLICT (district_code) DO UPDATE SET
    state_name = EXCLUDED.state_name,
    district_name = EXCLUDED.district_name,
    doctor_gap_per_10k = EXCLUDED.doctor_gap_per_10k,
    phc_population_ratio = EXCLUDED.phc_population_ratio,
    travel_time_minutes = EXCLUDED.travel_time_minutes,
    vacancy_rate_pct = EXCLUDED.vacancy_rate_pct,
    facility_quality_score_raw = EXCLUDED.facility_quality_score_raw,
    doctor_gap_score = EXCLUDED.doctor_gap_score,
    phc_density_score = EXCLUDED.phc_density_score,
    travel_time_score = EXCLUDED.travel_time_score,
    vacancy_score = EXCLUDED.vacancy_score,
    facility_quality_score = EXCLUDED.facility_quality_score,
    computed_at = NOW(),
    computation_version = EXCLUDED.computation_version;