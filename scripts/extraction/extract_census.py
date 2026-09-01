#!/usr/bin/env python
"""
Census Population Extraction Script
Loads Census 2011 (and optionally 2001) district population data.
"""
import os
import yaml
import logging
from pathlib import Path
from typing import Optional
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

DATA_DIR = Path("data/raw/census")
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Census 2011 district data URLs
CENSUS_URLS = {
    "2011": "https://censusindia.gov.in/census.website/data/census-tables",
    # Alternative: Use pre-downloaded CSV from data.gov.in
    "data_gov_2011": "https://data.gov.in/resource/district-wise-population-census-2011",
}


def download_census_data():
    """Download Census data - placeholder for manual download"""
    logger.info("Census data download:")
    logger.info("1. Download Census 2011 district population CSV from data.gov.in")
    logger.info("2. Save as data/raw/census/census_2011_districts.csv")
    logger.info("3. If available, download Census 2001 for growth rate calculation")
    logger.info("4. Save as data/raw/census/census_2001_districts.csv")


def load_census_2011(csv_path: Path) -> pd.DataFrame:
    """Load and standardize Census 2011 CSV"""
    df = pd.read_csv(csv_path)
    
    # Standardize column names (adapt to actual CSV structure)
    col_mapping = {
        "state_code": "state_code",
        "state_name": "state_name",
        "district_code": "district_code",
        "district_name": "district_name_raw",
        "total_population": "total_population",
        "rural_population": "rural_population",
        "urban_population": "urban_population",
        "male_population": "male_population",
        "female_population": "female_population",
        "area_sqkm": "area_sqkm",
        "density": "density_per_sqkm",
    }
    
    # Rename columns that exist
    df = df.rename(columns={k: v for k, v in col_mapping.items() if k in df.columns})
    
    # Ensure required columns
    required = ["state_code", "state_name", "district_code", "district_name_raw",
                "total_population", "rural_population", "urban_population"]
    for col in required:
        if col not in df.columns:
            logger.warning(f"Missing column: {col}")
            df[col] = None
    
    # Pad codes
    df["state_code"] = df["state_code"].astype(str).str.zfill(2)
    df["district_code"] = df["district_code"].astype(str).str.zfill(2)
    
    # Add census year
    df["census_year"] = 2011
    
    # Add tribal/hilly flags (if available in source)
    if "is_tribal" not in df.columns:
        df["is_tribal_district"] = False
    if "is_hilly" not in df.columns:
        df["is_hilly_district"] = False
    if "is_desert" not in df.columns:
        df["is_desert_district"] = False
    
    return df


def load_census_2001(csv_path: Path) -> pd.DataFrame:
    """Load Census 2001 for growth rate calculation"""
    df = pd.read_csv(csv_path)
    # Similar standardization as 2011
    df["census_year"] = 2001
    return df


def insert_to_staging(df: pd.DataFrame):
    """Insert census data to staging.census_pop_raw"""
    session = Session()
    
    try:
        insert_cols = [
            "census_year", "state_code", "state_name", "district_code",
            "district_name_raw", "total_population", "rural_population",
            "urban_population", "male_population", "female_population",
            "area_sqkm", "density_per_sqkm",
            "is_tribal_district", "is_hilly_district", "is_desert_district"
        ]
        
        for _, row in df.iterrows():
            values = {col: row.get(col) for col in insert_cols}
            # Convert numpy types
            for k, v in values.items():
                if pd.isna(v):
                    values[k] = None
                elif hasattr(v, "item"):
                    values[k] = v.item()
            
            cols = ", ".join(values.keys())
            placeholders = ", ".join([f":{k}" for k in values.keys()])
            sql = f"INSERT INTO staging.census_pop_raw ({cols}) VALUES ({placeholders})"
            session.execute(text(sql), values)
        
        session.commit()
        logger.info(f"Inserted {len(df)} rows to staging.census_pop_raw")
        
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to insert census data: {e}")
        raise
    finally:
        session.close()


def main():
    """Main census extraction"""
    logger.info("Starting Census data extraction...")
    
    # Check for downloaded files
    census_2011_path = DATA_DIR / "census_2011_districts.csv"
    census_2001_path = DATA_DIR / "census_2001_districts.csv"
    
    if not census_2011_path.exists():
        download_census_data()
        logger.error("Census 2011 CSV not found. Please download and place in data/raw/census/")
        return
    
    # Load and insert 2011
    df_2011 = load_census_2011(census_2011_path)
    insert_to_staging(df_2011)
    
    # Load and insert 2001 if available
    if census_2001_path.exists():
        df_2001 = load_census_2001(census_2001_path)
        insert_to_staging(df_2001)
    
    logger.info("Census extraction complete!")


if __name__ == "__main__":
    main()