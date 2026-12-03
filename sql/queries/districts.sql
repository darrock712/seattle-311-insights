-- Requests per council district, with each district's most common request type.
WITH per_type AS (
    SELECT district, request_type, COUNT(*) AS n,
           ROW_NUMBER() OVER (PARTITION BY district ORDER BY COUNT(*) DESC, request_type) AS rank
    FROM requests_v
    WHERE district IS NOT NULL
    GROUP BY district, request_type
)
SELECT
    d.district,
    COUNT(*)        AS requests,
    t.request_type  AS top_type,
    t.n             AS top_type_requests
FROM requests_v AS d
JOIN per_type AS t ON t.district = d.district AND t.rank = 1
WHERE d.district IS NOT NULL
GROUP BY d.district
ORDER BY requests DESC;
