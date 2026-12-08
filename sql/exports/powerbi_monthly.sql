-- Flat, pivot-ready table for Excel or Power BI: one row per month, theme, request type,
-- council district, channel and status group, with a request count.
-- Load site/downloads/seattle311_monthly.csv into a PivotTable or a Power BI model and sum `requests`.
SELECT
    month,
    theme,
    request_type,
    COALESCE(CAST(district AS TEXT), 'Unknown') AS district,
    COALESCE(channel, 'Unknown')                AS channel,
    status_group,
    COUNT(*)                                    AS requests
FROM requests_themed
GROUP BY month, theme, request_type, district, channel, status_group
ORDER BY month, theme, request_type, district, channel, status_group;
