#!/usr/bin/env python
"""
Pure SQL Statistical Correlation Analysis Engine
================================================
Computes exact Pearson correlation matrices for AGI components and NFHS-5
empirical health outcomes directly within SQLite using analytical SQL formulations.
"""
import sqlite3
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = PROJECT_ROOT / "data" / "rhagm.db"


def run_pure_sql_correlations():
    print("=" * 70)
    print("📐 EXECUTING PURE SQL STATISTICAL CORRELATION ENGINE (SQLite Pushdown)")
    print("=" * 70)

    if not DB_PATH.exists():
        print("Database not found. Running master SQL pipeline...")
        from scripts.computation.build_sql_pipeline import PROJECT_ROOT
        import subprocess
        subprocess.run(["python", "scripts/computation/build_sql_pipeline.py"], check=True)

    conn = sqlite3.connect(str(DB_PATH))

    # 1. Query Component Correlations from Pure SQL View
    print("\n1. Component Cross-Correlation Matrix (Pure SQL):")
    df_comp_corr = pd.read_sql_query("SELECT * FROM v_component_correlations", conn)
    print(df_comp_corr.to_string(index=False))

    # 2. Query NFHS-5 Health Outcome Correlations from Pure SQL View
    print("\n2. NFHS-5 Empirical Clinical Outcome Correlations (Pure SQL):")
    df_nfhs_corr = pd.read_sql_query("SELECT * FROM v_nfhs_correlations", conn)
    print(df_nfhs_corr.to_string(index=False))

    conn.close()
    print("\n" + "=" * 70)
    print("✓ Pure SQL statistical correlation analysis completed successfully.")
    print("=" * 70)


if __name__ == "__main__":
    run_pure_sql_correlations()