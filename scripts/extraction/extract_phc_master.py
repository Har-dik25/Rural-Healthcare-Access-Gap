#!/usr/bin/env python
"""
PHC Master List Extraction
Extracts PHC names and coordinates from RHS appendix or NHM portal.
"""
import os
import yaml
import logging
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

with open("config.yaml") as f:
    CONFIG = yaml.safe_load(f)

DB_URL = f"postgresql://{CONFIG['database']['user']}:{CONFIG['database']['password']}@{CONFIG['database']['host']}:{CONFIG['database']['port']}/{CONFIG['database']['name']}"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

DATA_DIR = Path("data/raw/phc_master")
DATA_DIR.mkdir(parents=True, exist_ok=True)


def download_phc_master():
    """Download PHC master list - typically from NHM portal or RHS appendix"""
    logger.info("PHC Master List download:")
    logger.info("1. Download from NHM portal: https://nhm.gov.in/phc-master-list")
    logger.info("2. Or extract from RHS bulletin appendix")
    logger.info("3. Save as CSV in data/raw/phc_master/phc_master_<state>.csv")


def load_phc_master(csv_path: Path, state_code: str) -> pd.DataFrame:
    """Load PHC master CSV"""
    df = pd.read_csv(csv_path)
    
    # Standardize columns
    col_map = {
        "phc_name": "phc_name",
        "name": "phc_name",
        "phc_code": "phc_code",
        "code": "phc_code",
        "district": "district_name_raw",
        "district_name": "district_name_raw",
        "block": "block_name",
        "block_name": "block_name",
        "latitude": "latitude",
        "lat": "latitude",
        "longitude": "longitude",
        "long": "longitude",
        "functional": "is_functional",
        "status": "is_functional",
    }
    
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    
    # Add required
    df["source_file"] = csv_path.name
    df["source_year"] = 2023
    df["state_name"] = state_code
    
    if "is_functional" in df.columns:
        df["is_functional"] = df["is_functional"].astype(str).str.lower().isin(["yes", "functional", "active", "1", "true"])
    else:
        df["is_functional"] = True
    
    return df


def insert_to_staging(df: pd.DataFrame):
    """Insert to staging.phc_master_raw"""
    session = Session()
    
    try:
        insert_cols = [
            "source_file", "source_year", "state_name", "district_name_raw",
            "phc_name", "phc_code", "block_name",
            "latitude", "longitude", "is_functional"
        ]
        
        for _, row in df.iterrows():
            values = {col: row.get(col) for col in insert_cols}
            for k, v in values.items():
                if pd.isna(v):
                    values[k] = None
                elif hasattr(v, "item"):
                    values[k] = v.item()
            
            cols = ", ".join(values.keys())
            placeholders = ", ".join([f":{k}" for k in values.keys()])
            sql = f"INSERT INTO staging.phc_master_raw ({cols}) VALUES ({placeholders})"
            session.execute(text(sql), values)
        
        session.commit()
        logger.info(f"Loaded {len(df)} PHCs to staging")
        
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to load PHC master: {e}")
        raise
    finally:
        session.close()


def main():
    logger.info("Starting PHC master extraction...")
    download_phc_master()
    
    for state in CONFIG["states"]["pilot"]:
        csv_path = DATA_DIR / f"phc_master_{state['code']}.csv"
        if csv_path.exists():
            df = load_phc_master(csv_path, state["code"])
            insert_to_staging(df)
        else:
            logger.warning(f"PHC master not found: {csv_path}")
    
    logger.info("PHC master extraction complete!")


if __name__ == "__main__":
    main()