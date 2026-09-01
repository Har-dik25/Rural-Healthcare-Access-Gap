-- ============================================================
-- ETL: Clean NHM Infrastructure -> clean.nhm_infra_district
-- ============================================================
-- Run order: 5
-- Purpose: Aggregate facility-level NHM data to district level
-- ============================================================

-- Step 1: Match NHM facilities to canonical districts
CREATE TEMP TABLE tmp_nhm_matched AS
SELECT
    n.*,
    dr.district_code,
    dr.district_name_canonical,
    GREATEST(
        similarity(LOWER(n.district_name_raw), LOWER(dr.district_name_canonical)),
        (
            SELECT MAX(similarity(LOWER(n.district_name_raw), LOWER(variant)))
            FROM clean.v_district_fuzzy_match v
            WHERE v.district_code = dr.district_code
        )
    ) AS match_score
FROM staging.nhm_infra_raw n
JOIN clean.district_registry dr ON dr.state_name ILIKE n.state_name || '%'
WHERE n.source_year = (SELECT MAX(source_year) FROM staging.nhm_infra_raw)
  AND (
      similarity(LOWER(n.district_name_raw), LOWER(dr.district_name_canonical)) >= 0.7
      OR EXISTS (
          SELECT 1 FROM clean.v_district_fuzzy_match v
          WHERE v.district_code = dr.district_code
            AND similarity(LOWER(n.district_name_raw), LOWER(v.variant_name)) >= 0.7
      )
  );

-- Step 2: Aggregate to district level
INSERT INTO clean.nhm_infra_district (
    district_code,
    source_year,
    phc_total,
    phc_with_electricity,
    phc_with_water,
    phc_with_lab,
    phc_with_ot,
    phc_with_functional_fridge,
    chc_total,
    chc_with_specialists,
    chc_with_blood_storage,
    total_phc_beds,
    total_chc_beds,
    total_dh_beds,
    facility_match_rate,
    last_updated
)
SELECT
    district_code,
    MAX(source_year) AS source_year,
    COUNT(*) FILTER (WHERE facility_type = 'PHC') AS phc_total,
    COUNT(*) FILTER (WHERE facility_type = 'PHC' AND has_electricity) AS phc_with_electricity,
    COUNT(*) FILTER (WHERE facility_type = 'PHC' AND has_water_supply) AS phc_with_water,
    COUNT(*) FILTER (WHERE facility_type = 'PHC' AND has_lab) AS phc_with_lab,
    COUNT(*) FILTER (WHERE facility_type = 'PHC' AND has_operation_theatre) AS phc_with_ot,
    COUNT(*) FILTER (WHERE facility_type = 'PHC' AND has_functional_fridge) AS phc_with_functional_fridge,
    COUNT(*) FILTER (WHERE facility_type = 'CHC') AS chc_total,
    COUNT(*) FILTER (WHERE facility_type = 'CHC' AND num_doctors_posted >= 4) AS chc_with_specialists,
    COUNT(*) FILTER (WHERE facility_type = 'CHC' AND has_blood_storage) AS chc_with_blood_storage,
    COALESCE(SUM(num_beds) FILTER (WHERE facility_type = 'PHC'), 0) AS total_phc_beds,
    COALESCE(SUM(num_beds) FILTER (WHERE facility_type = 'CHC'), 0) AS total_chc_beds,
    COALESCE(SUM(num_beds) FILTER (WHERE facility_type = 'DH'), 0) AS total_dh_beds,
    -- Match rate: % of RHS PHC count that we found in NHM data
    CASE 
        WHEN rhs.phc_count > 0 
        THEN COUNT(*) FILTER (WHERE facility_type = 'PHC')::numeric / rhs.phc_count
        ELSE NULL
    END AS facility_match_rate,
    NOW()
FROM tmp_nhm_matched n
LEFT JOIN clean.rhs_district rhs ON rhs.district_code = tmp_nhm_matched.district_code
GROUP BY district_code, rhs.phc_count
ON CONFLICT (district_code) DO UPDATE SET
    source_year = EXCLUDED.source_year,
    phc_total = EXCLUDED.phc_total,
    phc_with_electricity = EXCLUDED.phc_with_electricity,
    phc_with_water = EXCLUDED.phc_with_water,
    phc_with_lab = EXCLUDED.phc_with_lab,
    phc_with_ot = EXCLUDED.phc_with_ot,
    phc_with_functional_fridge = EXCLUDED.phc_with_functional_fridge,
    chc_total = EXCLUDED.chc_total,
    chc_with_specialists = EXCLUDED.chc_with_specialists,
    chc_with_blood_storage = EXCLUDED.chc_with_blood_storage,
    total_phc_beds = EXCLUDED.total_phc_beds,
    total_chc_beds = EXCLUDED.total_chc_beds,
    total_dh_beds = EXCLUDED.total_dh_beds,
    facility_match_rate = EXCLUDED.facility_match_rate,
    last_updated = NOW();