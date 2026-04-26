-- ============================================================
-- sql/05_extract_raw_data.sql
-- ============================================================
-- PrecisionCraft Industries | The Darko Method 2026
-- Schema: manufacturing
--
-- PURPOSE:
--   This is the production extraction query.
--   It joins all six tables in the manufacturing schema into
--   one flat file that the data science team will use to build
--   the defect prediction model.
--
-- REAL SCHEMA TABLES:
--   manufacturing.plants           — plant_id, plant_name, city, country,
--                                    plant_type, capacity_units, employees_count,
--                                    manager, opened_year, is_active
--   manufacturing.products         — product_id, product_code, product_name,
--                                    category, unit_cost, target_price,
--                                    weight_kg, lead_time_days, is_active
--   manufacturing.equipment        — equipment_id, plant_id, equipment_name,
--                                    equipment_type, manufacturer, install_date,
--                                    last_maintenance, next_maintenance,
--                                    status, efficiency_pct
--   manufacturing.production_runs  — run_id, plant_id, product_id, run_date,
--                                    shift, planned_units, actual_units,
--                                    defective_units, efficiency_pct,
--                                    downtime_mins, operator
--   manufacturing.quality_checks   — check_id, run_id, product_id, check_date,
--                                    inspector, sample_size, passed, failed,
--                                    defect_type, severity, action_taken
--   manufacturing.supply_chain     — supply_id, product_id, supplier_name,
--                                    material_name, order_date, delivery_date,
--                                    quantity, unit, unit_cost, total_cost,
--                                    status, quality_grade
--
-- OUTPUT: data/raw-data.csv  (35 columns, aliased for pipeline consistency)
--
-- ALIAS CONVENTIONS:
--   actual_units      -> units_produced      (pipeline standard name)
--   defective_units   -> units_defective     (pipeline standard name)
--   city              -> plant_location      (pipeline standard name)
--   capacity_units    -> plant_capacity      (pipeline standard name)
--   category          -> product_category    (pipeline standard name)
--   last_maintenance  -> last_maintenance_date
--   inspector         -> checked_by
--   severity          -> defect_severity
--
-- PIPELINE POSITION:
--   Run by DataExtractor via SQLQueryRunner.
--   Output — raw-data.csv — is the input to Module 05 ETL.
--
-- HOW TO TEST IN DBEAVER:
--   Run each section individually. Start with Section 1 basics
--   to understand the data, then run Section 5 to verify the
--   extract shape before running python run.py.
-- ============================================================


-- ============================================================
-- SECTION 1: BASICS — Explore each table individually
-- (Run these one at a time in DBeaver)
-- ============================================================

-- 1.1 Preview production runs
SELECT *
FROM manufacturing.production_runs
LIMIT 10;

-- 1.2 Preview quality checks
SELECT *
FROM manufacturing.quality_checks
LIMIT 10;

-- 1.3 Preview equipment
SELECT *
FROM manufacturing.equipment
LIMIT 10;

-- 1.4 Preview all plants
SELECT *
FROM manufacturing.plants
ORDER BY plant_id;

-- 1.5 Preview products
SELECT *
FROM manufacturing.products
ORDER BY product_id;

-- 1.6 Preview supply chain
SELECT *
FROM manufacturing.supply_chain
LIMIT 10;

-- 1.7 Row counts across all six tables
SELECT 'production_runs' AS table_name, COUNT(*) AS row_count
FROM manufacturing.production_runs
UNION ALL
SELECT 'quality_checks',  COUNT(*) FROM manufacturing.quality_checks
UNION ALL
SELECT 'equipment',       COUNT(*) FROM manufacturing.equipment
UNION ALL
SELECT 'plants',          COUNT(*) FROM manufacturing.plants
UNION ALL
SELECT 'products',        COUNT(*) FROM manufacturing.products
UNION ALL
SELECT 'supply_chain',    COUNT(*) FROM manufacturing.supply_chain;

-- 1.8 Distinct shifts
SELECT DISTINCT shift
FROM manufacturing.production_runs
ORDER BY shift;

-- 1.9 Distinct quality check defect types
SELECT DISTINCT defect_type
FROM manufacturing.quality_checks
ORDER BY defect_type;

