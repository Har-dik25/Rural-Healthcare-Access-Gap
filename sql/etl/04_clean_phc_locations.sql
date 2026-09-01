-- ============================================================
-- ETL: Clean PHC Locations -> clean.phc_locations
-- ============================================================
-- Run order: 4
-- Purpose: Geocode all PHCs, deduplicate, assign to districts
-- ============================================================

-- Step 1: Load PHC master list with existing coordinates
CREATE TEMP TABLE tmp_phc_raw AS
SELECT
    pm.*,
    dr.district_code
FROM staging.phc_master_raw pm
JOIN clean.district_registry dr ON dr.state_name ILIKE pm.state_name || '%'
WHERE pm.source_year = (SELECT MAX(source_year) FROM staging.phc_master_raw)
  AND (
      similarity(LOWER(pm.district_name_raw), LOWER(dr.district_name_canonical)) >= 0.7
      OR EXISTS (
          SELECT 1 FROM clean.v_district_fuzzy_match v
          WHERE v.district_code = dr.district_code
            AND similarity(LOWER(pm.district_name_raw), LOWER(v.variant_name)) >= 0.7
      )
  );

-- Step 2: Insert PHCs with existing coordinates
INSERT INTO clean.phc_locations (
    district_code,
    phc_name,
    phc_code,
    block_name,
    latitude,
    longitude,
    is_functional,
    geocoded,
    geocode_source,
    geocode_confidence
)
SELECT
    district_code,
    phc_name,
    phc_code,
    block_name,
    latitude,
    longitude,
    is_functional,
    FALSE AS geocoded,
    'original' AS geocode_source,
    1.0 AS geocode_confidence
FROM tmp_phc_raw
WHERE latitude IS NOT NULL AND longitude IS NOT NULL
ON CONFLICT (district_code, phc_name) DO UPDATE SET
    phc_code = EXCLUDED.phc_code,
    block_name = EXCLUDED.block_name,
    latitude = EXCLUDED.latitude,
    longitude = EXCLUDED.longitude,
    is_functional = EXCLUDED.is_functional,
    geocoded = EXCLUDED.geocoded,
    geocode_source = EXCLUDED.geocode_source,
    geocode_confidence = EXCLUDED.geocode_confidence;

-- Step 3: Geocode missing PHCs using Python script (see scripts/routing/geocode_phcs.py)
-- This is a placeholder - actual geocoding happens in Python
-- After geocoding, update with:
/*
INSERT INTO clean.phc_locations (district_code, phc_name, phc_code, block_name, latitude, longitude, is_functional, geocoded, geocode_source, geocode_confidence)
SELECT district_code, phc_name, phc_code, block_name, latitude, longitude, is_functional, TRUE, 'nominatim', 0.9
FROM tmp_geocoded_phcs
ON CONFLICT (district_code, phc_name) DO UPDATE SET
    latitude = EXCLUDED.latitude,
    longitude = EXCLUDED.longitude,
    geocoded = TRUE,
    geocode_source = 'nominatim',
    geocode_confidence = 0.9;
*/

-- Step 4: Log geocoding status
INSERT INTO analytic.data_quality_log (table_name, check_name, check_result, details)
SELECT
    'phc_locations',
    'geocoding_status',
    CASE WHEN unmatched > 0 THEN 'WARN' ELSE 'PASS' END,
    jsonb_build_object(
        'total_phcs', total,
        'geocoded', geocoded,
        'missing_coords', unmatched,
        'geocode_rate_pct', ROUND(100.0 * geocoded / NULLIF(total, 0), 1)
    )
FROM (
    SELECT
        COUNT(*) AS total,
        COUNT(*) FILTER (WHERE geocoded) AS geocoded,
        COUNT(*) FILTER (WHERE NOT geocoded) AS unmatched
    FROM clean.phc_locations
) s;