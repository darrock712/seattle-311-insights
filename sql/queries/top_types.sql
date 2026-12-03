-- The ten most reported request types, with share of all requests and share still open.
SELECT
    request_type,
    COUNT(*)                                                         AS requests,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM requests_v), 1)   AS pct_of_all,
    ROUND(100.0 * SUM(status_group = 'open') / COUNT(*), 1)          AS pct_open
FROM requests_v
GROUP BY request_type
ORDER BY requests DESC, request_type
LIMIT 10;
