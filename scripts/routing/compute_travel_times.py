#!/usr/bin/env python
"""
Travel Time Computation Script
Computes road-network travel time from district centroid to nearest PHC using OSRM.
"""
import os
import yaml
import json
import logging
import asyncio
import httpx
from pathlib import Path
from typing import List, Tuple, Optional
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from tqdm import tqdm
from geopy.distance import geodesic

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

with open("config.yaml") as f:
    CONFIG = yaml.safe_load(f)

DB_URL = f"postgresql://{CONFIG['database']['user']}:{CONFIG['database']['password']}@{CONFIG['database']['host']}:{CONFIG['database']['port']}/{CONFIG['database']['name']}"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

OSRM_URL = f"http://{CONFIG['osrm']['host']}:{CONFIG['osrm']['port']}"
OSRM_PROFILE = CONFIG["osrm"]["profile"]
TORTUOSITY = CONFIG["osrm"]["tortuosity_factor"]
SPEEDS = CONFIG["osrm"]["speed_assumptions"]


async def get_route_async(client: httpx.AsyncClient, 
                          start: Tuple[float, float], 
                          end: Tuple[float, float]) -> Optional[dict]:
    """Get route from OSRM asynchronously"""
    url = f"{OSRM_URL}/route/v1/{OSRM_PROFILE}/{start[1]},{start[0]};{end[1]},{end[0]}"
    params = {
        "overview": "full",
        "geometries": "geojson",
        "steps": "false"
    }
    
    try:
        response = await client.get(url, params=params, timeout=CONFIG["osrm"]["timeout_seconds"])
        if response.status_code == 200:
            data = response.json()
            if data.get("code") == "Ok" and data.get("routes"):
                return data["routes"][0]
    except Exception as e:
        logger.debug(f"OSRM request failed: {e}")
    return None


def euclidean_fallback(start: Tuple[float, float], end: Tuple[float, float]) -> dict:
    """Fallback: Euclidean distance with tortuosity factor and speed assumptions"""
    # Calculate straight-line distance
    dist_km = geodesic(start, end).km
    road_dist_km = dist_km * TORTUOSITY
    
    # Estimate time using average rural speed (30 km/h)
    avg_speed = 30
    time_minutes = (road_dist_km / avg_speed) * 60
    
    return {
        "distance": road_dist_km * 1000,  # meters
        "duration": time_minutes * 60,     # seconds
        "geometry": None,
        "fallback": True
    }


