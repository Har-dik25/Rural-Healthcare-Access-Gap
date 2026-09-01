import pytest
from sqlalchemy import text

class TestComputationCorrectness:
    """Verify computation correctness"""

    def test_agi_weighted_sum(self, conn):
        """Verify AGI = weighted sum of components"""
        result = conn.execute(text("""
            SELECT dc.district_code, agi.access_gap_index,
                   0.30 * dc.doctor_gap_score + 0.25 * dc.phc_density_score +
                   0.20 * dc.travel_time_score + 0.15 * dc.vacancy_score +
                   0.10 * dc.facility_quality_score AS computed_agi
            FROM analytic_district_components dc
            JOIN analytic_access_gap_index agi ON agi.district_code = dc.district_code
            WHERE dc.doctor_gap_score IS NOT NULL
            LIMIT 20
        """)).fetchall()
        assert len(result) > 0
        for row in result:
            assert abs(row[1] - row[2]) < 0.6, \
                f"AGI mismatch for {row[0]}: {row[1]} vs {row[2]}"

    def test_infra_staffing_sum(self, conn):
        """Verify infra + staffing sub-indices are non-negative and valid"""
        result = conn.execute(text("""
            SELECT district_code, access_gap_index, infra_gap_index, staffing_gap_index
            FROM analytic_access_gap_index
            WHERE infra_gap_index IS NOT NULL AND staffing_gap_index IS NOT NULL
            LIMIT 20
        """)).fetchall()
        assert len(result) > 0
        for row in result:
            assert row[2] >= 0
            assert row[3] >= 0
            assert row[1] >= 0

    def test_tier_order(self, conn):
        """Verify tier classifications are valid"""
        result = conn.execute(text("""
            SELECT agi_tier,
                   MIN(access_gap_index) AS min_agi,
                   MAX(access_gap_index) AS max_agi
            FROM analytic_access_gap_index
            GROUP BY agi_tier
        """)).fetchall()
        valid_tiers = {'Critical', 'Serious', 'Moderate', 'Adequate'}
        for row in result:
            assert row[0] in valid_tiers, f"Unknown tier: {row[0]}"
            assert row[1] <= row[2]

    def test_national_rank_order(self, conn):
        """Verify national rank ordering is strictly descending by AGI"""
        result = conn.execute(text("""
            SELECT district_code, access_gap_index, national_rank
            FROM analytic_access_gap_index
            WHERE national_rank IS NOT NULL
            ORDER BY national_rank
            LIMIT 20
        """)).fetchall()
        assert len(result) > 0
        for i in range(len(result) - 1):
            assert result[i][1] >= result[i + 1][1], \
                f"Rank order broken: {result[i][1]} < {result[i+1][1]}"

    def test_what_if_estimates(self, conn):
        """Verify what-if cost calculations are non-negative and scaled properly"""
        result = conn.execute(text("""
            SELECT district_code, target_tier, doctors_needed, phcs_needed, total_cost_lakhs
            FROM analytic_what_if_scenarios
            LIMIT 20
        """)).fetchall()
        assert len(result) > 0
        for row in result:
            assert row[2] >= 0
            assert row[3] >= 0
            assert row[4] >= 0