-- 1.10 Distinct severity levels
SELECT DISTINCT severity
FROM manufacturing.quality_checks
ORDER BY severity;

-- 1.11 Distinct equipment types
SELECT DISTINCT equipment_type
FROM manufacturing.equipment
ORDER BY equipment_type;

-- 1.12 Distinct equipment statuses
SELECT DISTINCT status
FROM manufacturing.equipment
ORDER BY status;

-- 1.13 Distinct product categories
SELECT DISTINCT category
FROM manufacturing.products
ORDER BY category;

-- 1.14 Distinct plant types
SELECT DISTINCT plant_type
FROM manufacturing.plants
ORDER BY plant_type;

-- 1.15 Distinct supply chain statuses
SELECT DISTINCT status
FROM manufacturing.supply_chain
ORDER BY status;

-- 1.16 Distinct supply quality grades
SELECT DISTINCT quality_grade
FROM manufacturing.supply_chain
ORDER BY quality_grade;


-- ============================================================
-- SECTION 2: AGGREGATIONS — Summary statistics
-- ============================================================

-- 2.1 Overall production summary
SELECT
    COUNT(*)                                            AS total_runs,
    SUM(actual_units)                                  AS total_units_produced,
    SUM(defective_units)                               AS total_units_defective,
    SUM(planned_units)                                 AS total_planned_units,
    ROUND(
        SUM(defective_units)::NUMERIC
        / NULLIF(SUM(actual_units), 0) * 100, 2
    )                                                  AS overall_defect_rate_pct,
    ROUND(AVG(efficiency_pct)::NUMERIC, 2)             AS avg_efficiency_pct,
    SUM(downtime_mins)                                 AS total_downtime_mins
FROM manufacturing.production_runs;

-- 2.2 Defect rate and efficiency by plant
SELECT
    pl.plant_name,
    pl.city                                            AS plant_location,
    pl.country,
    COUNT(pr.run_id)                                   AS total_runs,
    SUM(pr.actual_units)                               AS total_units_produced,
    SUM(pr.defective_units)                            AS total_defects,
    ROUND(
        SUM(pr.defective_units)::NUMERIC
        / NULLIF(SUM(pr.actual_units), 0) * 100, 2
    )                                                  AS defect_rate_pct,
    ROUND(AVG(pr.efficiency_pct)::NUMERIC, 2)          AS avg_efficiency_pct
FROM manufacturing.production_runs pr
JOIN manufacturing.plants pl ON pr.plant_id = pl.plant_id
GROUP BY pl.plant_id, pl.plant_name, pl.city, pl.country
ORDER BY defect_rate_pct DESC;

-- 2.3 Defect rate and efficiency by shift
SELECT
    shift,
    COUNT(*)                                           AS total_runs,
    SUM(actual_units)                                  AS total_units_produced,
    SUM(defective_units)                               AS total_defects,
    ROUND(
        SUM(defective_units)::NUMERIC
        / NULLIF(SUM(actual_units), 0) * 100, 2
    )                                                  AS defect_rate_pct,
    ROUND(AVG(efficiency_pct)::NUMERIC, 2)             AS avg_efficiency_pct
FROM manufacturing.production_runs
GROUP BY shift
ORDER BY defect_rate_pct DESC;

-- 2.4 Quality check results summary
SELECT
    SUM(sample_size)                                   AS total_samples_checked,
    SUM(passed)                                        AS total_passed,
    SUM(failed)                                        AS total_failed,
    ROUND(
        SUM(passed)::NUMERIC
        / NULLIF(SUM(sample_size), 0) * 100, 2
    )                                                  AS pass_rate_pct,
    ROUND(
        SUM(failed)::NUMERIC
        / NULLIF(SUM(sample_size), 0) * 100, 2
    )                                                  AS fail_rate_pct
FROM manufacturing.quality_checks;

-- 2.5 Failed units by defect type
SELECT
    defect_type,
    COUNT(*)                                           AS total_checks,
    SUM(failed)                                        AS total_failed_units,
    ROUND(
        SUM(failed)::NUMERIC
        / NULLIF(SUM(SUM(failed)) OVER (), 0) * 100, 2
    )                                                  AS pct_of_total_failures
FROM manufacturing.quality_checks
WHERE defect_type IS NOT NULL
GROUP BY defect_type
ORDER BY total_failed_units DESC;

