-- ============================================================
-- ETL: Clean Census Population -> clean.census_population
-- ============================================================
-- Run order: 3
-- Purpose: Project Census 2011 to 2024 using state-level growth rates
-- ============================================================

-- Step 1: Calculate state-level annual growth rates from Census 2001-2011
-- (You need Census 2001 data loaded in staging.census_pop_raw with census_year=2001)
CREATE TEMP TABLE tmp_state_growth_rates AS
WITH census_2001 AS (
    SELECT state_code, SUM(total_population) AS pop_2001
    FROM staging.census_pop_raw
    WHERE census_year = 2001 AND district_code != '00'
    GROUP BY state_code
),
census_2011 AS (
    SELECT state_code, SUM(total_population) AS pop_2011
    FROM staging.census_pop_raw
    WHERE census_year = 2011 AND district_code != '00'
    GROUP BY state_code
)
SELECT
    c2011.state_code,
    -- Exponential growth rate: r = (1/10) * ln(P2011/P2001)
    CASE 
        WHEN c2001.pop_2001 > 0 
        THEN (1.0/10.0) * LN(c2011.pop_2011::numeric / c2001.pop_2001)
        ELSE 0.015  -- Default 1.5% if no 2001 data
    END AS annual_growth_rate_total,
    -- Rural growth rate (if available separately)
    CASE 
        WHEN r2001.rural_pop_2001 > 0 
        THEN (1.0/10.0) * LN(r2011.rural_pop_2011::numeric / r2001.rural_pop_2001)
        ELSE (1.0/10.0) * LN(c2011.pop_2011::numeric / c2001.pop_2001)
    END AS annual_growth_rate_rural
FROM census_2011 c2011
JOIN census_2001 c2001 ON c2001.state_code = c2011.state_code
LEFT JOIN (
    SELECT state_code, SUM(rural_population) AS rural_pop_2001
    FROM staging.census_pop_raw
    WHERE census_year = 2001 AND district_code != '00'
    GROUP BY state_code
) r2001 ON r2001.state_code = c2011.state_code
LEFT JOIN (
    SELECT state_code, SUM(rural_population) AS rural_pop_2011
    FROM staging.census_pop_raw
    WHERE census_year = 2011 AND district_code != '00'
    GROUP BY state_code
) r2011 ON r2011.state_code = c2011.state_code;

-- Step 2: Project district populations to 2022, 2023, 2024
INSERT INTO clean.census_population (
    district_code,
    census_2011_total,
    census_2011_rural,
    census_2011_urban,
    area_sqkm,
    projected_2022_total,
    projected_2022_rural,
    projected_2023_total,
    projected_2023_rural,
    projected_2024_total,
    projected_2024_rural,
    annual_growth_rate_total,
    annual_growth_rate_rural,
    projection_method,
    last_projected_at
)
SELECT
    dr.district_code,
    cp.total_population AS census_2011_total,
    cp.rural_population AS census_2011_rural,
    cp.urban_population AS census_2011_urban,
    cp.area_sqkm,
    -- Project: P(t) = P0 * e^(r*t)
    ROUND(cp.total_population * EXP(sgr.annual_growth_rate_total * 11)) AS projected_2022_total,
    ROUND(cp.rural_population * EXP(sgr.annual_growth_rate_rural * 11)) AS projected_2022_rural,
    ROUND(cp.total_population * EXP(sgr.annual_growth_rate_total * 12)) AS projected_2023_total,
    ROUND(cp.rural_population * EXP(sgr.annual_growth_rate_rural * 12)) AS projected_2023_rural,
    ROUND(cp.total_population * EXP(sgr.annual_growth_rate_total * 13)) AS projected_2024_total,
    ROUND(cp.rural_population * EXP(sgr.annual_growth_rate_rural * 13)) AS projected_2024_rural,
    sgr.annual_growth_rate_total,
    sgr.annual_growth_rate_rural,
    'exponential_state_rate' AS projection_method,
    NOW()
FROM staging.census_pop_raw cp
JOIN clean.district_registry dr ON dr.district_name_census_2011 = cp.district_name_raw
                                  AND dr.state_code = cp.state_code
JOIN tmp_state_growth_rates sgr ON sgr.state_code = cp.state_code
WHERE cp.census_year = 2011
  AND cp.district_code != '00'
ON CONFLICT (district_code) DO UPDATE SET
    census_2011_total = EXCLUDED.census_2011_total,
    census_2011_rural = EXCLUDED.census_2011_rural,
    census_2011_urban = EXCLUDED.census_2011_urban,
    area_sqkm = EXCLUDED.area_sqkm,
    projected_2022_total = EXCLUDED.projected_2022_total,
    projected_2022_rural = EXCLUDED.projected_2022_rural,
    projected_2023_total = EXCLUDED.projected_2023_total,
    projected_2023_rural = EXCLUDED.projected_2023_rural,
    projected_2024_total = EXCLUDED.projected_2024_total,
    projected_2024_rural = EXCLUDED.projected_2024_rural,
    annual_growth_rate_total = EXCLUDED.annual_growth_rate_total,
    annual_growth_rate_rural = EXCLUDED.annual_growth_rate_rural,
    projection_method = EXCLUDED.projection_method,
    last_projected_at = NOW();

-- Step 3: Log projection assumptions
INSERT INTO analytic.data_quality_log (table_name, check_name, check_result, details)
SELECT
    'census_population',
    'projection_assumptions',
    'INFO',
    jsonb_build_object(
        'method', 'exponential_state_rate',
        'base_year', 2011,
        'projection_years', ARRAY[2022, 2023, 2024],
        'growth_rate_source', 'Census 2001-2011 state-level',
        'note', 'Assumes constant exponential growth; may overestimate for states with declining fertility'
    );