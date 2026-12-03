-- How complete the data is: rows skipped while loading, and missing fields in the rows kept.
SELECT
    (SELECT skipped FROM load_stats)                                        AS rows_skipped,
    COUNT(*)                                                                AS rows_loaded,
    ROUND(100.0 * SUM(district IS NULL) / COUNT(*), 1)                      AS pct_no_district,
    ROUND(100.0 * SUM(zipcode IS NULL) / COUNT(*), 1)                       AS pct_no_zipcode,
    ROUND(100.0 * SUM(neighborhood IS NULL) / COUNT(*), 1)                  AS pct_no_neighborhood,
    ROUND(100.0 * SUM(channel IS NULL) / COUNT(*), 1)                       AS pct_no_channel
FROM requests;