-- 2.6 Defect rate by product category
SELECT
    p.category                                         AS product_category,
    COUNT(pr.run_id)                                   AS total_runs,
    SUM(pr.actual_units)                               AS total_units_produced,
    SUM(pr.defective_units)                            AS total_defects,
    ROUND(
        SUM(pr.defective_units)::NUMERIC
        / NULLIF(SUM(pr.actual_units), 0) * 100, 2
    )                                                  AS defect_rate_pct
FROM manufacturing.production_runs pr
JOIN manufacturing.products p ON pr.product_id = p.product_id
GROUP BY p.category
ORDER BY defect_rate_pct DESC;

-- 2.7 Monthly production volume
SELECT
    DATE_TRUNC('month', run_date)                      AS month,
    COUNT(*)                                           AS total_runs,
    SUM(actual_units)                                  AS total_units_produced,
    SUM(defective_units)                               AS total_defects,
    ROUND(AVG(efficiency_pct)::NUMERIC, 2)             AS avg_efficiency_pct
FROM manufacturing.production_runs
GROUP BY month
ORDER BY month;

-- 2.8 Average downtime by plant
SELECT
    pl.plant_name,
    ROUND(AVG(pr.downtime_mins)::NUMERIC, 1)           AS avg_downtime_mins,
    SUM(pr.downtime_mins)                              AS total_downtime_mins,
    COUNT(pr.run_id)                                   AS total_runs
FROM manufacturing.production_runs pr
JOIN manufacturing.plants pl ON pr.plant_id = pl.plant_id
GROUP BY pl.plant_id, pl.plant_name
ORDER BY avg_downtime_mins DESC;

-- 2.9 Supply chain summary by product
SELECT
    p.product_name,
    p.category                                         AS product_category,
    COUNT(sc.supply_id)                                AS total_supply_orders,
    SUM(sc.total_cost)                                 AS total_supply_cost,
    ROUND(AVG(sc.unit_cost)::NUMERIC, 2)               AS avg_unit_cost,
    COUNT(CASE WHEN sc.status = 'Delivered' THEN 1 END) AS delivered_orders,
    COUNT(CASE WHEN sc.quality_grade IN ('A','B') THEN 1 END) AS good_quality_orders
FROM manufacturing.supply_chain sc
JOIN manufacturing.products p ON sc.product_id = p.product_id
GROUP BY p.product_id, p.product_name, p.category
ORDER BY total_supply_cost DESC;


-- ============================================================
-- SECTION 3: JOINS — Combined views
-- ============================================================

-- 3.1 Production runs with quality check results
SELECT
    pr.run_id,
    pr.run_date,
    pr.shift,
    pr.planned_units,
    pr.actual_units,
    pr.defective_units,
    pr.efficiency_pct,
    qc.check_id,
    qc.sample_size,
    qc.passed,
    qc.failed,
    qc.defect_type,
    qc.severity,
    qc.inspector,
    qc.action_taken
FROM manufacturing.production_runs pr
JOIN manufacturing.quality_checks qc ON pr.run_id = qc.run_id
ORDER BY pr.run_date DESC
LIMIT 20;

-- 3.2 Production runs with plant and product details
SELECT
    pr.run_id,
    pr.run_date,
    pr.shift,
    pr.actual_units,
    pr.defective_units,
    pr.efficiency_pct,
    pl.plant_name,
    pl.city                                            AS plant_location,
    pl.plant_type,
    p.product_name,
    p.category                                         AS product_category,
    p.unit_cost,
    p.target_price
FROM manufacturing.production_runs pr
JOIN manufacturing.plants pl   ON pr.plant_id   = pl.plant_id
JOIN manufacturing.products p  ON pr.product_id = p.product_id
ORDER BY pr.run_date DESC
LIMIT 20;

-- 3.3 Equipment with plant details and maintenance status
SELECT
    e.equipment_id,
    e.equipment_name,
    e.equipment_type,
    e.manufacturer,
    e.status                                           AS equipment_status,
    e.efficiency_pct                                   AS equipment_efficiency_pct,
    e.install_date,
    e.last_maintenance,
    e.next_maintenance,
    pl.plant_name,
    pl.city                                            AS plant_location
