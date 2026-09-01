#!/usr/bin/env python
"""
NHM Infrastructure Extraction Script
Extracts facility-level infrastructure data from NHM state reports.
"""
import os
import yaml
import logging
from pathlib import Path
from typing import List
import pandas as pd
import camelot
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from tqdm import tqdm

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

with open("config.yaml") as f:
    CONFIG = yaml.safe_load(f)

DB_URL = f"postgresql://{CONFIG['database']['user']}:{CONFIG['database']['password']}@{CONFIG['database']['host']}:{CONFIG['database']['port']}/{CONFIG['database']['name']}"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

DATA_DIR = Path("data/raw/nhm_pdfs")
DATA_DIR.mkdir(parents=True, exist_ok=True)


def download_nhm_pdfs():
    """Download NHM infrastructure PDFs for pilot states"""
    import requests
    
    nhm_base = "https://nhm.gov.in"
    for state in CONFIG["states"]["pilot"]:
        code = state["code"]
        # NHM URLs vary by state - these are examples
        urls = [
            f"{nhm_base}/images/pdf/state-reports/{code.lower()}_infrastructure.pdf",
            f"{nhm_base}/images/pdf/programmes/rch/{code.lower()}_phc_chc.pdf",
        ]
        
        for url in urls:
            output_path = DATA_DIR / f"nhm_{code}_{Path(url).name}"
            if output_path.exists():
                continue
            try:
                response = requests.get(url, stream=True, timeout=60)
                if response.status_code == 200:
                    with open(output_path, "wb") as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            f.write(chunk)
                    logger.info(f"Downloaded: {output_path}")
            except Exception as e:
                logger.debug(f"Failed to download {url}: {e}")


def extract_nhm_tables(pdf_path: Path) -> List[pd.DataFrame]:
    """Extract tables from NHM PDF"""
    tables = []
    try:
        # NHM reports often have facility lists - try stream mode
        extracted = camelot.read_pdf(
            str(pdf_path),
            pages="all",
            flavor="stream",
            suppress_stdout=True
        )
        for table in extracted:
            if table.parsing_report.get("accuracy", 0) > 30:
                df = table.df
                df.attrs["page"] = table.page
                df.attrs["accuracy"] = table.parsing_report["accuracy"]
                tables.append(df)
    except Exception as e:
        logger.warning(f"NHM extraction failed for {pdf_path}: {e}")
    return tables


def clean_nhm_dataframe(df: pd.DataFrame, state_code: str, source_file: str) -> pd.DataFrame:
    """Clean NHM facility dataframe"""
    df = df.copy()
    df = df.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
    
    # Find header row
    header_keywords = ["facility", "phc", "chc", "name", "district", "block", 
                      "electricity", "water", "lab", "bed", "doctor", "nurse"]
    header_row = 0
    for i, row in df.head(5).iterrows():
        row_text = " ".join(row.astype(str).str.lower())
        if sum(kw in row_text for kw in header_keywords) >= 2:
            header_row = i
            break
    
    if header_row > 0:
        df.columns = df.iloc[header_row]
        df = df.iloc[header_row + 1:].reset_index(drop=True)
    
    # Clean column names
    df.columns = [str(c).strip().lower().replace(" ", "_").replace("\n", "_") for c in df.columns]
    
    # Standardize facility type
    facility_type = "PHC"  # default
    if any("chc" in str(c).lower() for c in df.columns):
        facility_type = "CHC"
    elif any("sub" in str(c).lower() and "centre" in str(c).lower() for c in df.columns):
        facility_type = "SC"
    elif any("district" in str(c).lower() and "hospital" in str(c).lower() for c in df.columns):
        facility_type = "DH"
    
    # Map columns
    col_map = {
        "facility_name": "facility_name",
        "name_of_facility": "facility_name",
        "phc_name": "facility_name",
        "chc_name": "facility_name",
        "district": "district_name_raw",
        "district_name": "district_name_raw",
        "block": "block_name",
        "block_name": "block_name",
        "latitude": "latitude",
        "lat": "latitude",
        "longitude": "longitude",
        "long": "longitude",
        "electricity": "has_electricity",
        "power": "has_electricity",
        "water": "has_water_supply",
        "water_supply": "has_water_supply",
        "lab": "has_lab",
        "laboratory": "has_lab",
        "ot": "has_operation_theatre",
        "operation_theatre": "has_operation_theatre",
        "blood_storage": "has_blood_storage",
        "fridge": "has_functional_fridge",
        "functional_fridge": "has_functional_fridge",
        "beds": "num_beds",
        "bed": "num_beds",
        "doctors": "num_doctors_posted",
        "doctor": "num_doctors_posted",
        "nurses": "num_nurses_posted",
        "nurse": "num_nurses_posted",
    }
    
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    
    # Add required fields
    df["facility_type"] = facility_type
    df["source_file"] = source_file
    df["source_year"] = 2023
    df["state_name"] = state_code
    
    # Convert boolean columns
    bool_cols = ["has_electricity", "has_water_supply", "has_lab", 
                 "has_operation_theatre", "has_blood_storage", "has_functional_fridge"]
    for col in bool_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).str.lower().isin(["yes", "y", "true", "1", "available"])
    
    # Convert numeric
    num_cols = ["latitude", "longitude", "num_beds", "num_doctors_posted", "num_nurses_posted"]
    for col in num_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    
    return df


def load_to_staging(df: pd.DataFrame):
    """Load to staging.nhm_infra_raw"""
    session = Session()
    
    try:
        insert_cols = [
            "source_file", "source_year", "state_name", "district_name_raw",
            "facility_type", "facility_name", "facility_code", "block_name",
            "latitude", "longitude",
            "has_electricity", "has_water_supply", "has_lab", "has_operation_theatre",
            "has_blood_storage", "has_functional_fridge",
            "num_beds", "num_doctors_posted", "num_nurses_posted",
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
            sql = f"INSERT INTO staging.nhm_infra_raw ({cols}) VALUES ({placeholders})"
            session.execute(text(sql), values)
        
        session.commit()
        logger.info(f"Loaded {len(df)} NHM facilities to staging")
        
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to load NHM data: {e}")
        raise
    finally:
        session.close()


def process_state(state_code: str):
    """Process NHM PDFs for a state"""
    pdf_files = list(DATA_DIR.glob(f"nhm_{state_code}_*.pdf"))
    if not pdf_files:
        logger.warning(f"No NHM PDFs found for {state_code}")
        return
    
    for pdf_path in pdf_files:
        logger.info(f"Processing {pdf_path.name}...")
        tables = extract_nhm_tables(pdf_path)
        for df in tables:
            cleaned = clean_nhm_dataframe(df, state_code, pdf_path.name)
            load_to_staging(cleaned)


def main():
    logger.info("Starting NHM infrastructure extraction...")
    download_nhm_pdfs()
    
    for state in CONFIG["states"]["pilot"]:
        try:
            process_state(state["code"])
        except Exception as e:
            logger.error(f"Failed to process {state['code']}: {e}")
    
    logger.info("NHM extraction complete!")


if __name__ == "__main__":
    main()