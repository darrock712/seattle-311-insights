-- Group the city's ~40 request types into six themes, to compare what residents actually
-- report with the design of UrbanNa (a reporting app built around street and infrastructure
-- problems). urbanna_focus = 1 marks the theme UrbanNa was designed for.
-- The theme rules live in the requests_themed view (sql/schema.sql).
SELECT
    theme,
    COUNT(*)                                                       AS requests,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM requests_v), 1) AS pct_of_all,
    ROUND(100.0 * SUM(status_group = 'open') / COUNT(*), 1)        AS pct_open,
    theme = 'Streets and infrastructure'                           AS urbanna_focus
FROM requests_themed
GROUP BY theme
ORDER BY requests DESC, theme;
