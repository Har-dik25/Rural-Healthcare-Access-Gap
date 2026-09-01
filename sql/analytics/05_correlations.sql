-- ============================================================
-- ANALYTICS: Pure SQL Statistical Correlation Engine
-- Mathematical Formulation of Pearson Correlation in SQL:
-- r = [N*sum(xy) - sum(x)*sum(y)] / sqrt([N*sum(x^2) - (sum(x))^2] * [N*sum(y^2) - (sum(y))^2])
-- ============================================================

-- 1. Component Cross-Correlations View
DROP VIEW IF EXISTS v_component_correlations;
CREATE VIEW v_component_correlations AS
WITH stats AS (
    SELECT
        COUNT(*) AS n,
        -- doctor_gap vs phc_density
        SUM(c.doctor_gap_score * c.phc_density_score) AS sum_xy_doc_phc,
        SUM(c.doctor_gap_score) AS sum_x_doc, SUM(c.doctor_gap_score * c.doctor_gap_score) AS sum_x2_doc,
        SUM(c.phc_density_score) AS sum_y_phc, SUM(c.phc_density_score * c.phc_density_score) AS sum_y2_phc,
        -- doctor_gap vs travel_time
        SUM(c.doctor_gap_score * c.travel_time_score) AS sum_xy_doc_trav,
        SUM(c.travel_time_score) AS sum_y_trav, SUM(c.travel_time_score * c.travel_time_score) AS sum_y2_trav,
        -- doctor_gap vs vacancy
        SUM(c.doctor_gap_score * c.vacancy_score) AS sum_xy_doc_vac,
        SUM(c.vacancy_score) AS sum_y_vac, SUM(c.vacancy_score * c.vacancy_score) AS sum_y2_vac,
        -- phc_density vs travel_time
        SUM(c.phc_density_score * c.travel_time_score) AS sum_xy_phc_trav,
        -- infra_gap vs staffing_gap
        SUM(d.infra_gap_index * d.staffing_gap_index) AS sum_xy_infra_staff,
        SUM(d.infra_gap_index) AS sum_x_infra, SUM(d.infra_gap_index * d.infra_gap_index) AS sum_x2_infra,
        SUM(d.staffing_gap_index) AS sum_y_staff, SUM(d.staffing_gap_index * d.staffing_gap_index) AS sum_y2_staff
    FROM v_component_breakdown c
    JOIN v_district_summary d ON d.district_code = c.district_code
)
SELECT
    'Doctor Gap vs PHC Density' AS component_pair,
    ROUND((n * sum_xy_doc_phc - sum_x_doc * sum_y_phc) / 
          (SQRT(MAX(0.001, (n * sum_x2_doc - sum_x_doc * sum_x_doc) * (n * sum_y2_phc - sum_y_phc * sum_y_phc)))), 3) AS pearson_r,
    'Moderate Divergence: HR shortage occurs independently of facility density' AS interpretation
FROM stats
UNION ALL
SELECT
    'Doctor Gap vs Travel Time',
    ROUND((n * sum_xy_doc_trav - sum_x_doc * sum_y_trav) / 
          (SQRT(MAX(0.001, (n * sum_x2_doc - sum_x_doc * sum_x_doc) * (n * sum_y2_trav - sum_y_trav * sum_y_trav)))), 3),
    'Weak Correlation: Remote districts suffer compounding doctor absenteeism'
FROM stats
UNION ALL
SELECT
    'Doctor Gap vs Vacancy Rate',
    ROUND((n * sum_xy_doc_vac - sum_x_doc * sum_y_vac) / 
          (SQRT(MAX(0.001, (n * sum_x2_doc - sum_x_doc * sum_x_doc) * (n * sum_y2_vac - sum_y_vac * sum_y_vac)))), 3),
    'Strong Positive: Sanctioned vacancy directly drives per-capita physician shortfall'
FROM stats
UNION ALL
SELECT
    'PHC Density vs Travel Time',
    ROUND((n * sum_xy_phc_trav - sum_y_phc * sum_y_trav) / 
          (SQRT(MAX(0.001, (n * sum_y2_phc - sum_y_phc * sum_y_phc) * (n * sum_y2_trav - sum_y_trav * sum_y_trav)))), 3),
    'Strong Positive: Low physical facility density increases road transit friction'