async def compute_district_travel_times():
    """Main function to compute travel times for all districts"""
    session = Session()
    
    try:
        # Get districts with centroids
        districts = session.execute(text("""
            SELECT district_code, district_name_canonical, centroid_lat, centroid_lon
            FROM clean.district_registry
            WHERE centroid_lat IS NOT NULL AND centroid_lon IS NOT NULL
        """)).fetchall()
        
        # Get PHC locations
        phcs = session.execute(text("""
            SELECT id, phc_name, district_code, latitude, longitude
            FROM clean.phc_locations
            WHERE is_functional = TRUE AND latitude IS NOT NULL AND longitude IS NOT NULL
        """)).fetchall()
        
        # Group PHCs by district for efficiency
        phcs_by_district = {}
        for phc in phcs:
            if phc.district_code not in phcs_by_district:
                phcs_by_district[phc.district_code] = []
            phcs_by_district[phc.district_code].append(phc)
        
        # For districts without PHCs, use all PHCs in state
        state_phcs = {}
        for phc in phcs:
            state = phc.district_code[:2]
            if state not in state_phcs:
                state_phcs[state] = []
            state_phcs[state].append(phc)
        
        logger.info(f"Computing travel times for {len(districts)} districts...")
        
        async with httpx.AsyncClient() as client:
            semaphore = asyncio.Semaphore(10)  # Limit concurrent requests
            
            async def process_district(district):
                district_code, district_name, lat, lon = district
                start = (lat, lon)
                
                # Get candidate PHCs
                candidate_phcs = phcs_by_district.get(district_code, [])
                if not candidate_phcs:
                    state_code = district_code[:2]
                    candidate_phcs = state_phcs.get(state_code, phcs)
                
                if not candidate_phcs:
                    logger.warning(f"No PHCs found for {district_name}")
                    return None
                
                # Find nearest PHC (try OSRM for top 3 by Euclidean distance)
                phc_distances = []
                for phc in candidate_phcs:
                    euc_dist = geodesic(start, (phc.latitude, phc.longitude)).km
                    phc_distances.append((euc_dist, phc))
                
                phc_distances.sort(key=lambda x: x[0])
                top_candidates = phc_distances[:3]
                
                best_route = None
                best_phc = None
                used_fallback = False
                
                for euc_dist, phc in top_candidates:
                    end = (phc.latitude, phc.longitude)
                    
                    async with semaphore:
                        route = await get_route_async(client, start, end)
                    
                    if route:
                        best_route = route
                        best_phc = phc
                        break
                
                # Fallback if OSRM failed
                if not best_route and top_candidates:
                    best_phc = top_candidates[0][1]
                    best_route = euclidean_fallback(start, (best_phc.latitude, best_phc.longitude))
                    used_fallback = True
                
                if best_route and best_phc:
                    return {
                        "district_code": district_code,
                        "nearest_phc_id": best_phc.id,
                        "nearest_phc_name": best_phc.phc_name,
                        "road_distance_km": round(best_route["distance"] / 1000, 2),
                        "travel_time_minutes": round(best_route["duration"] / 60, 1),
                        "route_geometry": json.dumps(best_route.get("geometry")) if best_route.get("geometry") else None,
                        "osrm_status": "OK" if not used_fallback else "FALLBACK",
                        "used_fallback": used_fallback,
                        "fallback_method": "euclidean_tortuosity" if used_fallback else None
                    }
                return None
            
            # Process all districts concurrently
            tasks = [process_district(d) for d in districts]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Insert results
        success_count = 0
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Task failed: {result}")
                continue
            if result:
                sql = text("""
                    INSERT INTO clean.travel_time 
                    (district_code, nearest_phc_id, nearest_phc_name, road_distance_km,
                     travel_time_minutes, route_geometry, osrm_status, used_fallback, fallback_method)
                    VALUES (:district_code, :nearest_phc_id, :nearest_phc_name, :road_distance_km,
                            :travel_time_minutes, :route_geometry, :osrm_status, :used_fallback, :fallback_method)
                    ON CONFLICT (district_code) DO UPDATE SET
                        nearest_phc_id = EXCLUDED.nearest_phc_id,
                        nearest_phc_name = EXCLUDED.nearest_phc_name,
                        road_distance_km = EXCLUDED.road_distance_km,
                        travel_time_minutes = EXCLUDED.travel_time_minutes,
                        route_geometry = EXCLUDED.route_geometry,
                        osrm_status = EXCLUDED.osrm_status,
                        used_fallback = EXCLUDED.used_fallback,
                        fallback_method = EXCLUDED.fallback_method,
                        calculated_at = NOW()
                """)
                session.execute(sql, result)
                success_count += 1
        
        session.commit()
        logger.info(f"Computed travel times for {success_count}/{len(districts)} districts")
        
    except Exception as e:
        session.rollback()
        logger.error(f"Travel time computation failed: {e}")
        raise
    finally:
        session.close()


def main():
    """Entry point"""
    logger.info("Starting travel time computation...")
    
    # Check OSRM is running
    import requests
    try:
        response = requests.get(f"{OSRM_URL}/nearest/v1/{OSRM_PROFILE}/77.23,28.61", timeout=5)
        if response.status_code != 200:
            logger.error("OSRM not responding. Start with: docker compose up -d osrm")
            return
    except Exception as e:
        logger.error(f"Cannot connect to OSRM: {e}")
        logger.error("Make sure OSRM is running with India data loaded")
        return
    
    asyncio.run(compute_district_travel_times())
    logger.info("Travel time computation complete!")


if __name__ == "__main__":
    main()