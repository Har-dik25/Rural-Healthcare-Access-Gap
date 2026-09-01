-- ============================================================
-- ANALYTICS: What-If Scenarios
-- ============================================================
-- Run order: 4 (after AGI + classification)
-- Purpose: Compute interventions needed to move districts to better tiers
-- ============================================================

-- Step 1: Define AGI threshold for each tier (from national percentiles)
CREATE TEMP TABLE tmp_tier_thresholds AS
SELECT
    'Critical' AS tier,
    PERCENTILE_CONT(0.80) WITHIN GROUP (ORDER BY access_gap_index) AS agi_threshold
FROM analytic.access_gap_index
UNION ALL
SELECT 'Serious', PERCENTILE_CONT(0.60) WITHIN GROUP (ORDER BY access_gap_index) FROM analytic.access_gap_index
UNION ALL
SELECT 'Moderate', PERCENTILE_CONT(0.40) WITHIN GROUP (ORDER BY access_gap_index) FROM analytic.access_gap_index
UNION ALL
SELECT 'Adequate', 0 FROM analytic.access_gap_index;

-- Step 2: Estimate marginal impact of adding 1 doctor or 1 PHC
-- This uses a simplified elasticity model - should be calibrated
-- For now, use configured values from config.yaml
CREATE TEMP TABLE tmp_marginal_impact AS
SELECT
    0.5 AS doctor_marginal_impact,   -- AGI points reduced per doctor added
    2.0 AS phc_marginal_impact;      -- AGI points reduced per PHC added

-- Step 3: Compute what-if scenarios for each district
INSERT INTO analytic.what_if_scenarios (
    district_code,
    current_agi,
    current_tier,
    target_tier,
    target_agi_threshold,
    doctors_needed,
    doctor_cost_estimate_lakhs,
    phcs_needed,
    phc_cost_estimate_lakhs,
    combined_doctors,
    combined_phcs,
    combined_cost_lakhs,
    doctor_weight_per_unit,
    phc_weight_per_unit,
    assumption_notes
)
SELECT
    agi.district_code,
    agi.access_gap_index AS current_agi,
    agi.agi_tier AS current_tier,
    tt.tier AS target_tier,
    tt.agi_threshold AS target_agi_threshold,
    
    -- Doctors only
    GREATEST(0, CEIL((agi.access_gap_index - tt.agi_threshold) / mi.doctor_marginal_impact)) AS doctors_needed,
    GREATEST(0, CEIL((agi.access_gap_index - tt.agi_threshold) / mi.doctor_marginal_impact)) * 10.0 AS doctor_cost_estimate_lakhs,
    
    -- PHCs only
    GREATEST(0, CEIL((agi.access_gap_index - tt.agi_threshold) / mi.phc_marginal_impact)) AS phcs_needed,
    GREATEST(0, CEIL((agi.access_gap_index - tt.agi_threshold) / mi.phc_marginal_impact)) * 50.0 AS phc_cost_estimate_lakhs,
    
    -- Combined (Pareto: try to minimize cost)
    -- Simple heuristic: use PHCs for infra-heavy gaps, doctors for staffing-heavy
    CASE 
        WHEN agi.infra_gap_index > agi.staffing_gap_index 
        THEN GREATEST(0, CEIL((agi.access_gap_index - tt.agi_threshold) / (mi.doctor_marginal_impact + mi.phc_marginal_impact)))
        ELSE GREATEST(0, CEIL((agi.access_gap_index - tt.agi_threshold) / mi.doctor_marginal_impact))
    END AS combined_doctors,
    CASE 
        WHEN agi.infra_gap_index > agi.staffing_gap_index 
        THEN GREATEST(0, CEIL((agi.access_gap_index - tt.agi_threshold) / (mi.doctor_marginal_impact + mi.phc_marginal_impact)))
        ELSE 0
    END AS combined_phcs,
    (
        CASE 
            WHEN agi.infra_gap_index > agi.staffing_gap_index 
            THEN GREATEST(0, CEIL((agi.access_gap_index - tt.agi_threshold) / (mi.doctor_marginal_impact + mi.phc_marginal_impact))) * 10.0 +
                 GREATEST(0, CEIL((agi.access_gap_index - tt.agi_threshold) / (mi.doctor_marginal_impact + mi.phc_marginal_impact))) * 50.0
            ELSE GREATEST(0, CEIL((agi.access_gap_index - tt.agi_threshold) / mi.doctor_marginal_impact)) * 10.0
        END
    ) AS combined_cost_lakhs,
    
    mi.doctor_marginal_impact,
    mi.phc_marginal_impact,
    'Marginal impacts from config.yaml; assumes linear response; combined heuristic favors PHCs for infra-heavy gaps' AS assumption_notes

FROM analytic.access_gap_index agi
CROSS JOIN tmp_tier_thresholds tt
CROSS JOIN tmp_marginal_impact mi
WHERE agi.access_gap_index > tt.agi_threshold  -- Only for districts above target threshold
  AND tt.tier IN ('Serious', 'Moderate', 'Adequate')
  AND agi.agi_tier IN ('Critical', 'Serious')  -- Only compute for problematic districts
ON CONFLICT (district_code, target_tier) DO UPDATE SET
    current_agi = EXCLUDED.current_agi,
    current_tier = EXCLUDED.current_tier,
    target_agi_threshold = EXCLUDED.target_agi_threshold,
    doctors_needed = EXCLUDED.doctors_needed,
    doctor_cost_estimate_lakhs = EXCLUDED.doctor_cost_estimate_lakhs,
    phcs_needed = EXCLUDED.phcs_needed,
    phc_cost_estimate_lakhs = EXCLUDED.phc_cost_estimate_lakhs,
    combined_doctors = EXCLUDED.combined_doctors,
    combined_phcs = EXCLUDED.combined_phcs,
    combined_cost_lakhs = EXCLUDED.combined_cost_lakhs,
    doctor_weight_per_unit = EXCLUDED.doctor_weight_per_unit,
    phc_weight_per_unit = EXCLUDED.phc_weight_per_unit,
    assumption_notes = EXCLUDED.assumption_notes,
    computed_at = NOW();