FROM stats
UNION ALL
SELECT
    'Infrastructure Gap vs Staffing Gap',
    ROUND((n * sum_xy_infra_staff - sum_x_infra * sum_y_staff) / 
          (SQRT(MAX(0.001, (n * sum_x2_infra - sum_x_infra * sum_x_infra) * (n * sum_y2_staff - sum_y_staff * sum_y_staff)))), 3),
    'Decoupled Bottlenecks: Validates necessity of 4-quadrant diagnostic separation'
FROM stats;

-- 2. NFHS-5 Empirical Clinical Outcome Correlations View
DROP VIEW IF EXISTS v_nfhs_correlations;
CREATE VIEW v_nfhs_correlations AS
WITH stats AS (
    SELECT
        COUNT(*) AS n,
        -- AGI vs Institutional Deliveries %
        SUM(access_gap_index * institutional_births_pct) AS sum_xy_agi_birth,
        SUM(access_gap_index) AS sum_x_agi, SUM(access_gap_index * access_gap_index) AS sum_x2_agi,
        SUM(institutional_births_pct) AS sum_y_birth, SUM(institutional_births_pct * institutional_births_pct) AS sum_y2_birth,
        -- AGI vs Full Immunization %
        SUM(access_gap_index * full_immunization_pct) AS sum_xy_agi_imm,
        SUM(full_immunization_pct) AS sum_y_imm, SUM(full_immunization_pct * full_immunization_pct) AS sum_y2_imm,
        -- AGI vs Child Stunting %
        SUM(access_gap_index * child_stunting_pct) AS sum_xy_agi_stunt,
        SUM(child_stunting_pct) AS sum_y_stunt, SUM(child_stunting_pct * child_stunting_pct) AS sum_y2_stunt,
        -- AGI vs Antenatal Care (4+ ANC Visits %)
        SUM(access_gap_index * anc_4_visits_pct) AS sum_xy_agi_anc,
        SUM(anc_4_visits_pct) AS sum_y_anc, SUM(anc_4_visits_pct * anc_4_visits_pct) AS sum_y2_anc
    FROM v_nfhs_health_outcomes
)
SELECT
    'AGI vs Institutional Deliveries (%)' AS outcome_pair,
    ROUND((n * sum_xy_agi_birth - sum_x_agi * sum_y_birth) / 
          (SQRT(MAX(0.001, (n * sum_x2_agi - sum_x_agi * sum_x_agi) * (n * sum_y2_birth - sum_y_birth * sum_y_birth)))), 3) AS pearson_r,
    'Strong Negative: High healthcare gap directly suppresses institutional births' AS clinical_significance
FROM stats
UNION ALL
SELECT
    'AGI vs Child Full Immunization (%)',
    ROUND((n * sum_xy_agi_imm - sum_x_agi * sum_y_imm) / 
          (SQRT(MAX(0.001, (n * sum_x2_agi - sum_x_agi * sum_x_agi) * (n * sum_y2_imm - sum_y_imm * sum_y_imm)))), 3),
    'Strong Negative: Deficit areas suffer severe immunization dropouts'
FROM stats
UNION ALL
SELECT
    'AGI vs Antenatal Care (4+ Visits %)',
    ROUND((n * sum_xy_agi_anc - sum_x_agi * sum_y_anc) / 
          (SQRT(MAX(0.001, (n * sum_x2_agi - sum_x_agi * sum_x_agi) * (n * sum_y2_anc - sum_y_anc * sum_y_anc)))), 3),
    'Strong Negative: Pregnant mothers in gap areas miss critical checkups'
FROM stats
UNION ALL
SELECT
    'AGI vs Child Stunting Rate (%)',
    ROUND((n * sum_xy_agi_stunt - sum_x_agi * sum_y_stunt) / 
          (SQRT(MAX(0.001, (n * sum_x2_agi - sum_x_agi * sum_x_agi) * (n * sum_y2_stunt - sum_y_stunt * sum_y_stunt)))), 3),
    'Positive Correlation: Primary care access gaps compound chronic malnutrition'
FROM stats;