FROM manufacturing.equipment e
JOIN manufacturing.plants pl ON e.plant_id = pl.plant_id
ORDER BY e.last_maintenance ASC;

-- 3.4 Full join — production_runs + quality_checks + plants + products
SELECT
    pr.run_id,
    pr.run_date,
    pr.shift,
    pr.actual_units,
    pr.defective_units,
    pr.efficiency_pct,
    pl.plant_name,
    pl.city                                            AS plant_location,
    p.product_name,
    p.category                                         AS product_category,
    qc.sample_size,
    qc.passed,
    qc.failed,
    qc.defect_type,
    qc.severity,
    qc.action_taken
FROM manufacturing.production_runs pr
JOIN manufacturing.plants pl          ON pr.plant_id   = pl.plant_id
JOIN manufacturing.products p         ON pr.product_id = p.product_id
JOIN manufacturing.quality_checks qc  ON pr.run_id     = qc.run_id
ORDER BY pr.run_date DESC;

-- 3.5 Equipment with highest defect rates on their runs
SELECT
    e.equipment_id,
    e.equipment_name,
    e.equipment_type,
    e.last_maintenance,
    e.status                                           AS equipment_status,
    COUNT(pr.run_id)                                   AS total_runs,
    SUM(pr.defective_units)                            AS total_defects,
    ROUND(
        SUM(pr.defective_units)::NUMERIC
        / NULLIF(SUM(pr.actual_units), 0) * 100, 2
    )                                                  AS defect_rate_pct
FROM manufacturing.equipment e
JOIN manufacturing.production_runs pr ON e.plant_id = pr.plant_id
GROUP BY
    e.equipment_id, e.equipment_name, e.equipment_type,
    e.last_maintenance, e.status
ORDER BY defect_rate_pct DESC;

-- 3.6 Runs with quality failures and full context
SELECT
    pr.run_id,
    pr.run_date,
    pr.shift,
    pr.actual_units,
    pr.defective_units,
    pl.plant_name,
    p.product_name,
    qc.failed,
    qc.defect_type,
    qc.severity,
    qc.action_taken,
    qc.inspector
FROM manufacturing.production_runs pr
JOIN manufacturing.plants pl          ON pr.plant_id   = pl.plant_id
JOIN manufacturing.products p         ON pr.product_id = p.product_id
JOIN manufacturing.quality_checks qc  ON pr.run_id     = qc.run_id
WHERE qc.failed > 0
ORDER BY qc.failed DESC;

-- 3.7 Supply chain matched to production
SELECT
    p.product_name,
    p.category                                         AS product_category,
    sc.supplier_name,
    sc.material_name,
    sc.order_date,
    sc.delivery_date,
    sc.quantity,
    sc.unit,
    sc.total_cost,
    sc.status                                          AS supply_status,
    sc.quality_grade
FROM manufacturing.supply_chain sc
JOIN manufacturing.products p ON sc.product_id = p.product_id
ORDER BY sc.order_date DESC
LIMIT 20;


-- ============================================================
-- SECTION 4: CTEs & WINDOW FUNCTIONS
-- ============================================================

-- 4.1 CTE — Plant performance summary
WITH plant_summary AS (
    SELECT
        pl.plant_id,
        pl.plant_name,
        pl.city                                        AS plant_location,
        pl.country,
        pl.plant_type,
        pl.capacity_units                              AS plant_capacity,
        pl.employees_count,
        COUNT(pr.run_id)                               AS total_runs,
        SUM(pr.actual_units)                           AS total_units_produced,
        SUM(pr.defective_units)                        AS total_defects,
        ROUND(
            SUM(pr.defective_units)::NUMERIC
            / NULLIF(SUM(pr.actual_units), 0) * 100, 2
        )                                              AS defect_rate_pct,
        ROUND(AVG(pr.efficiency_pct)::NUMERIC, 2)      AS avg_efficiency_pct,
        SUM(pr.downtime_mins)                          AS total_downtime_mins
    FROM manufacturing.production_runs pr
    JOIN manufacturing.plants pl ON pr.plant_id = pl.plant_id
    GROUP BY
        pl.plant_id, pl.plant_name, pl.city, pl.country,
        pl.plant_type, pl.capacity_units, pl.employees_count
)
SELECT *
FROM plant_summary
ORDER BY avg_efficiency_pct DESC;

