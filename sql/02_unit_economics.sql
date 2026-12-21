-- Full contribution-margin SQL that matches src/metrics.py.
-- Depends on 00_clean_orders_view.sql being run first.
-- The Q6 and Q7 queries here supersede the variable-only versions in
-- 01_question_answers.sql: they add the fixed night-store cost per order,
-- allocated across the night-enabled store-nights since launch.

-- Store-night grid: every night-enabled store x every calendar date since launch,
-- with its order count. A grid cell with zero orders carries an unassigned cost.
CREATE OR REPLACE VIEW v_store_night_grid AS
WITH launch_dates AS (
    SELECT DISTINCT date_ist FROM v_orders_clean WHERE since_launch
),
night_stores AS (
    SELECT store_id, city FROM read_csv_auto('data/raw/stores.csv') WHERE night_enabled
),
grid AS (
    SELECT s.store_id, s.city, d.date_ist FROM night_stores s CROSS JOIN launch_dates d
),
counts AS (
    SELECT store_id, date_ist, count(*) AS n_night_orders
    FROM v_orders_clean
    WHERE since_launch AND is_night
    GROUP BY store_id, date_ist
)
SELECT g.store_id, g.city, g.date_ist,
       COALESCE(c.n_night_orders, 0) AS n_night_orders,
       2300.0 AS fixed_cost,
       CASE WHEN COALESCE(c.n_night_orders, 0) > 0 THEN 2300.0 / c.n_night_orders ELSE 0 END AS per_order_share,
       CASE WHEN COALESCE(c.n_night_orders, 0) = 0 THEN 2300.0 ELSE 0 END AS unassigned_cost
FROM grid g LEFT JOIN counts c USING(store_id, date_ist);

-- Enriched orders view: variable margin + night-store share -> total_margin.
CREATE OR REPLACE VIEW v_orders_enriched AS
SELECT o.*,
       r.rider_cost_per_order,
       0.22 * (o.gmv - o.discount) + o.delivery_fee
           - r.rider_cost_per_order - 7.0 AS variable_margin,
       CASE WHEN o.is_night THEN COALESCE(g.per_order_share, 0) ELSE 0 END AS night_store_cost,
       (0.22 * (o.gmv - o.discount) + o.delivery_fee
           - r.rider_cost_per_order - 7.0
           - CASE WHEN o.is_night THEN COALESCE(g.per_order_share, 0) ELSE 0 END) AS total_margin
FROM v_orders_clean o
JOIN read_csv_auto('data/raw/cost_rider_by_hour.csv') r ON r.hour = o.hour_ist
LEFT JOIN v_store_night_grid g ON g.store_id = o.store_id AND g.date_ist = o.date_ist
WHERE o.since_launch;

-- Q6 (final): contribution margin per order night vs day since launch.
SELECT is_night, round(avg(total_margin), 2) AS margin_per_order
FROM v_orders_enriched GROUP BY is_night;

-- Q7 (final): city with most negative contribution margin per night order.
SELECT city, round(avg(total_margin), 2) AS night_margin_per_order
FROM v_orders_enriched WHERE is_night
GROUP BY city ORDER BY night_margin_per_order;

-- Unassigned fixed cost (store-nights with zero orders).
SELECT round(sum(unassigned_cost), 2) AS total_unassigned_night_fixed_cost
FROM v_store_night_grid;
