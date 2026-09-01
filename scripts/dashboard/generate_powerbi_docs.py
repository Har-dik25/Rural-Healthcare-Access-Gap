#!/usr/bin/env python
"""
Generate Power BI Data Model Documentation
Exports schema, relationships, and DAX measure definitions for Power BI import.
"""
import os
import yaml
import logging
from pathlib import Path
from sqlalchemy import create_engine, text, inspect

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

with open("config.yaml") as f:
    CONFIG = yaml.safe_load(f)

DB_URL = f"postgresql://{CONFIG['database']['user']}:{CONFIG['database']['password']}@{CONFIG['database']['host']}:{CONFIG['database']['port']}/{CONFIG['database']['name']}"
engine = create_engine(DB_URL)

OUTPUT_DIR = Path("powerbi")
OUTPUT_DIR.mkdir(exist_ok=True)


def get_table_schema(table_name: str, schema: str = "dashboard") -> dict:
    """Get column info for a table"""
    inspector = inspect(engine)
    columns = inspector.get_columns(table_name, schema=schema)

    cols = []
    for col in columns:
        cols.append({
            "name": col["name"],
            "type": str(col["type"]),
            "nullable": col.get("nullable", True),
            "default": col.get("default"),
            "primary_key": col.get("primary_key", False)
        })

    return {
        "schema": schema,
        "table": table_name,
        "columns": cols
    }


def get_foreign_keys(table_name: str, schema: str = "dashboard") -> list:
    """Get foreign key relationships"""
    inspector = inspect(engine)
    fks = inspector.get_foreign_keys(table_name, schema=schema)
    return fks


def generate_table_docs() -> str:
    """Generate markdown documentation for all dashboard views"""
    views = [
        "v_district_summary",
        "v_state_summary",
        "v_top_districts",
        "v_what_if_summary",
        "v_component_breakdown",
        "v_infra_vs_staffing",
        "v_data_quality"
    ]

    docs = ["# Power BI Data Model Documentation\n"]
    docs.append(f"*Generated for Rural Healthcare Access Gap Mapper*\n")
    docs.append(f"*Source: PostgreSQL/PostGIS database*\n")
    docs.append(f"*Connection: DirectQuery mode recommended*\n\n")

    for view in views:
        try:
            schema = get_table_schema(view, "dashboard")
            docs.append(f"## {view}\n")
            docs.append(f"**Schema:** `dashboard`  \n")
            docs.append(f"**Type:** View  \n\n")

            docs.append("### Columns\n")
            docs.append("| Column | Type | Nullable | Primary Key |\n")
            docs.append("|--------|------|----------|-------------|\n")
            for col in schema["columns"]:
                pk = "✓" if col["primary_key"] else ""
                nullable = "Yes" if col["nullable"] else "No"
                docs.append(f"| {col['name']} | {col['type']} | {nullable} | {pk} |\n")
            docs.append("\n")

            # Get sample data
            with engine.connect() as conn:
                result = conn.execute(text(f"SELECT * FROM dashboard.{view} LIMIT 3"))
                rows = result.fetchall()
                if rows:
                    docs.append("### Sample Data (Top 3 Rows)\n")
                    cols = result.keys()
                    docs.append("| " + " | ".join(cols) + " |\n")
                    docs.append("| " + " | ".join(["---"] * len(cols)) + " |\n")
                    for row in rows:
                        vals = [str(v) if v is not None else "NULL" for v in row]
                        docs.append("| " + " | ".join(vals) + " |\n")
                    docs.append("\n")

        except Exception as e:
            logger.warning(f"Could not document {view}: {e}")
            docs.append(f"## {view}\n")
            docs.append(f"*Error loading schema: {e}*\n\n")

    return "".join(docs)


def generate_dax_measures() -> str:
    """Generate recommended DAX measures for Power BI"""
    measures = [
        ("Total Districts", "COUNTROWS('v_district_summary')"),
        ("Districts with AGI", "CALCULATE(COUNTROWS('v_district_summary'), 'v_district_summary'[access_gap_index] <> BLANK())"),
        ("Average AGI", "AVERAGE('v_district_summary'[access_gap_index])"),
        ("Median AGI", "MEDIAN('v_district_summary'[access_gap_index])"),
        ("Critical Districts", "CALCULATE(COUNTROWS('v_district_summary'), 'v_district_summary'[agi_tier] = \"Critical\")"),
        ("Serious Districts", "CALCULATE(COUNTROWS('v_district_summary'), 'v_district_summary'[agi_tier] = \"Serious\")"),
        ("Infra Critical Count", "CALCULATE(COUNTROWS('v_district_summary'), 'v_district_summary'[problem_type] = \"infra_critical\")"),
        ("Staffing Critical Count", "CALCULATE(COUNTROWS('v_district_summary'), 'v_district_summary'[problem_type] = \"staffing_critical\")"),
        ("Dual Critical Count", "CALCULATE(COUNTROWS('v_district_summary'), 'v_district_summary'[problem_type] = \"dual_critical\")"),
        ("Total Rural Population", "SUM('v_district_summary'[population_2024_rural])"),
        ("Avg Travel Time (min)", "AVERAGE('v_district_summary'[travel_time_minutes])"),
        ("Doctors Needed (to Moderate)", "SUM('v_what_if_summary'[doctors_to_moderate])"),
        ("PHCs Needed (to Moderate)", "SUM('v_what_if_summary'[phcs_to_moderate])"),
        ("Cost to Moderate (Lakhs)", "SUM('v_what_if_summary'[cost_to_moderate_lakhs])"),
    ]

    docs = ["# Recommended DAX Measures for Power BI\n\n"]
    docs.append("Create these measures in the Power BI model:\n\n")
    docs.append("| Measure Name | DAX Formula |\n")
    docs.append("|--------------|-------------|\n")
    for name, formula in measures:
        docs.append(f"| {name} | `{formula}` |\n")
    docs.append("\n")

    return "".join(measures)


