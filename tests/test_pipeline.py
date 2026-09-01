import pytest
from sqlalchemy import text

class TestPipelineCompleteness:
    """Test full pipeline data integrity across layers"""

    def test_district_registry_has_data(self, conn):
        count = conn.execute(text("SELECT COUNT(*) FROM clean_district_registry")).scalar()
        assert count > 50, f"Expected >50 districts, found {count}"

    def test_centroid_completeness(self, conn):
        missing = conn.execute(text("""
            SELECT COUNT(*) FROM clean_district_registry
            WHERE centroid_lat IS NULL OR centroid_lon IS NULL
        """)).scalar()
        assert missing == 0, f"Found {missing} districts with missing centroids"

    def test_rhs_district_has_data(self, conn):
        count = conn.execute(text("SELECT COUNT(*) FROM clean_rhs_district")).scalar()
        assert count > 50, f"Expected >50 RHS districts, found {count}"

    def test_doctor_gap_computation(self, conn):
        result = conn.execute(text("""
            SELECT district_code, sanctioned_doctors, in_position_doctors,
                   sanctioned_doctors - in_position_doctors AS computed_vacancy,
                   doctor_vacancy
            FROM clean_rhs_district
            LIMIT 10
        """)).fetchall()
        for row in result:
            assert row[3] == row[4], f"Vacancy mismatch: {row[3]} vs {row[4]}"

    def test_views_accessible(self, conn):
        views = [
            "v_district_summary",
            "v_state_summary",
            "v_top_districts",
            "v_what_if_summary",
            "v_component_breakdown",
            "v_infra_vs_staffing",
            "v_pilot_subcentre_summary"
        ]
        for v in views:
            cnt = conn.execute(text(f"SELECT COUNT(*) FROM {v}")).scalar()
            assert cnt > 0, f"View {v} returned 0 rows"