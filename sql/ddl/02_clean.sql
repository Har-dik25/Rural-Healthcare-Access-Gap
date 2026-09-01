-- ============================================================
-- CLEAN LAYER: Canonicalized, deduplicated, validated data
-- ============================================================
-- Run order: 2 (after staging)
-- Purpose: Single source of truth for each entity
-- ============================================================

CREATE SCHEMA IF NOT EXISTS clean;

-- Canonical district registry (the backbone for all joins)
-- Based on Census 2011 codes - immutable once created
CREATE TABLE IF NOT EXISTS clean.district_registry (
    district_code TEXT PRIMARY KEY,  -- Census 2011 4-digit code
    state_code TEXT NOT NULL,        -- Census 2011 2-digit code
    state_name TEXT NOT NULL,
    district_name_canonical TEXT NOT NULL,
    district_name_census_2011 TEXT NOT NULL,
    -- All known name variants for fuzzy matching
    name_variants TEXT[] DEFAULT '{}',
    -- Geography
    is_tribal_district BOOLEAN DEFAULT FALSE,
    is_hilly_district BOOLEAN DEFAULT FALSE,
    is_desert_district BOOLEAN DEFAULT FALSE,
    -- Centroid for travel time calculations
    centroid_lat NUMERIC(10,7),
    centroid_lon NUMERIC(10,7),
    -- Metadata
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    source TEXT DEFAULT 'census_2011',
    confidence_score NUMERIC(3,2) DEFAULT 1.0  -- 1.0 = exact census match
);

CREATE INDEX idx_district_registry_state ON clean.district_registry (state_name);
CREATE INDEX idx_district_registry_name_trgm ON clean.district_registry USING GIN (district_name_canonical gin_trgm_ops);

-- Enable pg_trgm for fuzzy matching
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Clean RHS data - matched to canonical districts
CREATE TABLE IF NOT EXISTS clean.rhs_district (
    district_code TEXT PRIMARY KEY REFERENCES clean.district_registry(district_code),
    source_year INT NOT NULL,
    -- Infrastructure (latest available)
    phc_count INT NOT NULL DEFAULT 0,
    chc_count INT NOT NULL DEFAULT 0,
    sc_count INT NOT NULL DEFAULT 0,
    dh_count INT NOT NULL DEFAULT 0,
    -- Human resources
    sanctioned_doctors INT NOT NULL DEFAULT 0,
    in_position_doctors INT NOT NULL DEFAULT 0,
    sanctioned_nurses INT NOT NULL DEFAULT 0,
    in_position_nurses INT NOT NULL DEFAULT 0,
    sanctioned_pharmacists INT NOT NULL DEFAULT 0,
    in_position_pharmacists INT NOT NULL DEFAULT 0,
    sanctioned_lab_tech INT NOT NULL DEFAULT 0,
    in_position_lab_tech INT NOT NULL DEFAULT 0,
    -- Facility quality aggregates
    phc_with_electricity INT DEFAULT 0,
    phc_with_water INT DEFAULT 0,
    phc_with_lab INT DEFAULT 0,
    phc_with_ot INT DEFAULT 0,
    -- Data quality
    rhs_match_confidence NUMERIC(3,2),  -- How well district name matched
    source_files TEXT[],  -- Which PDF files contributed
    last_updated TIMESTAMPTZ DEFAULT NOW()
);

-- Clean Census population with projections
CREATE TABLE IF NOT EXISTS clean.census_population (
    district_code TEXT PRIMARY KEY REFERENCES clean.district_registry(district_code),
    census_2011_total BIGINT NOT NULL,
    census_2011_rural BIGINT NOT NULL,
    census_2011_urban BIGINT NOT NULL,
    area_sqkm NUMERIC(10,2),
    -- Projected populations (exponential growth model)
    projected_2022_total BIGINT,
    projected_2022_rural BIGINT,
    projected_2023_total BIGINT,
    projected_2023_rural BIGINT,
    projected_2024_total BIGINT,
    projected_2024_rural BIGINT,
    -- Growth rates (state-level)
    annual_growth_rate_total NUMERIC(5,4),
    annual_growth_rate_rural NUMERIC(5,4),
    projection_method TEXT DEFAULT 'exponential_state_rate',
    last_projected_at TIMESTAMPTZ DEFAULT NOW()
);

-- Clean PHC locations with geocoded coordinates
CREATE TABLE IF NOT EXISTS clean.phc_locations (
    id BIGSERIAL PRIMARY KEY,
    district_code TEXT NOT NULL REFERENCES clean.district_registry(district_code),
    phc_name TEXT NOT NULL,
    phc_code TEXT,
    block_name TEXT,
    latitude NUMERIC(10,7) NOT NULL,
    longitude NUMERIC(10,7) NOT NULL,
    is_functional BOOLEAN DEFAULT TRUE,
    -- Geocoding metadata
    geocoded BOOLEAN DEFAULT FALSE,
    geocode_source TEXT,  -- 'original', 'nominatim', 'osmnx', 'manual'
    geocode_confidence NUMERIC(3,2),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (district_code, phc_name)
);

CREATE INDEX idx_phc_locations_district ON clean.phc_locations (district_code);
CREATE INDEX idx_phc_locations_geo ON clean.phc_locations USING GIST (
    ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
);

-- Clean NHM facility infrastructure (aggregated to district level)
CREATE TABLE IF NOT EXISTS clean.nhm_infra_district (
    district_code TEXT PRIMARY KEY REFERENCES clean.district_registry(district_code),
    source_year INT NOT NULL,
    -- PHC-level aggregates
    phc_total INT DEFAULT 0,
    phc_with_electricity INT DEFAULT 0,
    phc_with_water INT DEFAULT 0,
    phc_with_lab INT DEFAULT 0,
    phc_with_ot INT DEFAULT 0,
    phc_with_functional_fridge INT DEFAULT 0,
    -- CHC-level aggregates
    chc_total INT DEFAULT 0,
    chc_with_specialists INT DEFAULT 0,
    chc_with_blood_storage INT DEFAULT 0,
    -- Bed counts
    total_phc_beds INT DEFAULT 0,
    total_chc_beds INT DEFAULT 0,
    total_dh_beds INT DEFAULT 0,
    -- Data quality
    facility_match_rate NUMERIC(3,2),  -- % of facilities matched to district
    last_updated TIMESTAMPTZ DEFAULT NOW()
);

-- Travel time results (populated by routing script)
CREATE TABLE IF NOT EXISTS clean.travel_time (
    district_code TEXT PRIMARY KEY REFERENCES clean.district_registry(district_code),
    -- Nearest PHC via road network
    nearest_phc_id BIGINT REFERENCES clean.phc_locations(id),
    nearest_phc_name TEXT,
    road_distance_km NUMERIC(8,2),
    travel_time_minutes NUMERIC(8,2),
    -- Routing metadata
    route_geometry JSONB,  -- GeoJSON LineString
    osrm_status TEXT,      -- 'OK', 'NO_ROUTE', 'ERROR'
    calculated_at TIMESTAMPTZ DEFAULT NOW(),
    -- Fallback flag
    used_fallback BOOLEAN DEFAULT FALSE,
    fallback_method TEXT   -- 'euclidean_tortuosity', 'manual'
);