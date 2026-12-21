-- SQL answers for all 12 business questions.
-- Depends on 00_clean_orders_view.sql being run first.

-- Q1: delivered orders after cleaning (all 16 weeks).
SELECT 'Q1_delivered_orders' AS q, count(*) AS answer FROM v_orders_clean;

-- Q2: net GMV by city since launch, ranked.
WITH gmv AS (
    SELECT city, sum(gmv) AS gmv FROM v_orders_clean WHERE since_launch GROUP BY city
),
ref AS (
    SELECT city, sum(gmv) AS refund_gmv FROM v_refunds_clean WHERE since_launch GROUP BY city
)
SELECT gmv.city,
       round(gmv.gmv + COALESCE(ref.refund_gmv, 0), 2) AS net_gmv
FROM gmv LEFT JOIN ref USING(city)
ORDER BY net_gmv DESC;

-- Q3: night share (%) of orders since launch.
SELECT round(100.0 * sum(CASE WHEN is_night THEN 1 ELSE 0 END) / count(*), 2) AS night_share_pct
FROM v_orders_clean WHERE since_launch;

-- Q4: AOV night vs day since launch.
SELECT is_night, round(avg(gmv), 2) AS aov
FROM v_orders_clean WHERE since_launch
GROUP BY is_night;

-- Q5: on-time % night vs day since launch.
SELECT is_night,
       round(100.0 * sum(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / count(*), 2) AS on_time_pct
FROM v_orders_clean WHERE since_launch
GROUP BY is_night;

-- Q6: contribution margin per order night vs day since launch.
-- Variable margin = 0.22 * (gmv - discount) + delivery_fee - rider_cost - 7.
-- Fixed night-store cost allocation lives in 02_unit_economics.sql.
WITH enriched AS (
    SELECT o.*,
           r.rider_cost_per_order,
           0.22 * (o.gmv - o.discount) + o.delivery_fee
               - r.rider_cost_per_order - 7.0 AS variable_margin
    FROM v_orders_clean o
    JOIN read_csv_auto('data/raw/cost_rider_by_hour.csv') r ON r.hour = o.hour_ist
    WHERE o.since_launch
)
SELECT is_night, round(avg(variable_margin), 2) AS variable_margin_per_order
FROM enriched GROUP BY is_night;

-- Q7: city with most negative contribution margin per night order (variable only).
WITH enriched AS (
    SELECT o.*,
           r.rider_cost_per_order,
           0.22 * (o.gmv - o.discount) + o.delivery_fee
               - r.rider_cost_per_order - 7.0 AS variable_margin
    FROM v_orders_clean o
    JOIN read_csv_auto('data/raw/cost_rider_by_hour.csv') r ON r.hour = o.hour_ist
    WHERE o.since_launch AND o.is_night
)
SELECT city, round(avg(variable_margin), 2) AS night_margin_per_order
FROM enriched GROUP BY city ORDER BY night_margin_per_order;

-- Q8: night repeat rate: of night customers since launch, what % placed 2+.
WITH per_cust AS (
    SELECT customer_id, count(*) AS n
    FROM v_orders_clean
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT round(100.0 * sum(CASE WHEN n >= 2 THEN 1 ELSE 0 END) / count(*), 2) AS night_repeat_pct,
       count(*) AS n_night_customers,
       sum(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS n_night_repeaters
FROM per_cust;

-- Q9: refund rate (absolute refunded GMV / delivered GMV) night vs day since launch.
WITH gmv AS (
    SELECT is_night, sum(gmv) AS gmv FROM v_orders_clean WHERE since_launch GROUP BY is_night
),
ref AS (
    SELECT is_night, sum(abs(gmv)) AS abs_refund FROM v_refunds_clean WHERE since_launch GROUP BY is_night
)
SELECT gmv.is_night, round(100.0 * ref.abs_refund / gmv.gmv, 2) AS refund_rate_pct
FROM gmv JOIN ref USING(is_night);

-- Q10: duplicate rows removed.
-- From the cleaning pipeline: 1,127 perfect duplicates + 2,558 same-order_id
-- duplicates = 3,685. This is recorded in data/outputs/cleaning_audit.json.
-- The below SQL reproduces the raw count of rows that are in any duplicate group
-- (will be 7,404 before cleaning - includes original rows too).
SELECT count(*) AS rows_in_duplicate_groups
FROM (
    SELECT order_id FROM read_csv_auto('data/raw/orders.csv')
    GROUP BY order_id HAVING count(*) > 1
) dupes
JOIN read_csv_auto('data/raw/orders.csv') USING(order_id);

-- Q11: raw rows stamped in UTC (source_system = 'legacy_pos').
SELECT count(*) AS utc_rows FROM read_csv_auto('data/raw/orders.csv')
WHERE source_system = 'legacy_pos';

-- Q12: experiment night orders per assigned user, lift %.
WITH night_orders AS (
    SELECT customer_id FROM v_orders_clean WHERE since_launch AND is_night
),
assign AS (
    SELECT * FROM read_csv_auto('data/raw/experiment_assignment.csv')
),
per_arm AS (
    SELECT a.experiment_group,
           count(*)::DOUBLE / (SELECT count(*) FROM assign WHERE experiment_group = a.experiment_group)
               AS orders_per_assigned
    FROM night_orders n JOIN assign a USING(customer_id)
    GROUP BY a.experiment_group
)
SELECT experiment_group, round(orders_per_assigned, 4) AS orders_per_assigned_user
FROM per_arm
ORDER BY experiment_group;
