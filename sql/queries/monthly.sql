-- Requests per complete month, oldest first. The latest month is still in progress, so it is left out.
SELECT month, COUNT(*) AS requests
FROM requests_v
WHERE month < (SELECT substr(MAX(created_at), 1, 7) FROM requests)
GROUP BY month
ORDER BY month;
