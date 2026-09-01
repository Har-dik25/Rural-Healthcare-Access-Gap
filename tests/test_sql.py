import pytest
from sqlalchemy import text

class TestSQLQueries:
    """Verify all analytic SQL views and queries operate properly"""

    def test_top_critical_districts_identified(self, conn):
        critical_cnt = conn.execute(text("""
            SELECT COUNT(*) FROM v_district_summary WHERE agi_tier = 'Critical'
        """)).scalar()
        assert critical_cnt > 0, "No critical districts identified"

    def test_dual_critical_districts_identified(self, conn):
        dual_cnt = conn.execute(text("""
            SELECT COUNT(*) FROM v_district_summary WHERE problem_type = 'dual_critical'
        """)).scalar()
        assert dual_cnt > 0, "No dual critical districts identified"

    def test_state_summary_aggregation(self, conn):
        states_cnt = conn.execute(text("""
            SELECT COUNT(*) FROM v_state_summary
        """)).scalar()
        assert states_cnt >= 8, f"Expected at least 8 states, found {states_cnt}"

    def test_pilot_subcentre_drilldown(self, conn):
        sc_cnt = conn.execute(text("""
            SELECT COUNT(*) FROM v_pilot_subcentre_summary
        """)).scalar()
        assert sc_cnt > 0, "Pilot subcentres view returned 0 rows"

    def test_village_micro_access_registry(self, conn):
        v_cnt = conn.execute(text("""
            SELECT COUNT(*) FROM clean_village_registry
        """)).scalar()
        assert v_cnt >= 600000, f"Expected at least 600,000 national villages, found {v_cnt}"

    def test_village_view_joined_with_districts(self, conn):
        v_view_cnt = conn.execute(text("""
            SELECT COUNT(*) FROM v_village_micro_access WHERE district_name IS NOT NULL
        """)).scalar()
        assert v_view_cnt >= 600000, f"Expected valid village view records >= 600,000, found {v_view_cnt}"