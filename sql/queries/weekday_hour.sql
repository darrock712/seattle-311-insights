-- When requests come in: count by day of week (0 = Sunday) and hour.
SELECT
    CAST(strftime('%w', created_at) AS INTEGER) AS weekday,
    CAST(strftime('%H', created_at) AS INTEGER) AS hour,
    COUNT(*)                                    AS requests
FROM requests_v
GROUP BY weekday, hour
ORDER BY weekday, hour;
