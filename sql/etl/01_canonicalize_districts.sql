-- ============================================================
-- ETL: Canonicalize District Registry from Census 2011
-- ============================================================
-- Run order: 1 (first ETL script)
-- Purpose: Build the master district registry - all downstream joins depend on this
-- ============================================================

-- Step 1: Load Census 2011 district codes and names as the canonical source
-- This assumes you have downloaded Census 2011 district data as CSV
-- Source: https://censusindia.gov.in/census.website/data/census-tables

INSERT INTO clean.district_registry (
    district_code,
    state_code,
    state_name,
    district_name_canonical,
    district_name_census_2011,
    is_tribal_district,
    is_hilly_district,
    is_desert_district,
    centroid_lat,
    centroid_lon,
    source,
    confidence_score
)
SELECT
    -- Census 2011 district code (4 digits: state(2) + district(2))
    LPAD(state_code::text, 2, '0') || LPAD(district_code::text, 2, '0') AS district_code,
    LPAD(state_code::text, 2, '0') AS state_code,
    state_name,
    district_name AS district_name_canonical,
    district_name AS district_name_census_2011,
    -- Tribal/hilly classification from Census
    CASE WHEN TRIBE = '1' THEN TRUE ELSE FALSE END AS is_tribal_district,
    CASE WHEN HILL = '1' THEN TRUE ELSE FALSE END AS is_hilly_district,
    CASE WHEN DESERT = '1' THEN TRUE ELSE FALSE END AS is_desert_district,
    NULL::numeric AS centroid_lat,  -- Will be populated from shapefile
    NULL::numeric AS centroid_lon,
    'census_2011' AS source,
    1.0 AS confidence_score
FROM staging.census_pop_raw
WHERE census_year = 2011
  AND district_code != '00'  -- Exclude state totals
ON CONFLICT (district_code) DO UPDATE SET
    state_name = EXCLUDED.state_name,
    district_name_canonical = EXCLUDED.district_name_canonical,
    district_name_census_2011 = EXCLUDED.district_name_census_2011,
    is_tribal_district = EXCLUDED.is_tribal_district,
    is_hilly_district = EXCLUDED.is_hilly_district,
    is_desert_district = EXCLUDED.is_desert_district,
    updated_at = NOW();

-- Step 2: Populate centroids from district shapefile (run after loading shapefile)
-- This requires: shp2pgsql -s 4326 -I districts.shp clean.district_geometry | psql
-- Then run:
/*
UPDATE clean.district_registry dr
SET centroid_lat = ST_Y(ST_Centroid(dg.geom)),
    centroid_lon = ST_X(ST_Centroid(dg.geom))
FROM clean.district_geometry dg
WHERE dg.district_code = dr.district_code;
*/

-- Step 3: Add known name variants for fuzzy matching
-- This is a manual curation step - add variants as you discover them
-- Example for Uttar Pradesh:
UPDATE clean.district_registry
SET name_variants = array_append(name_variants, variant)
FROM (VALUES
    ('0901', 'Allahabad'),          -- Now Prayagraj
    ('0901', 'Prayagraj'),
    ('0915', 'Faizabad'),           -- Now Ayodhya
    ('0915', 'Ayodhya'),
    ('0955', 'Jyotiba Phule Nagar'), -- Now Amroha
    ('0955', 'Amroha'),
    ('0967', 'Sant Ravidas Nagar'), -- Now Bhadohi
    ('0967', 'Bhadohi'),
    ('1001', 'Patna'),
    ('1001', 'Patna Rural'),
    ('2301', 'Bhopal'),
    ('2301', 'Bhopal Urban'),
    ('0801', 'Ajmer'),
    ('0801', 'Ajmer Urban'),
    ('1901', 'Kolkata'),
    ('1901', 'Kolkata District'),
    ('2101', 'Angul'),
    ('2001', 'Ranchi'),
    ('1801', 'Kamrup'),
    ('1801', 'Kamrup Metropolitan')
) AS v(district_code, variant)
WHERE clean.district_registry.district_code = v.district_code;

-- Step 4: Create a view for easy fuzzy matching lookup
CREATE OR REPLACE VIEW clean.v_district_fuzzy_match AS
SELECT
    district_code,
    state_name,
    district_name_canonical,
    unnest(name_variants) AS variant_name,
    1.0 AS variant_confidence
FROM clean.district_registry
UNION ALL
SELECT
    district_code,
    state_name,
    district_name_canonical,
    district_name_canonical AS variant_name,
    1.0 AS variant_confidence
FROM clean.district_registry
UNION ALL
SELECT
    district_code,
    state_name,
    district_name_canonical,
    district_name_census_2011 AS variant_name,
    1.0 AS variant_confidence
FROM clean.district_registry;