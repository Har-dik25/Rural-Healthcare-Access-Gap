#!/usr/bin/env python
"""
Correlation Analysis Script
Computes exact Spearman rank correlations between AGI components using scipy.stats.
"""
import os
import yaml
import logging
import json
from pathlib import Path
from typing import List, Tuple
import pandas as pd
import numpy as np
from scipy import stats
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

with open("config.yaml") as f:
    CONFIG = yaml.safe_load(f)

DB_URL = f"postgresql://{CONFIG['database']['user']}:{CONFIG['database']['password']}@{CONFIG['database']['host']}:{CONFIG['database']['port']}/{CONFIG['database']['name']}"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)


# Component pairs to analyze
CORRELATION_PAIRS = [
    ("doctor_gap_score", "phc_density_score"),
    ("doctor_gap_score", "travel_time_score"),
    ("doctor_gap_score", "vacancy_score"),
    ("doctor_gap_score", "facility_quality_score"),
    ("phc_density_score", "travel_time_score"),
    ("phc_density_score", "vacancy_score"),
    ("phc_density_score", "facility_quality_score"),
    ("travel_time_score", "vacancy_score"),
    ("travel_time_score", "facility_quality_score"),
    ("vacancy_score", "facility_quality_score"),
    ("infra_gap_index", "staffing_gap_index"),
]


def load_component_data() -> pd.DataFrame:
    """Load component scores and sub-indices from database"""
    query = """
        SELECT
            dc.district_code,
            dc.doctor_gap_score,
            dc.phc_density_score,
            dc.travel_time_score,
            dc.vacancy_score,
            dc.facility_quality_score,
            agi.infra_gap_index,
            agi.staffing_gap_index
        FROM analytic.district_components dc
        JOIN analytic.access_gap_index agi ON agi.district_code = dc.district_code
        WHERE dc.doctor_gap_score IS NOT NULL
          AND dc.phc_density_score IS NOT NULL
          AND dc.travel_time_score IS NOT NULL
          AND dc.vacancy_score IS NOT NULL
          AND dc.facility_quality_score IS NOT NULL
          AND agi.infra_gap_index IS NOT NULL
          AND agi.staffing_gap_index IS NOT NULL
    """
    return pd.read_sql(query, engine)


def compute_spearman(df: pd.DataFrame, col_x: str, col_y: str) -> dict:
    """Compute Spearman correlation with exact p-value"""
    x = df[col_x].values
    y = df[col_y].values

    # Remove any NaN values
    mask = ~(np.isnan(x) | np.isnan(y))
    x_clean = x[mask]
    y_clean = y[mask]

    if len(x_clean) < 3:
        return {
            "spearman_rho": None,
            "p_value": None,
            "n": len(x_clean),
            "error": "Insufficient data"
        }

    rho, p_value = stats.spearmanr(x_clean, y_clean)

    return {
        "spearman_rho": float(rho) if not np.isnan(rho) else None,
        "p_value": float(p_value) if not np.isnan(p_value) else None,
        "n": int(len(x_clean)),
        "error": None
    }


def save_correlations(results: List[dict]):
    """Save correlation results to database"""
    session = Session()

    try:
        for result in results:
            if result["error"]:
                logger.warning(f"Skipping {result['component_x']} vs {result['component_y']}: {result['error']}")
                continue

            sql = text("""
                INSERT INTO analytic.component_correlations
                (component_x, component_y, spearman_rho, p_value, n_districts)
                VALUES (:component_x, :component_y, :spearman_rho, :p_value, :n_districts)
                ON CONFLICT (component_x, component_y) DO UPDATE SET
                    spearman_rho = EXCLUDED.spearman_rho,
                    p_value = EXCLUDED.p_value,
                    n_districts = EXCLUDED.n_districts,
                    computed_at = NOW()
            """)
            session.execute(sql, {
                "component_x": result["component_x"],
                "component_y": result["component_y"],
                "spearman_rho": result["spearman_rho"],
                "p_value": result["p_value"],
                "n_districts": result["n"]
            })

        session.commit()
        logger.info(f"Saved {len(results)} correlation results to database")

    except Exception as e:
        session.rollback()
        logger.error(f"Failed to save correlations: {e}")
        raise
    finally:
        session.close()


def log_data_quality(results: List[dict]):
    """Log correlation computation status to data quality log"""
    session = Session()

    try:
        successful = [r for r in results if not r["error"]]
        failed = [r for r in results if r["error"]]

        details = {
            "total_pairs": len(results),
            "successful": len(successful),
            "failed": len(failed),
            "method": "scipy.stats.spearmanr",
            "pairs": [
                {
                    "x": r["component_x"],
                    "y": r["component_y"],
                    "rho": r["spearman_rho"],
                    "p_value": r["p_value"],
                    "n": r["n"],
                    "status": "success" if not r["error"] else "failed"
                }
                for r in results
            ]
        }

        sql = text("""
            INSERT INTO analytic.data_quality_log (table_name, check_name, check_result, details)
            VALUES ('component_correlations', 'spearman_correlation_computation',
                    :check_result, :details)
        """)
        session.execute(sql, {
            "check_result": "PASS" if not failed else "WARN",
            "details": json.dumps(details, default=str)
        })
        session.commit()
        logger.info("Logged correlation computation to data quality log")

    except Exception as e:
        session.rollback()
        logger.error(f"Failed to log data quality: {e}")
        raise
    finally:
        session.close()


def main():
    """Main correlation computation pipeline"""
    logger.info("Starting Spearman correlation computation...")

    # Load data
    logger.info("Loading component data from database...")
    df = load_component_data()
    logger.info(f"Loaded {len(df)} districts with complete component data")

    if len(df) == 0:
        logger.error("No data found. Run pipeline first: make pipeline")
        return

    # Compute correlations
    logger.info(f"Computing {len(CORRELATION_PAIRS)} correlation pairs...")
    results = []

    for col_x, col_y in CORRELATION_PAIRS:
        logger.info(f"  {col_x} vs {col_y}...")
        corr_result = compute_spearman(df, col_x, col_y)
        corr_result["component_x"] = col_x
        corr_result["component_y"] = col_y
        results.append(corr_result)

        if corr_result["error"]:
            logger.warning(f"    Failed: {corr_result['error']}")
        else:
            logger.info(f"    rho={corr_result['spearman_rho']:.4f}, p={corr_result['p_value']:.6f}, n={corr_result['n']}")

    # Save to database
    save_correlations(results)

    # Log to data quality
    log_data_quality(results)

    # Print summary
    logger.info("\n=== Correlation Summary ===")
    for r in results:
        if not r["error"]:
            sig = "***" if r["p_value"] < 0.001 else "**" if r["p_value"] < 0.01 else "*" if r["p_value"] < 0.05 else ""
            logger.info(f"  {r['component_x']} <-> {r['component_y']}: rho={r['spearman_rho']:.4f} {sig} (n={r['n']})")

    logger.info("Correlation computation complete!")


if __name__ == "__main__":
    main()