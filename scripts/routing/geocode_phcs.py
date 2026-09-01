#!/usr/bin/env python
"""
Geocode missing PHC locations using Nominatim
"""
import os
import yaml
import logging
import time
from pathlib import Path
from typing import Optional
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError
from tqdm import tqdm

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

with open("config.yaml") as f:
    CONFIG = yaml.safe_load(f)

DB_URL = f"postgresql://{CONFIG['database']['user']}:{CONFIG['database']['password']}@{CONFIG['database']['host']}:{CONFIG['database']['port']}/{CONFIG['database']['name']}"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

geolocator = Nominatim(user_agent="rhagm_phc_geocoder", timeout=10)


def geocode_phc(phc_name: str, district_name: str, state_name: str) -> Optional[tuple]:
    """Geocode a PHC using Nominatim"""
    queries = [
        f"{phc_name}, {district_name}, {state_name}, India",
        f"{phc_name} PHC, {district_name}, {state_name}, India",
        f"{phc_name} Primary Health Centre, {district_name}, {state_name}, India",
    ]
    
    for query in queries:
        try:
            location = geolocator.geocode(query, exactly_one=True)
            if location:
                return (location.latitude, location.longitude)
        except (GeocoderTimedOut, GeocoderServiceError) as e:
            logger.debug(f"Geocoding failed for {query}: {e}")
            time.sleep(1)
        except Exception as e:
            logger.warning(f"Geocoding error: {e}")
    
    return None


def main():
    """Geocode all PHCs missing coordinates"""
    session = Session()
    
    try:
        # Get PHCs without coordinates
        phcs = session.execute(text("""
            SELECT id, phc_name, district_code, block_name
            FROM clean.phc_locations
            WHERE (latitude IS NULL OR longitude IS NULL) AND is_functional = TRUE
        """)).fetchall()
        
        # Get district names for context
        districts = session.execute(text("""
            SELECT district_code, district_name_canonical, state_name
            FROM clean.district_registry
        """)).fetchall()
        district_map = {d.district_code: (d.district_name_canonical, d.state_name) for d in districts}
        
        logger.info(f"Geocoding {len(phcs)} PHCs...")
        
        updated = 0
        for phc in tqdm(phcs, desc="Geocoding PHCs"):
            district_name, state_name = district_map.get(phc.district_code, ("", ""))
            
            coords = geocode_phc(phc.phc_name, district_name, state_name)
            
            if coords:
                lat, lon = coords
                session.execute(text("""
                    UPDATE clean.phc_locations
                    SET latitude = :lat, longitude = :lon,
                        geocoded = TRUE, geocode_source = 'nominatim', geocode_confidence = 0.8
                    WHERE id = :id
                """), {"lat": lat, "lon": lon, "id": phc.id})
                updated += 1
            
            time.sleep(1.1)  # Respect Nominatim rate limit (1 req/sec)
        
        session.commit()
        logger.info(f"Geocoded {updated}/{len(phcs)} PHCs")
        
    except Exception as e:
        session.rollback()
        logger.error(f"Geocoding failed: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    main()