-- How people report problems: app, web, phone, email...
SELECT
    COALESCE(channel, 'Unknown')                                     AS channel,
    COUNT(*)                                                         AS requests,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM requests_v), 1)   AS pct_of_all
FROM requests_v
GROUP BY COALESCE(channel, 'Unknown')
ORDER BY requests DESC;
