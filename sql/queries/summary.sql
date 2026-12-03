-- Headline numbers for the report window.
SELECT
    COUNT(*)                                              AS total_requests,
    MIN(created_at)                                       AS first_request,
    MAX(created_at)                                       AS last_request,
    ROUND(100.0 * SUM(status_group = 'open') / COUNT(*), 1) AS pct_open,
    COUNT(DISTINCT request_type)                          AS request_types
FROM requests_v;
