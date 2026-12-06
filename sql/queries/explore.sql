-- Data cube behind the interactive "Explore" panel: requests and still-open counts per
-- request type x council district x month. The 12 most reported types keep their name;
-- the rest are grouped as "Other". District 0 means unknown. Complete months only.
WITH ranked AS (
    SELECT request_type,
           ROW_NUMBER() OVER (ORDER BY COUNT(*) DESC, request_type) AS rank
    FROM requests_v
    GROUP BY request_type
)
SELECT
    CASE WHEN k.rank <= 12 THEN r.request_type ELSE 'Other' END  AS request_type,
    COALESCE(r.district, 0)                                       AS district,
    r.month                                                       AS month,
    COUNT(*)                                                      AS requests,
    SUM(r.status_group = 'open')                                  AS still_open
FROM requests_v AS r
JOIN ranked AS k ON k.request_type = r.request_type
WHERE r.month < (SELECT substr(MAX(created_at), 1, 7) FROM requests)
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;
