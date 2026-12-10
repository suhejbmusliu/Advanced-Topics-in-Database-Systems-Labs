-- CE 502 · Practice 7 · Part C: turn the item dimension into a snowflake.   Name: Suhejb Musliu
--   docker exec -w /kit/labs/week07 ce502-postgres psql -U postgres -d dwlab -f my_snowflake.sql
--
-- Goal: dim_item (item_key, item_name, brand, item_type, supplier)
--   ->  dim_item_sf (item_key, item_name, brand, item_type, supplier_key)  ->  dim_supplier (supplier_key, supplier_name)
-- We build a NEW table dim_item_sf, so the original star (and Q1-Q11) keeps working.
SET search_path = dw;
DROP TABLE IF EXISTS dim_item_sf, dim_supplier;

-- 1. The new dimension table: one row per supplier.
CREATE TABLE dim_supplier (
  supplier_key  serial PRIMARY KEY,
  supplier_name text UNIQUE NOT NULL
);
INSERT INTO dim_supplier (supplier_name)
SELECT DISTINCT supplier FROM dim_item ORDER BY supplier;

-- 2. The snowflaked item dimension: supplier name replaced by supplier_key.
CREATE TABLE dim_item_sf (
  item_key      int  PRIMARY KEY,
  item_name     text NOT NULL,
  brand         text NOT NULL,
  item_type     text NOT NULL,
  supplier_key  int  NOT NULL REFERENCES dim_supplier
);
INSERT INTO dim_item_sf (item_key, item_name, brand, item_type, supplier_key)
SELECT i.item_key, i.item_name, i.brand, i.item_type, s.supplier_key
FROM dim_item i JOIN dim_supplier s ON s.supplier_name = i.supplier;

\echo '=== The two new tables ==='
SELECT * FROM dim_supplier ORDER BY supplier_key;
SELECT count(*) AS items_in_dim_item_sf, count(DISTINCT supplier_key) AS suppliers_used FROM dim_item_sf;

-- 3. The same question on both designs: dollars by supplier, largest first.
\echo '=== Star: dollars by supplier ==='
SELECT i.supplier, round(sum(f.dollars_sold)) AS dollars
FROM fact_sales f JOIN dim_item i USING (item_key)
GROUP BY 1 ORDER BY 2 DESC;

\echo '=== Snowflake: dollars by supplier (two joins: fact -> item -> supplier) ==='
SELECT s.supplier_name AS supplier, round(sum(f.dollars_sold)) AS dollars
FROM fact_sales f
JOIN dim_item_sf i  USING (item_key)
JOIN dim_supplier s USING (supplier_key)
GROUP BY 1 ORDER BY 2 DESC;

\echo '=== Check: the two answers are identical (expect 0 rows in both directions) ==='
(SELECT i.supplier, round(sum(f.dollars_sold)) FROM fact_sales f JOIN dim_item i USING (item_key) GROUP BY 1
 EXCEPT
 SELECT s.supplier_name, round(sum(f.dollars_sold)) FROM fact_sales f JOIN dim_item_sf i USING (item_key)
        JOIN dim_supplier s USING (supplier_key) GROUP BY 1)
UNION ALL
(SELECT s.supplier_name, round(sum(f.dollars_sold)) FROM fact_sales f JOIN dim_item_sf i USING (item_key)
        JOIN dim_supplier s USING (supplier_key) GROUP BY 1
 EXCEPT
 SELECT i.supplier, round(sum(f.dollars_sold)) FROM fact_sales f JOIN dim_item i USING (item_key) GROUP BY 1);

\echo '=== What the snowflake saves: each supplier name is now stored once, not once per item ==='
SELECT (SELECT count(*) FROM dim_item)     AS supplier_names_in_star,
       (SELECT count(*) FROM dim_supplier) AS supplier_names_in_snowflake;
