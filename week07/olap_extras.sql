-- CE 502 · Practice 7 · Part B: my own queries for the OLAP questions (run after 04_olap.sql)
--   docker exec -i ce502-postgres psql -U postgres -d dwlab < olap_extras.sql
SET search_path = dw;
\pset footer off

\echo '=== Q3: share of each month in 2025 Q4'
SELECT t.month_name, round(sum(f.dollars_sold)) AS dollars,
       round(100 * sum(f.dollars_sold) / sum(sum(f.dollars_sold)) OVER (), 1) AS pct_of_q4
FROM fact_sales f JOIN dim_time t USING (time_key)
WHERE t.year = 2025 AND t.quarter = 'Q4'
GROUP BY t.month, t.month_name ORDER BY t.month;

\echo '=== Q4: how many cells does the slice have (all cities x item types, 2025 Q1)?'
SELECT count(*) AS cells FROM (
  SELECT l.city, i.item_type FROM fact_sales f
  JOIN dim_time t USING (time_key) JOIN dim_location l USING (location_key) JOIN dim_item i USING (item_key)
  WHERE t.year = 2025 AND t.quarter = 'Q1' GROUP BY 1, 2) s;

\echo '=== Q5 check cell: New York, computer, 2025 Q4 (a dice with one value per dimension)'
SELECT round(sum(f.dollars_sold)) AS dollars
FROM fact_sales f
JOIN dim_time t USING (time_key) JOIN dim_location l USING (location_key) JOIN dim_item i USING (item_key)
WHERE t.year = 2025 AND t.quarter = 'Q4' AND l.city = 'New York' AND i.item_type = 'computer';

\echo '=== Q6 for comparison: a plain GROUP BY city, item_type (same numbers, one row per cell)'
SELECT l.city, i.item_type, round(sum(f.dollars_sold) / 1000) AS dollars_k
FROM fact_sales f
JOIN dim_time t USING (time_key) JOIN dim_location l USING (location_key) JOIN dim_item i USING (item_key)
WHERE t.year = 2025
GROUP BY 1, 2 ORDER BY 1, 2;

\echo '=== Q6 rewritten (pivot the other way): item types as rows, cities as columns (2025, dollars in thousands)'
SELECT i.item_type,
       round(sum(f.dollars_sold) FILTER (WHERE l.city = 'Chicago')   / 1000) AS chicago_k,
       round(sum(f.dollars_sold) FILTER (WHERE l.city = 'New York')  / 1000) AS new_york_k,
       round(sum(f.dollars_sold) FILTER (WHERE l.city = 'Toronto')   / 1000) AS toronto_k,
       round(sum(f.dollars_sold) FILTER (WHERE l.city = 'Vancouver') / 1000) AS vancouver_k
FROM fact_sales f
JOIN dim_time t     USING (time_key)
JOIN dim_location l USING (location_key)
JOIN dim_item i     USING (item_key)
WHERE t.year = 2025
GROUP BY i.item_type
ORDER BY i.item_type;

\echo '=== Q9 compared: a full CUBE (item_type, branch_type) has how many rows?'
SELECT count(*) AS rows_full_cube FROM (
  SELECT i.item_type, b.branch_type FROM fact_sales f
  JOIN dim_item i USING (item_key) JOIN dim_branch b USING (branch_key)
  GROUP BY CUBE (i.item_type, b.branch_type)) c;

\echo '=== Q11 at 5,000: the cells that remain'
SELECT t.year, l.city, i.brand, count(*) AS n_lines, round(sum(f.dollars_sold)) AS dollars
FROM fact_sales f
JOIN dim_time t     USING (time_key)
JOIN dim_location l USING (location_key)
JOIN dim_item i     USING (item_key)
GROUP BY CUBE (t.year, l.city, i.brand)
HAVING count(*) >= 5000
ORDER BY n_lines DESC;

\echo '=== Q11: cells per threshold, and per cuboid'
SELECT count(*) AS cells_total,
       count(*) FILTER (WHERE n >= 1000) AS cells_ge_1000,
       count(*) FILTER (WHERE n >= 5000) AS cells_ge_5000
FROM (SELECT count(*) AS n FROM fact_sales f
      JOIN dim_time t USING (time_key) JOIN dim_location l USING (location_key) JOIN dim_item i USING (item_key)
      GROUP BY CUBE (t.year, l.city, i.brand)) c;

SELECT CASE WHEN g_year = 0 THEN 'year ' ELSE '' END || CASE WHEN g_city = 0 THEN 'city ' ELSE '' END
       || CASE WHEN g_brand = 0 THEN 'brand' ELSE '' END AS cuboid,
       count(*) AS cells, count(*) FILTER (WHERE n >= 1000) AS ge_1000, count(*) FILTER (WHERE n >= 5000) AS ge_5000,
       min(n) AS min_lines, max(n) AS max_lines
FROM (SELECT GROUPING(t.year) g_year, GROUPING(l.city) g_city, GROUPING(i.brand) g_brand, count(*) AS n
      FROM fact_sales f
      JOIN dim_time t USING (time_key) JOIN dim_location l USING (location_key) JOIN dim_item i USING (item_key)
      GROUP BY CUBE (t.year, l.city, i.brand)) c
GROUP BY g_year, g_city, g_brand ORDER BY g_year + g_city + g_brand, 1;

\echo '=== Q10: can the materialised view answer "dollars by branch type"? It has no branch column:'
SELECT attname AS column_name FROM pg_attribute WHERE attrelid = 'dw.mv_month_city_type'::regclass AND attnum > 0 ORDER BY attnum;
