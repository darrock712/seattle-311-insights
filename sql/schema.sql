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
