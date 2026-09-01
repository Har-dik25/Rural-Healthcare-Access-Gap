# ============================================================
# Rural Healthcare Access Gap Mapper - Pipeline Orchestration
# ============================================================
# Usage: make <target>
# Key targets: setup, db-up, db-down, extract, clean, compute, dashboard, test, all
# ============================================================

.PHONY: help setup db-up db-down db-reset extract clean compute routes dashboard test lint format all

# Default target
.DEFAULT_GOAL := help

# Configuration
COMPOSE_FILE := docker-compose.yml
DB_HOST := localhost
DB_PORT := 5432
DB_NAME := rhagm
DB_USER := rhagm_user
DB_PASSWORD := rhagm_secure_2026
DB_URL := postgresql://$(DB_USER):$(DB_PASSWORD)@$(DB_HOST):$(DB_PORT)/$(DB_NAME)
PYTHON := python
PIP := pip
STREAMLIT := streamlit

# Help
help:
	@echo "Rural Healthcare Access Gap Mapper - Pipeline Commands"
	@echo ""
	@echo "Infrastructure:"
	@echo "  make setup        - Install Python deps, create .env"
	@echo "  make db-up        - Start PostGIS + OSRM containers"
	@echo "  make db-down      - Stop containers"
	@echo "  make db-reset     - Stop, remove volumes, start fresh"
	@echo "  make db-shell     - Open psql shell"
	@echo ""
	@echo "Data Pipeline:"
	@echo "  make extract      - Run all extraction scripts (PDF, Census, NHM)"
	@echo "  make clean        - Run cleaning/canonicalization SQL"
	@echo "  make routes       - Compute travel times via OSRM"
	@echo "  make compute      - Compute AGI, components, what-if scenarios"
	@echo "  make pipeline     - Run extract -> clean -> routes -> compute"
	@echo ""
	@echo "Dashboards:"
	@echo "  make streamlit    - Run Streamlit app locally"
	@echo "  make powerbi-docs - Generate Power BI data model docs"
	@echo ""
	@echo "Quality:"
	@echo "  make test         - Run pytest suite"
	@echo "  make lint         - Run ruff + mypy"
	@echo "  make format       - Run black + ruff --fix"
	@echo ""
	@echo "Full Build:"
	@echo "  make all          - db-up -> pipeline -> test"

# ============================================================
# Infrastructure
# ============================================================

setup:
	$(PIP) install -r requirements.txt
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env from template"; fi

db-up:
	docker compose -f $(COMPOSE_FILE) up -d postgis
	@echo "Waiting for PostGIS to be ready..."
	@until docker compose -f $(COMPOSE_FILE) exec -T postgis pg_isready -U $(DB_USER) -d $(DB_NAME) > /dev/null 2>&1; do sleep 2; done
	@echo "PostGIS ready!"

db-down:
	docker compose -f $(COMPOSE_FILE) down

db-reset:
	docker compose -f $(COMPOSE_FILE) down -v
	$(MAKE) db-up

db-shell:
	docker compose -f $(COMPOSE_FILE) exec -it postgis psql -U $(DB_USER) -d $(DB_NAME)

# OSRM requires separate data download - see scripts/routing/download_osm.sh
osrm-up:
	docker compose -f $(COMPOSE_FILE) up -d osrm

osrm-down:
	docker compose -f $(COMPOSE_FILE) stop osrm

# ============================================================
# Data Pipeline
# ============================================================

# Extract: PDF -> staging tables
extract: extract-rhs extract-census extract-nhm extract-phc

extract-rhs:
	$(PYTHON) scripts/extraction/extract_rhs.py

extract-census:
	$(PYTHON) scripts/extraction/extract_census.py

extract-nhm:
	$(PYTHON) scripts/extraction/extract_nhm.py

extract-phc:
	$(PYTHON) scripts/extraction/extract_phc_master.py

# Clean: staging -> clean layer (SQL-based)
clean:
	@echo "Running cleaning/canonicalization SQL..."
	psql $(DB_URL) -f sql/etl/01_canonicalize_districts.sql
	psql $(DB_URL) -f sql/etl/02_clean_rhs.sql
	psql $(DB_URL) -f sql/etl/03_clean_census.sql
	psql $(DB_URL) -f sql/etl/04_clean_phc_locations.sql
	psql $(DB_URL) -f sql/etl/05_clean_nhm_infra.sql

# Routes: compute travel times via OSRM
routes:
	$(PYTHON) scripts/routing/compute_travel_times.py

# Compute: AGI, components, classifications, what-if
compute:
	@echo "Computing Access Gap Index..."
	psql $(DB_URL) -f sql/analytics/01_compute_components.sql
	psql $(DB_URL) -f sql/analytics/02_compute_agi.sql
	psql $(DB_URL) -f sql/analytics/03_classify_districts.sql
	psql $(DB_URL) -f sql/analytics/04_compute_what_if.sql
	psql $(DB_URL) -f sql/analytics/05_correlations.sql

# Full pipeline
pipeline: extract clean routes compute
	@echo "Full pipeline complete!"

# ============================================================
# Dashboards
# ============================================================

streamlit:
	$(STREAMLIT) run streamlit_app/app.py --server.port 8501

powerbi-docs:
	$(PYTHON) scripts/dashboard/generate_powerbi_docs.py

# ============================================================
# Quality
# ============================================================

test:
	$(PYTHON) -m pytest tests/ -v --cov=scripts --cov-report=term-missing

lint:
	ruff check scripts/ sql/
	mypy scripts/

format:
	black scripts/
	ruff check --fix scripts/ sql/

# ============================================================
# Full Build
# ============================================================

all: db-up pipeline test
	@echo "Build complete! Run 'make streamlit' to view dashboard."

# ============================================================
# Development Helpers
# ============================================================

# Download India OSM extract for OSRM (~2.5GB)
download-osm:
	bash scripts/routing/download_osm.sh

# Prepare OSRM data (takes 30-60 min on 8GB RAM)
prepare-osrm:
	docker compose -f $(COMPOSE_FILE) run --rm osrm \
	  sh -c "osrm-extract -p /opt/car.lua /data/india-latest.osm.pbf && \
	         osrm-partition /data/india-latest.osrm && \
	         osrm-customize /data/india-latest.osrm"

# Quick validation queries
validate:
	psql $(DB_URL) -c "SELECT * FROM dashboard.v_data_quality;"
	psql $(DB_URL) -c "SELECT state_name, COUNT(*) FROM dashboard.v_district_summary GROUP BY state_name ORDER BY state_name;"

# Export analytic tables to CSV for portability
export-csv:
	mkdir -p data/exports
	psql $(DB_URL) -c "\COPY (SELECT * FROM dashboard.v_district_summary) TO 'data/exports/district_summary.csv' CSV HEADER"
	psql $(DB_URL) -c "\COPY (SELECT * FROM dashboard.v_state_summary) TO 'data/exports/state_summary.csv' CSV HEADER"
	psql $(DB_URL) -c "\COPY (SELECT * FROM dashboard.v_what_if_summary) TO 'data/exports/what_if_summary.csv' CSV HEADER"
	@echo "Exported to data/exports/"