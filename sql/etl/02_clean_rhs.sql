-- ============================================================
-- ETL: Clean RHS Data -> clean.rhs_district
-- ============================================================
-- Run order: 2
-- Purpose: Match raw RHS data to canonical districts, aggregate to district level
-- ============================================================

-- Step 1: Create a temporary table with fuzzy-matched district codes
CREATE TEMP TABLE tmp_rhs_matched AS
WITH rhs_with_match AS (
    SELECT
        r.*,
        dr.district_code,
        dr.district_name_canonical,
        dr.state_name AS canonical_state,
        -- Fuzzy match score using pg_trgm similarity
        GREATEST(
            similarity(LOWER(r.district_name_raw), LOWER(dr.district_name_canonical)),
            (
                SELECT MAX(similarity(LOWER(r.district_name_raw), LOWER(variant)))
                FROM clean.v_district_fuzzy_match v
                WHERE v.district_code = dr.district_code
            )
        ) AS match_score
    FROM staging.rhs_raw r
    JOIN clean.district_registry dr ON dr.state_name ILIKE r.state_name || '%'
    WHERE r.source_year = (SELECT MAX(source_year) FROM staging.rhs_raw)
)
SELECT DISTINCT ON (district_code)
    district_code,
    district_name_canonical,
    source_year,
    -- Take the row with highest match score per district
    MAX(phc_count) AS phc_count,
    MAX(chc_count) AS chc_count,
    MAX(sc_count) AS sc_count,
    MAX(dh_count) AS dh_count,
    MAX(sanctioned_doctors) AS sanctioned_doctors,
    MAX(in_position_doctors) AS in_position_doctors,
    MAX(sanctioned_nurses) AS sanctioned_nurses,
    MAX(in_position_nurses) AS in_position_nurses,
    MAX(sanctioned_pharmacists) AS sanctioned_pharmacists,
    MAX(in_position_pharmacists) AS in_position_pharmacists,
    MAX(sanctioned_lab_tech) AS sanctioned_lab_tech,
    MAX(in_position_lab_tech) AS in_position_lab_tech,
    MAX(phc_with_electricity) AS phc_with_electricity,
    MAX(phc_with_water) AS phc_with_water,
    MAX(phc_with_lab) AS phc_with_lab,
    MAX(phc_with_ot) AS phc_with_ot,
    MAX(match_score) AS rhs_match_confidence,
    ARRAY_AGG(DISTINCT source_file) AS source_files
FROM rhs_with_match
WHERE match_score >= 0.7  -- Minimum threshold
GROUP BY district_code, district_name_canonical, source_year
ORDER BY district_code, match_score DESC;

-- Step 2: Insert/Update clean.rhs_district
INSERT INTO clean.rhs_district (
    district_code,
    source_year,
    phc_count,
    chc_count,
    sc_count,
    dh_count,
    sanctioned_doctors,
    in_position_doctors,
    sanctioned_nurses,
    in_position_nurses,
    sanctioned_pharmacists,
    in_position_pharmacists,
    sanctioned_lab_tech,
    in_position_lab_tech,
    phc_with_electricity,
    phc_with_water,
    phc_with_lab,
    phc_with_ot,
    rhs_match_confidence,
    source_files,
    last_updated
)
SELECT
    district_code,
    source_year,
    COALESCE(phc_count, 0),
    COALESCE(chc_count, 0),
    COALESCE(sc_count, 0),
    COALESCE(dh_count, 0),
    COALESCE(sanctioned_doctors, 0),
    COALESCE(in_position_doctors, 0),
    COALESCE(sanctioned_nurses, 0),
    COALESCE(in_position_nurses, 0),
    COALESCE(sanctioned_pharmacists, 0),
    COALESCE(in_position_pharmacists, 0),
    COALESCE(sanctioned_lab_tech, 0),
    COALESCE(in_position_lab_tech, 0),
    COALESCE(phc_with_electricity, 0),
    COALESCE(phc_with_water, 0),
    COALESCE(phc_with_lab, 0),
    COALESCE(phc_with_ot, 0),
    rhs_match_confidence,
    source_files,
    NOW()
FROM tmp_rhs_matched
ON CONFLICT (district_code) DO UPDATE SET
    source_year = EXCLUDED.source_year,
    phc_count = EXCLUDED.phc_count,
    chc_count = EXCLUDED.chc_count,
    sc_count = EXCLUDED.sc_count,
    dh_count = EXCLUDED.dh_count,
    sanctioned_doctors = EXCLUDED.sanctioned_doctors,
    in_position_doctors = EXCLUDED.in_position_doctors,
    sanctioned_nurses = EXCLUDED.sanctioned_nurses,
    in_position_nurses = EXCLUDED.in_position_nurses,
    sanctioned_pharmacists = EXCLUDED.sanctioned_pharmacists,
    in_position_pharmacists = EXCLUDED.in_position_pharmacists,
    sanctioned_lab_tech = EXCLUDED.sanctioned_lab_tech,
    in_position_lab_tech = EXCLUDED.in_position_lab_tech,
    phc_with_electricity = EXCLUDED.phc_with_electricity,
    phc_with_water = EXCLUDED.phc_with_water,
    phc_with_lab = EXCLUDED.phc_with_lab,
    phc_with_ot = EXCLUDED.phc_with_ot,
    rhs_match_confidence = EXCLUDED.rhs_match_confidence,
    source_files = EXCLUDED.source_files,
    last_updated = NOW();

-- Step 3: Log unmatched districts for manual review
INSERT INTO analytic.data_quality_log (table_name, district_code, check_name, check_result, details)
SELECT
    'rhs_district' AS table_name,
    NULL AS district_code,
    'rhs_unmatched_districts' AS check_name,
    'WARN' AS check_result,
    jsonb_build_object(
        'unmatched_count', COUNT(*),
        'districts', ARRAY_AGG(district_name_raw),
        'states', ARRAY_AGG(DISTINCT state_name)
    ) AS details
FROM staging.rhs_raw r
WHERE NOT EXISTS (
    SELECT 1 FROM clean.district_registry dr
    WHERE dr.state_name ILIKE r.state_name || '%'
      AND (
          similarity(LOWER(r.district_name_raw), LOWER(dr.district_name_canonical)) >= 0.7
          OR EXISTS (
              SELECT 1 FROM clean.v_district_fuzzy_match v
              WHERE v.district_code = dr.district_code
                AND similarity(LOWER(r.district_name_raw), LOWER(v.variant_name)) >= 0.7
          )
      )
)
  AND r.source_year = (SELECT MAX(source_year) FROM staging.rhs_raw);