-- 4.2 CTE — Equipment maintenance risk
WITH maintenance_age AS (
    SELECT
        e.equipment_id,
        e.equipment_name,
        e.equipment_type,
        e.manufacturer,
        e.status                                       AS equipment_status,
        e.last_maintenance,
        e.next_maintenance,
        CURRENT_DATE - e.last_maintenance              AS days_since_maintenance,
        e.next_maintenance - CURRENT_DATE              AS days_until_next_maintenance,
        pl.plant_name
    FROM manufacturing.equipment e
    JOIN manufacturing.plants pl ON e.plant_id = pl.plant_id
    WHERE e.last_maintenance IS NOT NULL
)
SELECT *
FROM maintenance_age
ORDER BY days_since_maintenance DESC;

-- 4.3 Window function — Rank runs by efficiency within each plant
SELECT
    pr.run_id,
    pr.run_date,
    pr.shift,
    pl.plant_name,
    pr.efficiency_pct,
    pr.actual_units,
    pr.defective_units,
    RANK() OVER (
        PARTITION BY pr.plant_id
        ORDER BY pr.efficiency_pct DESC
    )                                                  AS efficiency_rank_in_plant
FROM manufacturing.production_runs pr
JOIN manufacturing.plants pl ON pr.plant_id = pl.plant_id
ORDER BY pl.plant_name, efficiency_rank_in_plant;

-- 4.4 Window function — Running total units produced over time
SELECT
    run_date,
    actual_units,
    SUM(actual_units) OVER (ORDER BY run_date)         AS running_total_units,
    SUM(defective_units) OVER (ORDER BY run_date)      AS running_total_defects
FROM manufacturing.production_runs
ORDER BY run_date;

-- 4.5 Window function — Rank products by defect rate within each plant
SELECT
    pl.plant_name,
    p.product_name,
    p.category                                         AS product_category,
    ROUND(
        SUM(pr.defective_units)::NUMERIC
        / NULLIF(SUM(pr.actual_units), 0) * 100, 2
    )                                                  AS defect_rate_pct,
    RANK() OVER (
        PARTITION BY pr.plant_id
        ORDER BY
            SUM(pr.defective_units)::NUMERIC
            / NULLIF(SUM(pr.actual_units), 0) DESC
    )                                                  AS defect_rank_in_plant
FROM manufacturing.production_runs pr
JOIN manufacturing.plants pl   ON pr.plant_id   = pl.plant_id
JOIN manufacturing.products p  ON pr.product_id = p.product_id
GROUP BY
    pr.plant_id, pl.plant_name,
    p.product_id, p.product_name, p.category
ORDER BY pl.plant_name, defect_rank_in_plant;

-- 4.6 CTE + Window — Month-over-month defect rate change
WITH monthly_defects AS (
    SELECT
        DATE_TRUNC('month', run_date)                  AS month,
        SUM(actual_units)                              AS total_units,
        SUM(defective_units)                           AS total_defects,
        ROUND(
            SUM(defective_units)::NUMERIC
            / NULLIF(SUM(actual_units), 0) * 100, 2
        )                                              AS defect_rate_pct
    FROM manufacturing.production_runs
    GROUP BY month
)
SELECT
    month,
    total_units,
    total_defects,
    defect_rate_pct,
    LAG(defect_rate_pct) OVER (ORDER BY month)         AS prev_month_rate,
    ROUND(
        defect_rate_pct
        - LAG(defect_rate_pct) OVER (ORDER BY month), 2
    )                                                  AS rate_change_pct_points
FROM monthly_defects
ORDER BY month;

-- 4.7 CTE + Window — Supply chain cost running total by product
WITH supply_monthly AS (
    SELECT
        DATE_TRUNC('month', order_date)                AS month,
        p.product_name,
        SUM(sc.total_cost)                             AS monthly_cost
    FROM manufacturing.supply_chain sc
    JOIN manufacturing.products p ON sc.product_id = p.product_id
    GROUP BY month, p.product_id, p.product_name
)
SELECT
    month,
    product_name,
    monthly_cost,
    SUM(monthly_cost) OVER (
        PARTITION BY product_name
        ORDER BY month
    )                                                  AS running_cost_for_product
