#!/usr/bin/env python
"""
RHS PDF Extraction Script
Extracts Rural Health Statistics tables from MoHFW PDF bulletins using camelot-py.
"""
import os
import re
import yaml
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
import camelot
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from tqdm import tqdm
from rapidfuzz import fuzz, process

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load config
with open("config.yaml") as f:
    CONFIG = yaml.safe_load(f)

DB_URL = f"postgresql://{CONFIG['database']['user']}:{CONFIG['database']['password']}@{CONFIG['database']['host']}:{CONFIG['database']['port']}/{CONFIG['database']['name']}"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

DATA_DIR = Path("data/raw/rhs_pdfs")
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Known table templates per state (page ranges, table areas)
# These need to be calibrated per PDF layout
STATE_TEMPLATES = {
    "UP": {
        "phc_table": {"pages": "5-10", "area": [100, 50, 700, 550]},
        "staff_table": {"pages": "15-25", "area": [100, 50, 700, 550]},
    },
    "BR": {
        "phc_table": {"pages": "5-10", "area": [100, 50, 700, 550]},
        "staff_table": {"pages": "15-25", "area": [100, 50, 700, 550]},
    },
    # Add more states as templates are calibrated
}


def download_rhs_pdfs():
    """Download RHS PDFs for pilot states from data.gov.in"""
    import requests
    
    for state in CONFIG["states"]["pilot"]:
        code = state["code"]
        url = state.get("rhs_pdf_url")
        if not url:
            logger.warning(f"No RHS PDF URL for {code}")
            continue
            
        output_path = DATA_DIR / f"rhs_{code}_2022-23.pdf"
        if output_path.exists():
            logger.info(f"PDF already exists: {output_path}")
            continue
            
        logger.info(f"Downloading {code} RHS PDF from {url}")
        try:
            response = requests.get(url, stream=True, timeout=60)
            response.raise_for_status()
            with open(output_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            logger.info(f"Downloaded: {output_path}")
        except Exception as e:
            logger.error(f"Failed to download {code}: {e}")


def extract_tables_from_pdf(pdf_path: Path, template: Dict) -> List[pd.DataFrame]:
    """Extract tables from PDF using camelot with given template"""
    tables = []
    try:
        # Try lattice mode first (for bordered tables)
        extracted = camelot.read_pdf(
            str(pdf_path),
            pages=template["pages"],
            flavor="lattice",
            table_areas=[",".join(map(str, template["area"]))] if "area" in template else None,
            suppress_stdout=True
        )
        logger.info(f"Extracted {len(extracted)} tables from {pdf_path.name} (lattice)")
        
        for i, table in enumerate(extracted):
            if table.parsing_report.get("accuracy", 0) > 50:
                df = table.df
                df.attrs["page"] = table.page
                df.attrs["table_index"] = i
                df.attrs["accuracy"] = table.parsing_report["accuracy"]
                tables.append(df)
    except Exception as e:
        logger.warning(f"Lattice extraction failed: {e}")
    
    # Fallback to stream mode
    if not tables:
        try:
            extracted = camelot.read_pdf(
                str(pdf_path),
                pages=template["pages"],
                flavor="stream",
                table_areas=[",".join(map(str, template["area"]))] if "area" in template else None,
                suppress_stdout=True
            )
            logger.info(f"Extracted {len(extracted)} tables from {pdf_path.name} (stream)")
            for i, table in enumerate(extracted):
                if table.parsing_report.get("accuracy", 0) > 30:
                    df = table.df
                    df.attrs["page"] = table.page
                    df.attrs["table_index"] = i
                    df.attrs["accuracy"] = table.parsing_report["accuracy"]
                    tables.append(df)
        except Exception as e:
            logger.error(f"Stream extraction also failed: {e}")
    
    return tables


def clean_rhs_dataframe(df: pd.DataFrame, state_code: str, table_type: str) -> pd.DataFrame:
    """Clean and standardize RHS dataframe"""
    df = df.copy()
    
    # Remove empty rows/cols
    df = df.dropna(how="all").dropna(axis=1, how="all")
    
    # Reset index
    df = df.reset_index(drop=True)
    
    # Try to find header row (usually row 0 or 1)
    # Look for keywords
    header_keywords = ["district", "phc", "chc", "doctor", "nurse", "sanctioned", "position"]
    header_row = 0
    for i, row in df.head(3).iterrows():
        row_text = " ".join(row.astype(str).str.lower())
        if any(kw in row_text for kw in header_keywords):
            header_row = i
            break
    
    if header_row > 0:
        df.columns = df.iloc[header_row]
        df = df.iloc[header_row + 1:].reset_index(drop=True)
    
    # Clean column names
    df.columns = [str(c).strip().lower().replace(" ", "_").replace("\n", "_") for c in df.columns]
    
    # Remove total rows
    df = df[~df.iloc[:, 0].astype(str).str.contains("total|state|india", case=False, na=False)]
    
    # Add metadata
    df["source_file"] = f"rhs_{state_code}_2022-23.pdf"
    df["source_year"] = 2023
    df["state_name"] = state_code
    df["table_type"] = table_type
    
    return df


def match_district_name(raw_name: str, state_name: str, session) -> tuple:
    """Match raw district name to canonical district_code using fuzzy matching"""
    # Query canonical districts for this state
    result = session.execute(text("""
        SELECT district_code, district_name_canonical, name_variants
        FROM clean.district_registry
        WHERE state_name ILIKE :state_name
    """), {"state_name": f"{state_name}%"}).fetchall()
    
    if not result:
        return None, 0.0
    
    # Build list of all variants
    all_variants = []
    for row in result:
        all_variants.append((row.district_code, row.district_name_canonical, 1.0))
        for variant in row.name_variants or []:
            all_variants.append((row.district_code, variant, 0.9))
    
    # Fuzzy match
    variant_names = [v[1] for v in all_variants]
    match = process.extractOne(raw_name, variant_names, scorer=fuzz.ratio)
    
    if match and match[1] >= 70:  # 70% threshold
        matched_variant = match[0]
        score = match[1] / 100.0
        for v in all_variants:
            if v[1] == matched_variant:
                return v[0], score
    
    return None, 0.0


def load_to_staging(df: pd.DataFrame, table_type: str):
    """Load cleaned dataframe to staging.rhs_raw"""
    session = Session()
    
    try:
        # Standardize columns based on table type
        if table_type == "phc":
            # Expected: district, phc_count, chc_count, sc_count, dh_count
            col_map = {
                "district": "district_name_raw",
                "phc": "phc_count",
                "chc": "chc_count",
                "sub_centre": "sc_count",
                "sub_center": "sc_count",
                "sc": "sc_count",
                "district_hospital": "dh_count",
                "dh": "dh_count",
            }
        elif table_type == "staff":
            col_map = {
                "district": "district_name_raw",
                "sanctioned_doctors": "sanctioned_doctors",
                "in_position_doctors": "in_position_doctors",
                "doctors_sanctioned": "sanctioned_doctors",
                "doctors_in_position": "in_position_doctors",
                "sanctioned_nurses": "sanctioned_nurses",
                "in_position_nurses": "in_position_nurses",
                "nurses_sanctioned": "sanctioned_nurses",
                "nurses_in_position": "in_position_nurses",
            }
        else:
            col_map = {}
        
        # Rename columns
        df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
        
        # Ensure required columns exist
        required = ["source_file", "source_year", "state_name", "district_name_raw"]
        for col in required:
            if col not in df.columns:
                df[col] = None
        
        # Convert numeric columns
        numeric_cols = ["phc_count", "chc_count", "sc_count", "dh_count",
                       "sanctioned_doctors", "in_position_doctors",
                       "sanctioned_nurses", "in_position_nurses",
                       "sanctioned_pharmacists", "in_position_pharmacists",
                       "sanctioned_lab_tech", "in_position_lab_tech"]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
        
        # Match district names
        df["district_code"] = None
        df["rhs_match_confidence"] = 0.0
        
        for idx, row in df.iterrows():
            district_code, confidence = match_district_name(
                row["district_name_raw"], row["state_name"], session
            )
            df.at[idx, "district_code"] = district_code
            df.at[idx, "rhs_match_confidence"] = confidence
        
        # Prepare for insert
        insert_cols = [
            "source_file", "source_year", "state_name", "district_name_raw",
            "phc_count", "chc_count", "sc_count", "dh_count",
            "sanctioned_doctors", "in_position_doctors",
            "sanctioned_nurses", "in_position_nurses",
            "sanctioned_pharmacists", "in_position_pharmacists",
            "sanctioned_lab_tech", "in_position_lab_tech",
            "extraction_method", "page_number", "table_index", "raw_json"
        ]
        
        for _, row in df.iterrows():
            # Only insert rows with matched district
            if row["district_code"]:
                values = {col: row.get(col) for col in insert_cols}
                values["extraction_method"] = "camelot"
                values["page_number"] = row.get("page")
                values["table_index"] = row.get("table_index")
                values["raw_json"] = row.to_json()
                
                cols = ", ".join(values.keys())
                placeholders = ", ".join([f":{k}" for k in values.keys()])
                sql = f"INSERT INTO staging.rhs_raw ({cols}) VALUES ({placeholders})"
                session.execute(text(sql), values)
        
        session.commit()
        logger.info(f"Loaded {len(df)} rows to staging.rhs_raw ({table_type})")
        
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to load to staging: {e}")
        raise
    finally:
        session.close()


def process_state(state_code: str):
    """Process RHS PDF for a single state"""
    pdf_path = DATA_DIR / f"rhs_{state_code}_2022-23.pdf"
    if not pdf_path.exists():
        logger.warning(f"PDF not found: {pdf_path}")
        return
    
    template = STATE_TEMPLATES.get(state_code, {
        "phc_table": {"pages": "1-20"},
        "staff_table": {"pages": "20-40"}
    })
    
    logger.info(f"Processing {state_code}...")
    
    # Extract PHC table
    phc_tables = extract_tables_from_pdf(pdf_path, template.get("phc_table", {"pages": "1-20"}))
    for i, df in enumerate(phc_tables):
        cleaned = clean_rhs_dataframe(df, state_code, "phc")
        load_to_staging(cleaned, "phc")
    
    # Extract staff table
    staff_tables = extract_tables_from_pdf(pdf_path, template.get("staff_table", {"pages": "20-40"}))
    for i, df in enumerate(staff_tables):
        cleaned = clean_rhs_dataframe(df, state_code, "staff")
        load_to_staging(cleaned, "staff")


def main():
    """Main extraction pipeline"""
    logger.info("Starting RHS PDF extraction...")
    
    # Download PDFs
    download_rhs_pdfs()
    
    # Process each pilot state
    for state in CONFIG["states"]["pilot"]:
        code = state["code"]
        try:
            process_state(code)
        except Exception as e:
            logger.error(f"Failed to process {code}: {e}")
            continue
    
    logger.info("RHS extraction complete!")


if __name__ == "__main__":
    main()