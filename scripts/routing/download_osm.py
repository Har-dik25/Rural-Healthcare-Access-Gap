#!/usr/bin/env python
"""
Download and prepare OSRM data for India
"""
import os
import subprocess
import logging
from pathlib import Path
import requests
from tqdm import tqdm

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

OSM_URL = "https://download.geofabrik.de/asia/india-latest.osm.pbf"
OSRM_DATA_DIR = Path("data/osrm")
OSRM_DATA_DIR.mkdir(parents=True, exist_ok=True)


def download_osm():
    """Download India OSM extract from Geofabrik"""
    output_path = OSRM_DATA_DIR / "india-latest.osm.pbf"
    
    if output_path.exists():
        logger.info(f"OSM file already exists: {output_path}")
        return output_path
    
    logger.info(f"Downloading India OSM extract from {OSM_URL} (~2.5 GB)...")
    response = requests.get(OSM_URL, stream=True)
    response.raise_for_status()
    
    total_size = int(response.headers.get('content-length', 0))
    
    with open(output_path, 'wb') as f:
        with tqdm(total=total_size, unit='B', unit_scale=True, desc="Downloading") as pbar:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
                    pbar.update(len(chunk))
    
    logger.info(f"Downloaded to {output_path}")
    return output_path


def prepare_osrm(osm_path: Path):
    """Prepare OSRM data using Docker"""
    logger.info("Preparing OSRM data (this takes 30-60 minutes)...")
    
    # Extract
    logger.info("Running osrm-extract...")
    subprocess.run([
        "docker", "run", "--rm", "-t",
        "-v", f"{osm_path.parent.absolute()}:/data",
        "ghcr.io/project-osrm/osrm-backend:v5.27.0",
        "osrm-extract", "-p", "/opt/car.lua", "/data/india-latest.osm.pbf"
    ], check=True)
    
    # Partition
    logger.info("Running osrm-partition...")
    subprocess.run([
        "docker", "run", "--rm", "-t",
        "-v", f"{osm_path.parent.absolute()}:/data",
        "ghcr.io/project-osrm/osrm-backend:v5.27.0",
        "osrm-partition", "/data/india-latest.osrm"
    ], check=True)
    
    # Customize
    logger.info("Running osrm-customize...")
    subprocess.run([
        "docker", "run", "--rm", "-t",
        "-v", f"{osm_path.parent.absolute()}:/data",
        "ghcr.io/project-osrm/osrm-backend:v5.27.0",
        "osrm-customize", "/data/india-latest.osrm"
    ], check=True)
    
    logger.info("OSRM preparation complete!")


def main():
    osm_path = download_osm()
    prepare_osrm(osm_path)


if __name__ == "__main__":
    main()