FROM supply_monthly
ORDER BY product_name, month;


-- ============================================================
-- SECTION 5: RAW DATA EXTRACT (produces data/raw-data.csv)
-- ============================================================
-- Joins all six tables into one flat extract.
-- Column aliases follow the pipeline standard naming convention.
-- Intentional NULLs are preserved — Module 05 ETL will clean them.
--
-- COLUMN COUNT: 35
--   From production_runs (8): run_id, run_date, shift, planned_units,
--     units_produced, units_defective, run_efficiency_pct, downtime_mins,
--     operator
--   From plants (6): plant_id, plant_name, plant_location, country,
--     plant_type, plant_capacity
--   From products (6): product_id, product_code, product_name,
--     product_category, unit_cost, target_price
--   From equipment (7): equipment_id, equipment_name, equipment_type,
--     manufacturer, equipment_status, last_maintenance_date,
--     next_maintenance_date
--   From quality_checks (7): check_id, check_date, checked_by,
--     sample_size, passed, failed, defect_type, defect_severity,
--     action_taken   <- NOTE: 9 columns from quality_checks
--   From supply_chain (5): supply_id, supplier_name, supply_status,
--     supply_total_cost, supply_quality_grade
-- ============================================================

SELECT
    -- ── production_runs ──────────────────────────────────────
    pr.run_id,
    pr.run_date,
    pr.shift,
    pr.planned_units,
    pr.actual_units                                    AS units_produced,
    pr.defective_units                                 AS units_defective,
    pr.efficiency_pct                                  AS run_efficiency_pct,
    pr.downtime_mins,
    pr."operator",

    -- ── plants ───────────────────────────────────────────────
    pl.plant_id,
    pl.plant_name,
    pl.city                                            AS plant_location,
    pl.country,
    pl.plant_type,
    pl.capacity_units                                  AS plant_capacity,

    -- ── products ─────────────────────────────────────────────
    p.product_id,
    p.product_code,
    p.product_name,
    p.category                                         AS product_category,
    p.unit_cost,
    p.target_price,

    -- ── equipment (nearest equipment at same plant) ───────────
    e.equipment_id,
    e.equipment_name,
    e.equipment_type,
    e.manufacturer,
    e.status                                           AS equipment_status,
    e.efficiency_pct                                   AS equipment_efficiency_pct,
    e.last_maintenance                                 AS last_maintenance_date,
    e.next_maintenance                                 AS next_maintenance_date,

    -- ── quality_checks ───────────────────────────────────────
    qc.check_id,
    qc.check_date,
    qc.inspector                                       AS checked_by,
    qc.sample_size,
    qc.passed,
    qc.failed,
    qc.defect_type,
    qc.severity                                        AS defect_severity,
    qc.action_taken,

    -- ── supply_chain (most recent supply order for product) ───
    sc.supply_id,
    sc.supplier_name,
    sc.status                                          AS supply_status,
    sc.total_cost                                      AS supply_total_cost,
    sc.quality_grade                                   AS supply_quality_grade

FROM manufacturing.production_runs pr

-- Core joins — every production run has a plant, product, and QC record
JOIN manufacturing.plants pl
    ON pr.plant_id = pl.plant_id

JOIN manufacturing.products p
    ON pr.product_id = p.product_id

JOIN manufacturing.quality_checks qc
    ON pr.run_id = qc.run_id

-- Equipment join — match equipment at the same plant
-- LEFT JOIN: a run is still valid if no equipment record is found
LEFT JOIN manufacturing.equipment e
    ON e.plant_id = pr.plant_id
    AND e.equipment_id = (
        SELECT equipment_id
        FROM manufacturing.equipment
        WHERE plant_id = pr.plant_id
        ORDER BY last_maintenance DESC NULLS LAST
        LIMIT 1
    )

-- Supply chain join — most recent supply order for this product
-- LEFT JOIN: a run is still valid if no supply record exists yet
LEFT JOIN manufacturing.supply_chain sc
    ON sc.product_id = pr.product_id
    AND sc.supply_id = (
        SELECT supply_id
        FROM manufacturing.supply_chain
        WHERE product_id = pr.product_id
        ORDER BY order_date DESC
        LIMIT 1
    )

ORDER BY pr.run_date DESC;