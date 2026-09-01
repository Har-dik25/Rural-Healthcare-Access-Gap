-- ============================================================
-- ANALYTICS: Classify Districts (Infra vs Staffing)
-- ============================================================
-- Run order: 3 (after AGI)
-- Purpose: Detailed classification for actionable insights
-- ============================================================

-- This is already computed in 02_compute_agi.sql (problem_type column)
-- This script adds correlation analysis and validation

-- Correlation analysis between components
INSERT INTO analytic.component_correlations (component_x, component_y, spearman_rho, p_value, n_districts)
SELECT
    c1.component AS component_x,
    c2.component AS component_y,
    ROUND(corr.spearman_rho::numeric, 4),
    ROUND(corr.p_value::numeric, 6),
    corr.n
FROM (
    VALUES
        ('doctor_gap_score', 'phc_density_score'),
        ('doctor_gap_score', 'travel_time_score'),
        ('doctor_gap_score', 'vacancy_score'),
        ('doctor_gap_score', 'facility_quality_score'),
        ('phc_density_score', 'travel_time_score'),
        ('phc_density_score', 'vacancy_score'),
        ('phc_density_score', 'facility_quality_score'),
        ('travel_time_score', 'vacancy_score'),
        ('travel_time_score', 'facility_quality_score'),
        ('vacancy_score', 'facility_quality_score'),
        ('infra_gap_index', 'staffing_gap_index')
) AS pairs(c1, c2)
CROSS JOIN LATERAL (
    SELECT
        spearman_rho,
        p_value,
        COUNT(*) AS n
    FROM (
        SELECT
            dc1.doctor_gap_score,
            dc1.phc_density_score,
            dc1.travel_time_score,
            dc1.vacancy_score,
            dc1.facility_quality_score,
            agi.infra_gap_index,
            agi.staffing_gap_index
        FROM analytic.district_components dc1
        JOIN analytic.access_gap_index agi ON agi.district_code = dc1.district_code
    ) d
    CROSS JOIN LATERAL (
        -- Simplified Spearman using rank correlation
        SELECT
            CORR(rank_x, rank_y) AS spearman_rho,
            -- Approximate p-value (would use scipy in Python for exact)
            2 * (1 - PHI(ABS(CORR(rank_x, rank_y)) * SQRT(COUNT(*) - 2) / SQRT(1 - CORR(rank_x, rank_y)^2))) AS p_value
        FROM (
            SELECT
                RANK() OVER (ORDER BY 
                    CASE c1.component
                        WHEN 'doctor_gap_score' THEN doctor_gap_score
                        WHEN 'phc_density_score' THEN phc_density_score
                        WHEN 'travel_time_score' THEN travel_time_score
                        WHEN 'vacancy_score' THEN vacancy_score
                        WHEN 'facility_quality_score' THEN facility_quality_score
                        WHEN 'infra_gap_index' THEN infra_gap_index
                        WHEN 'staffing_gap_index' THEN staffing_gap_index
                    END
                ) AS rank_x,
                RANK() OVER (ORDER BY 
                    CASE c2.component
                        WHEN 'doctor_gap_score' THEN doctor_gap_score
                        WHEN 'phc_density_score' THEN phc_density_score
                        WHEN 'travel_time_score' THEN travel_time_score
                        WHEN 'vacancy_score' THEN vacancy_score
                        WHEN 'facility_quality_score' THEN facility_quality_score
                        WHEN 'infra_gap_index' THEN infra_gap_index
                        WHEN 'staffing_gap_index' THEN staffing_gap_index
                    END
                ) AS rank_y
            FROM analytic.district_components dc2
            JOIN analytic.access_gap_index agi2 ON agi2.district_code = dc2.district_code
        ) ranks
    ) corr
) corr
ON CONFLICT (component_x, component_y) DO UPDATE SET
    spearman_rho = EXCLUDED.spearman_rho,
    p_value = EXCLUDED.p_value,
    n_districts = EXCLUDED.n_districts,
    computed_at = NOW();

-- Validation: Check tier distribution
INSERT INTO analytic.data_quality_log (table_name, check_name, check_result, details)
SELECT
    'access_gap_index',
    'tier_distribution',
    'INFO',
    jsonb_build_object(
        'Critical', COUNT(*) FILTER (WHERE agi_tier = 'Critical'),
        'Serious', COUNT(*) FILTER (WHERE agi_tier = 'Serious'),
        'Moderate', COUNT(*) FILTER (WHERE agi_tier = 'Moderate'),
        'Adequate', COUNT(*) FILTER (WHERE agi_tier = 'Adequate'),
        'infra_critical', COUNT(*) FILTER (WHERE problem_type = 'infra_critical'),
        'staffing_critical', COUNT(*) FILTER (WHERE problem_type = 'staffing_critical'),
        'dual_critical', COUNT(*) FILTER (WHERE problem_type = 'dual_critical'),
        'adequate', COUNT(*) FILTER (WHERE problem_type = 'adequate')
    )
FROM analytic.access_gap_index;