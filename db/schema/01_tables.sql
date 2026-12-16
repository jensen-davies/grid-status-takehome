CREATE DATABASE IF NOT EXISTS grid;

CREATE TABLE grid.regions
(
    region_code LowCardinality(String),        -- EIA code, e.g. 'PJM'
    level       Enum8('ba' = 1, 'subregion' = 2),
    parent_code Nullable(String),              -- e.g. 'PJM' for 'DOM'
    name        String,
    geo_key     Nullable(String)               -- Electricity Maps zone, e.g. 'US-MIDA-PJM'
)
ENGINE = ReplacingMergeTree
ORDER BY (level, region_code);

CREATE TABLE grid.hourly_demand
(
    level       Enum8('ba' = 1, 'subregion' = 2),
    region_code LowCardinality(String),
    period_utc  DateTime('UTC'),               -- EIA period, the end of the hour
    demand_mw   Float32,
    ingested_at DateTime('UTC') DEFAULT now()
)
ENGINE = ReplacingMergeTree(ingested_at)
PARTITION BY toYear(period_utc)
ORDER BY (level, region_code, period_utc);
