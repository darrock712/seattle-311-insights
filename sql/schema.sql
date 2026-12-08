-- One row per Find It, Fix It / customer service request.
CREATE TABLE IF NOT EXISTS requests (
    request_id   TEXT PRIMARY KEY,
    request_type TEXT NOT NULL,
    department   TEXT,
    created_at   TEXT NOT NULL,          -- ISO 8601, local Seattle time
    channel      TEXT,
    status       TEXT,
    zipcode      TEXT,
    district     INTEGER,                -- City Council district 1-7, NULL when unknown
    neighborhood TEXT
);

CREATE INDEX IF NOT EXISTS idx_requests_created ON requests (created_at);
CREATE INDEX IF NOT EXISTS idx_requests_type ON requests (request_type);

-- Collapse the city's ten status values into three buckets.
CREATE VIEW IF NOT EXISTS requests_v AS
SELECT
    r.*,
    substr(r.created_at, 1, 7) AS month,
    CASE
        WHEN r.status IN ('Reported', 'Open', 'New', 'Duplicate (Open)') THEN 'open'
        WHEN r.status = 'Transferred to Other Dept' THEN 'transferred'
        ELSE 'closed'
    END AS status_group
FROM requests AS r;

-- One row written by the loader: how many raw rows were kept or skipped.
CREATE TABLE IF NOT EXISTS load_stats (
    loaded  INTEGER NOT NULL,
    skipped INTEGER NOT NULL
);

-- requests_v plus a theme: the city's ~40 request types grouped into six themes.
-- Used by sql/queries/themes.sql and the Power BI / Excel export.
CREATE VIEW IF NOT EXISTS requests_themed AS
SELECT
    v.*,
    CASE
        WHEN request_type IN ('Pothole', 'Streetlight Maintenance', 'Street Sign Maintenance',
                              'Traffic Signal Maintenance', 'Damaged Sidewalk', 'Clogged Storm Drain',
                              'Bicycle Facility Maintenance', 'Snow and Ice', 'Overgrown Vegetation')
            THEN 'Streets and infrastructure'
        WHEN request_type = 'Unauthorized Encampment'
            THEN 'Encampments'
        WHEN request_type LIKE 'Abandoned Vehicle%' OR request_type LIKE 'Scooter%'
          OR request_type LIKE 'Towing%' OR request_type LIKE 'Taxi%' OR request_type LIKE 'Public Garage%'
            THEN 'Vehicles and parking'
        WHEN request_type IN ('Graffiti', 'Illegal Dumping / Needles', 'Public Litter and Recycling Cans',
                              'Pollution Report Form')
            THEN 'Graffiti, dumping and litter'
        WHEN request_type LIKE 'Parks%' OR request_type LIKE '%Animal%' OR request_type LIKE '%Pet'
          OR request_type LIKE 'Nuisance Dogs%'
            THEN 'Parks and animals'
        ELSE 'Inquiries and other'
    END AS theme
FROM requests_v AS v;
