"""CE 502 · Practice 8 · Part B: your own query.

Edit the SQL below, then run (from labs/week08):  python python/my_query.py
`trips` and `zones` are views over the Parquet files and the zones CSV, exactly as in 01_duckdb_queries.py.
The example computes the average speed (mph) by hour of day on clean trips. Replace it with your own idea,
for example revenue per mile by borough, or the share of trips over 20 miles per month.
"""
import time

import duckdb

from _paths import TRIP_GLOB, ZONES_CSV, check_data

MY_SQL = """
-- My own query: revenue per mile and trip length by pickup borough and weekday vs weekend (clean trips only).
SELECT z.Borough,
       CASE WHEN dayofweek(t.tpep_pickup_datetime) IN (0, 6) THEN 'weekend' ELSE 'weekday' END AS day_type,
       count(*)                                              AS trips,
       round(avg(t.trip_distance), 2)                        AS avg_miles,
       round(sum(t.total_amount) / sum(t.trip_distance), 2)  AS revenue_per_mile,
       round(100.0 * count(*) FILTER (WHERE t.trip_distance > 20) / count(*), 2) AS pct_over_20_miles
FROM trips t JOIN zones z ON t.PULocationID = z.LocationID
WHERE t.trip_distance > 0 AND t.fare_amount > 0 AND t.passenger_count IS NOT NULL
  AND z.Borough IN ('Manhattan', 'Queens', 'Brooklyn', 'Bronx', 'Staten Island')
GROUP BY 1, 2
ORDER BY revenue_per_mile DESC
"""

if __name__ == "__main__":
    check_data()
    con = duckdb.connect()
    con.sql(f"CREATE VIEW trips AS SELECT * FROM read_parquet('{TRIP_GLOB}')")
    con.sql(f"CREATE VIEW zones AS SELECT * FROM read_csv_auto('{ZONES_CSV}')")
    t0 = time.perf_counter()
    con.sql(MY_SQL).show(max_rows=40)
    print(f"({time.perf_counter() - t0:.2f} s)")