def generate_page_layouts() -> str:
    """Generate recommended Power BI page layouts"""
    docs = ["# Recommended Power BI Page Layouts\n\n"]

    pages = [
        {
            "name": "1. National Overview",
            "visuals": [
                "Card: Total Districts, Districts with AGI, Avg AGI, Critical Count",
                "Choropleth Map: District AGI (using v_district_summary with lat/lon)",
                "Bar Chart: State Avg AGI (v_state_summary)",
                "Donut: AGI Tier Distribution",
                "Donut: Problem Type Distribution"
            ]
        },
        {
            "name": "2. Top Districts Detail",
            "visuals": [
                "Table: Top 20 Districts by AGI (v_top_districts)",
                "Stacked Bar: Component Breakdown (v_component_breakdown)",
                "Scatter: Infra vs Staffing Gap (v_infra_vs_staffing)",
                "What-If Summary: Doctors/PHCs needed for critical districts"
            ]
        },
        {
            "name": "3. State Drill-Down",
            "visuals": [
                "Slicer: State Name",
                "Bar Chart: Districts in State by AGI",
                "Stacked Bar: Component breakdown for selected state",
                "Table: What-if scenarios for state districts"
            ]
        },
        {
            "name": "4. What-If Analysis",
            "visuals": [
                "Slicer: District",
                "Cards: Current AGI, Current Tier, Problem Type",
                "Table: Intervention scenarios (doctors/PHCs/cost for each target tier)",
                "Bar Chart: Top 20 - Doctors vs PHCs needed to reach Serious tier"
            ]
        },
        {
            "name": "5. Data Quality",
            "visuals": [
                "Table: v_data_quality",
                "Card: District match confidence < 85%",
                "Card: Travel time fallback rate",
                "Card: PHC geocoding rate"
            ]
        }
    ]

    for page in pages:
        docs.append(f"## {page['name']}\n")
        for visual in page["visuals"]:
            docs.append(f"- {visual}\n")
        docs.append("\n")

    return "".join(docs)


def generate_connection_info() -> str:
    """Generate connection information"""
    return f"""# Power BI Connection Information

## Database Connection
- **Server**: localhost
- **Port**: 5432
- **Database**: rhagm
- **Username**: rhagm_user
- **Password**: (from .env file)
- **Mode**: DirectQuery (recommended) or Import

## Required Tables/Views (in `dashboard` schema)
1. `v_district_summary` - Main fact table
2. `v_state_summary` - State aggregates
3. `v_top_districts` - Pre-filtered top districts
4. `v_what_if_summary` - What-if scenarios
5. `v_component_breakdown` - Component stacked bars
6. `v_infra_vs_staffing` - Quadrant scatter data
7. `v_data_quality` - Quality metrics

## Relationships (if using Import mode)
- `v_district_summary` (district_code) 1:* `v_what_if_summary` (district_code)
- `v_district_summary` (district_code) 1:* `v_component_breakdown` (district_code)
- `v_district_summary` (district_code) 1:* `v_infra_vs_staffing` (district_code)
- `v_district_summary` (state_name) 1:* `v_state_summary` (state_name)

## Performance Tips
- Use DirectQuery for live data
- If using Import, enable incremental refresh on `v_district_summary`
- Index on `district_code` and `state_name` already exists in PostgreSQL
- For choropleth, use `centroid_lat`/`centroid_lon` with Shape Map visual
"""


def main():
    """Generate all Power BI documentation"""
    logger.info("Generating Power BI documentation...")

    # Table documentation
    table_docs = generate_table_docs()
    (OUTPUT_DIR / "data_model.md").write_text(table_docs)
    logger.info(f"Written: {OUTPUT_DIR}/data_model.md")

    # DAX measures
    dax_docs = generate_dax_measures()
    (OUTPUT_DIR / "dax_measures.md").write_text(dax_docs)
    logger.info(f"Written: {OUTPUT_DIR}/dax_measures.md")

    # Page layouts
    layout_docs = generate_page_layouts()
    (OUTPUT_DIR / "page_layouts.md").write_text(layout_docs)
    logger.info(f"Written: {OUTPUT_DIR}/page_layouts.md")

    # Connection info
    conn_docs = generate_connection_info()
    (OUTPUT_DIR / "connection_info.md").write_text(conn_docs)
    logger.info(f"Written: {OUTPUT_DIR}/connection_info.md")

    # Combined master doc
    master = f"""# Power BI Implementation Guide

{generate_connection_info()}

---

{table_docs}

---

{dax_docs}

---

{layout_docs}
"""
    (OUTPUT_DIR / "powerbi_implementation_guide.md").write_text(master)
    logger.info(f"Written: {OUTPUT_DIR}/powerbi_implementation_guide.md")

    logger.info("Power BI documentation generation complete!")


if __name__ == "__main__":
    main()