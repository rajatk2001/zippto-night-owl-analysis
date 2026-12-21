-- Reusable view: clean the raw orders so every downstream query can share it.
-- Policy mirrors src/clean.py:
--   * cities normalised
--   * UTC rows converted to IST via (created_at_utc + 5.5h); app rows are already IST
--   * duplicates by order_id collapsed to first by created_at_ist
--   * test orders dropped
-- The view is scoped to delivered orders only; refunds have their own view.

CREATE OR REPLACE VIEW v_orders_clean AS
WITH raw AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        rider_id,
        CASE lower(trim(city))
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'blr'       THEN 'Bengaluru'
            WHEN 'mumbai'    THEN 'Mumbai'
            WHEN 'bombay'    THEN 'Mumbai'
            WHEN 'gurugram'  THEN 'Gurugram'
            WHEN 'gurgaon'   THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd'       THEN 'Hyderabad'
            ELSE city
        END AS city,
        created_at,
        source_system,
        status,
        gmv,
        discount,
        delivery_fee,
        promo_code,
        promised_minutes,
        delivered_minutes,
        is_test,
        CASE
            WHEN source_system = 'legacy_pos'
                THEN (CAST(strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') AS TIMESTAMP) + INTERVAL 5 HOUR + INTERVAL 30 MINUTE)
            ELSE CAST(strptime(created_at, '%Y-%m-%d %H:%M:%S') AS TIMESTAMP)
        END AS created_at_ist
    FROM read_csv_auto('data/raw/orders.csv', types={'created_at': 'VARCHAR'})
    WHERE is_test = false
),
deduped AS (
    SELECT * EXCLUDE (rn) FROM (
        SELECT *,
               row_number() OVER (PARTITION BY order_id ORDER BY created_at_ist) AS rn
        FROM (SELECT DISTINCT * FROM raw)
    )
    WHERE rn = 1
)
SELECT
    *,
    EXTRACT(HOUR FROM created_at_ist) AS hour_ist,
    CAST(created_at_ist AS DATE)       AS date_ist,
    (EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3) AS is_night,
    (created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS since_launch
FROM deduped
WHERE status = 'DELIVERED';

CREATE OR REPLACE VIEW v_refunds_clean AS
WITH raw AS (
    SELECT
        order_id, customer_id, store_id,
        CASE lower(trim(city))
            WHEN 'bangalore' THEN 'Bengaluru'  WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'blr' THEN 'Bengaluru'        WHEN 'mumbai' THEN 'Mumbai'
            WHEN 'bombay' THEN 'Mumbai'        WHEN 'gurugram' THEN 'Gurugram'
            WHEN 'gurgaon' THEN 'Gurugram'     WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd' THEN 'Hyderabad'        ELSE city
        END AS city,
        created_at, source_system, status, gmv, discount, delivery_fee,
        CASE
            WHEN source_system = 'legacy_pos'
                THEN (CAST(strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') AS TIMESTAMP) + INTERVAL 5 HOUR + INTERVAL 30 MINUTE)
            ELSE CAST(strptime(created_at, '%Y-%m-%d %H:%M:%S') AS TIMESTAMP)
        END AS created_at_ist
    FROM read_csv_auto('data/raw/orders.csv', types={'created_at': 'VARCHAR'})
    WHERE is_test = false AND status = 'REFUNDED'
),
deduped AS (
    SELECT * EXCLUDE(rn) FROM (
        SELECT *, row_number() OVER (PARTITION BY order_id ORDER BY created_at_ist) AS rn
        FROM (SELECT DISTINCT * FROM raw)
    ) WHERE rn = 1
)
SELECT *,
       EXTRACT(HOUR FROM created_at_ist) AS hour_ist,
       (EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3) AS is_night,
       (created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS since_launch
FROM deduped;
