-- Group the city's ~40 request types into six themes, to compare what residents actually
-- report with the design of UrbanNa (a reporting app built around street and infrastructure
-- problems). urbanna_focus = 1 marks the theme UrbanNa was designed for.
WITH themed AS (
    SELECT
        status_group,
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
    FROM requests_v
)
SELECT
    theme,
    COUNT(*)                                                       AS requests,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM requests_v), 1) AS pct_of_all,
    ROUND(100.0 * SUM(status_group = 'open') / COUNT(*), 1)        AS pct_open,
    theme = 'Streets and infrastructure'                           AS urbanna_focus
FROM themed
GROUP BY theme
ORDER BY requests DESC, theme;
