# ================================================================
# src/query_runner.py
# ================================================================
# PrecisionCraft Industries
# The Darko Method 2026
#
# CONTEXT:
#   We wrote SQL in .sql files targeting the manufacturing schema.
#   Now we need to EXECUTE those queries from Python and get back
#   pandas DataFrames we can work with in the rest of the pipeline.
#
# THE ANALOGY:
#   Think of SQLQueryRunner as a factory floor supervisor.
#   You hand it a work order (a SQL query string).
#   It sends that order to the PostgreSQL database.
#   PostgreSQL retrieves the records from the shop floor.
#   SQLQueryRunner packages those records as a DataFrame.
#
# KEY pandas FUNCTION: pd.read_sql()
#   pd.read_sql(sql_string, engine) executes SQL and returns a DataFrame.
#   This is what powers every Python + database workflow.
#
# WHY A CLASS AND NOT JUST pd.read_sql() DIRECTLY?
#   The class adds:
#     - Error handling  (what if the query fails?)
#     - Logging         (track what ran and when)
#     - Timing          (how long did each query take in milliseconds?)
#     - Audit history   (self.history — every run recorded as a dict)
#     - File loading    (run SQL straight from .sql files via run_file)
#   These extras make it production-grade rather than just a script.
#
# REAL SCHEMA COLUMNS USED IN THIS FILE:
#   production_runs : run_id, plant_id, product_id, run_date, shift,
#                     planned_units, actual_units, defective_units,
#                     efficiency_pct, downtime_mins, operator
#   quality_checks  : check_id, run_id, product_id, check_date, inspector,
#                     sample_size, passed, failed, defect_type, severity,
#                     action_taken
#   equipment       : equipment_id, plant_id, equipment_name, equipment_type,
#                     manufacturer, install_date, last_maintenance,
#                     next_maintenance, status, efficiency_pct
#   plants          : plant_id, plant_name, city, country, plant_type,
#                     capacity_units, employees_count, manager, opened_year,
#                     is_active
#   products        : product_id, product_code, product_name, category,
#                     unit_cost, target_price, weight_kg, lead_time_days,
#                     is_active
#   supply_chain    : supply_id, product_id, supplier_name, material_name,
#                     order_date, delivery_date, quantity, unit, unit_cost,
#                     total_cost, status, quality_grade
# ================================================================

import sys, pathlib, time

# ── make project root importable from any working directory ────
_root = pathlib.Path(__file__).resolve().parent
while not (_root / "config.py").exists() and _root != _root.parent:
    _root = _root.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import pandas as pd
from config import engine, DB_AVAILABLE, SQL_DIR, SCHEMA, logger


class SQLQueryRunner:
    """
    Executes SQL queries against the Supabase / PostgreSQL database with error handling.
    Returns results as pandas DataFrames.

    All queries target the 'manufacturing' schema which contains:
        production_runs, quality_checks, equipment, plants,
        products, supply_chain

    Attributes
    ----------
    schema   str           the configured schema name ('manufacturing')
    history  list[dict]    audit log of every query run this session
                           each entry: {sql_preview, rows, cols, duration_ms, status}
    """

    def __init__(self):
        self.schema  = SCHEMA
        self.history = []
        logger.info(f"SQLQueryRunner ready — schema: {self.schema} | db_available: {DB_AVAILABLE}")

    # ================================================================
    # LAYER 2 — CORE EXECUTION
    # All other methods delegate here.
    # ================================================================

    def run(self, sql: str, params: dict = None) -> pd.DataFrame:
        """
        Execute a SQL query string and return results as a DataFrame.

        Args:
            sql     SQL query to execute. Use {schema} as a placeholder
                    for the schema name — it is substituted automatically.
            params  optional dict for parameterised queries.

        Returns:
            pd.DataFrame — always. Empty DataFrame on failure, never None.
        """
        if not DB_AVAILABLE or engine is None:
            logger.warning("[SQL] Database not available — returning empty DataFrame.")
            return pd.DataFrame()

        sql = sql.replace("{schema}", self.schema)
        start_time = time.time()

        try:
            df = pd.read_sql(sql, engine, params=params)
            duration_ms = round((time.time() - start_time) * 1000, 1)

            self.history.append({
                "sql_preview": sql[:80].strip(),
                "rows":        len(df),
                "cols":        len(df.columns),
                "duration_ms": duration_ms,
                "status":      "success",
            })
            logger.info(
                f"[SQL] Query complete — "
                f"{len(df):,} rows x {len(df.columns)} cols | {duration_ms} ms"
            )
            return df

        except Exception as e:
            self.history.append({
                "sql_preview": sql[:80].strip(),
                "rows":        0,
                "cols":        0,
                "duration_ms": round((time.time() - start_time) * 1000, 1),
                "status":      f"error: {str(e)[:100]}",
            })
            logger.error(f"[SQL] Query failed: {e}")
            return pd.DataFrame()

    # ================================================================
    # LAYER 3 — FILE WRAPPER
    # ================================================================

    def run_file(self, filename: str) -> pd.DataFrame:
        """
        Load a .sql file from the sql/ directory and execute it.

        Args:
            filename   e.g. "05_extract_raw_data.sql"

        Returns:
            pd.DataFrame with query results.
        """
        sql_path = SQL_DIR / filename
        if not sql_path.exists():
            logger.error(f"[SQL] File not found: {sql_path}")
            return pd.DataFrame()
        logger.info(f"[SQL] Loading: {filename}")
        return self.run(sql_path.read_text(encoding="utf-8"))

    # ================================================================
    # LAYER 4 — DOMAIN DEMO METHODS
    # Mirror the four SQL sections. All queries use real column names.
    # ================================================================

    def demo_basics(self) -> None:
        """
        Section 1 — Explore each table.
        Row counts and distinct categorical values across all six tables.
        """
        demos = [
            (
                "Row counts across all six tables",
                f"""
                SELECT 'production_runs' AS table_name, COUNT(*) AS row_count
                FROM {self.schema}.production_runs
                UNION ALL
                SELECT 'quality_checks',  COUNT(*) FROM {self.schema}.quality_checks
                UNION ALL
                SELECT 'equipment',       COUNT(*) FROM {self.schema}.equipment
                UNION ALL
                SELECT 'plants',          COUNT(*) FROM {self.schema}.plants
                UNION ALL
                SELECT 'products',        COUNT(*) FROM {self.schema}.products
                UNION ALL
                SELECT 'supply_chain',    COUNT(*) FROM {self.schema}.supply_chain
                """,
            ),
            (
                "Distinct shifts",
                f"SELECT DISTINCT shift FROM {self.schema}.production_runs ORDER BY shift",
            ),
            (
                "Distinct defect types",
                f"""
                SELECT DISTINCT defect_type
                FROM {self.schema}.quality_checks
                WHERE defect_type IS NOT NULL
                ORDER BY defect_type
                """,
            ),
            (
                "Distinct severity levels",
                f"""
                SELECT DISTINCT severity
                FROM {self.schema}.quality_checks
                WHERE severity IS NOT NULL
                ORDER BY severity
                """,
            ),
            (
                "Distinct equipment types and statuses",
                f"""
                SELECT DISTINCT equipment_type, status
                FROM {self.schema}.equipment
                ORDER BY equipment_type, status
                """,
            ),
            (
                "All plants",
                f"""
                SELECT plant_id, plant_name, city, country, plant_type,
                       capacity_units, employees_count, is_active
                FROM {self.schema}.plants
                ORDER BY plant_id
                """,
            ),
            (
                "Distinct supply chain statuses and quality grades",
                f"""
                SELECT DISTINCT status, quality_grade
                FROM {self.schema}.supply_chain
                ORDER BY status, quality_grade
                """,
            ),
        ]

        for title, sql in demos:
            print(f"\n── {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    def demo_aggregation(self) -> None:
        """
        Section 2 — Aggregations.
        Defect rates and efficiency metrics using real column names:
        actual_units, defective_units, efficiency_pct, downtime_mins.
        """
        queries = [
            (
                "Overall production summary",
                f"""
                SELECT
                    COUNT(*)                                    AS total_runs,
                    SUM(actual_units)                          AS total_units_produced,
                    SUM(planned_units)                         AS total_planned_units,
                    SUM(defective_units)                       AS total_units_defective,
                    ROUND(
                        SUM(defective_units)::NUMERIC
                        / NULLIF(SUM(actual_units), 0) * 100, 2
                    )                                          AS overall_defect_rate_pct,
                    ROUND(AVG(efficiency_pct)::NUMERIC, 2)     AS avg_efficiency_pct,
                    SUM(downtime_mins)                         AS total_downtime_mins
                FROM {self.schema}.production_runs
                """,
            ),
            (
                "Defect rate and efficiency by plant",
                f"""
                SELECT
                    pl.plant_name,
                    pl.city                                    AS plant_location,
                    COUNT(pr.run_id)                           AS total_runs,
                    SUM(pr.actual_units)                       AS total_units_produced,
                    SUM(pr.defective_units)                    AS total_defects,
                    ROUND(
                        SUM(pr.defective_units)::NUMERIC
                        / NULLIF(SUM(pr.actual_units), 0) * 100, 2
                    )                                          AS defect_rate_pct,
                    ROUND(AVG(pr.efficiency_pct)::NUMERIC, 2)  AS avg_efficiency_pct
                FROM {self.schema}.production_runs pr
                JOIN {self.schema}.plants pl ON pr.plant_id = pl.plant_id
                GROUP BY pl.plant_id, pl.plant_name, pl.city
                ORDER BY defect_rate_pct DESC
                """,
            ),
            (
                "Defect rate and efficiency by shift",
                f"""
                SELECT
                    shift,
                    COUNT(*)                                    AS total_runs,
                    SUM(actual_units)                          AS total_units_produced,
                    SUM(defective_units)                       AS total_defects,
                    ROUND(
                        SUM(defective_units)::NUMERIC
                        / NULLIF(SUM(actual_units), 0) * 100, 2
                    )                                          AS defect_rate_pct,
                    ROUND(AVG(efficiency_pct)::NUMERIC, 2)     AS avg_efficiency_pct
                FROM {self.schema}.production_runs
                GROUP BY shift
                ORDER BY defect_rate_pct DESC
                """,
            ),
            (
                "Quality check pass/fail summary",
                f"""
                SELECT
                    SUM(sample_size)                           AS total_samples,
                    SUM(passed)                                AS total_passed,
                    SUM(failed)                                AS total_failed,
                    ROUND(
                        SUM(passed)::NUMERIC
                        / NULLIF(SUM(sample_size), 0) * 100, 2
                    )                                          AS pass_rate_pct
                FROM {self.schema}.quality_checks
                """,
            ),
            (
                "Monthly production volume",
                f"""
                SELECT
                    DATE_TRUNC('month', run_date)               AS month,
                    COUNT(*)                                    AS total_runs,
                    SUM(actual_units)                          AS total_units_produced,
                    SUM(defective_units)                       AS total_defects
                FROM {self.schema}.production_runs
                GROUP BY month
                ORDER BY month
                """,
            ),
        ]

        for title, sql in queries:
            print(f"\n── {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    def demo_joins(self) -> None:
        """
        Section 3 — Joins.
        Combines production_runs with quality_checks, equipment,
        plants, products, and supply_chain using real FK relationships.
        """
        queries = [
            (
                "Production runs with quality check results (top 15)",
                f"""
                SELECT
                    pr.run_id,
                    pr.run_date,
                    pr.shift,
                    pr.actual_units,
                    pr.defective_units,
                    pr.efficiency_pct,
                    qc.sample_size,
                    qc.passed,
                    qc.failed,
                    qc.defect_type,
                    qc.severity,
                    qc.inspector,
                    qc.action_taken
                FROM {self.schema}.production_runs pr
                JOIN {self.schema}.quality_checks qc ON pr.run_id = qc.run_id
                ORDER BY pr.run_date DESC
                LIMIT 15
                """,
            ),
            (
                "Full join — runs + quality + plants + products (top 10)",
                f"""
                SELECT
                    pr.run_id,
                    pr.run_date,
                    pr.shift,
                    pr.actual_units,
                    pr.defective_units,
                    pr.efficiency_pct,
                    pl.plant_name,
                    pl.city                            AS plant_location,
                    p.product_name,
                    p.category                         AS product_category,
                    qc.passed,
                    qc.failed,
                    qc.defect_type,
                    qc.severity
                FROM {self.schema}.production_runs pr
                JOIN {self.schema}.plants pl          ON pr.plant_id   = pl.plant_id
                JOIN {self.schema}.products p         ON pr.product_id = p.product_id
                JOIN {self.schema}.quality_checks qc  ON pr.run_id     = qc.run_id
                ORDER BY pr.run_date DESC
                LIMIT 10
                """,
            ),
            (
                "Equipment maintenance status by plant",
                f"""
                SELECT
                    e.equipment_name,
                    e.equipment_type,
                    e.manufacturer,
                    e.status                           AS equipment_status,
                    e.last_maintenance,
                    e.next_maintenance,
                    pl.plant_name
                FROM {self.schema}.equipment e
                JOIN {self.schema}.plants pl ON e.plant_id = pl.plant_id
                ORDER BY e.last_maintenance ASC
                LIMIT 15
                """,
            ),
            (
                "Runs with quality failures and full context",
                f"""
                SELECT
                    pr.run_id,
                    pr.run_date,
                    pl.plant_name,
                    p.product_name,
                    qc.failed,
                    qc.defect_type,
                    qc.severity,
                    qc.action_taken
                FROM {self.schema}.production_runs pr
                JOIN {self.schema}.plants pl          ON pr.plant_id   = pl.plant_id
                JOIN {self.schema}.products p         ON pr.product_id = p.product_id
                JOIN {self.schema}.quality_checks qc  ON pr.run_id     = qc.run_id
                WHERE qc.failed > 0
                ORDER BY qc.failed DESC
                LIMIT 10
                """,
            ),
        ]

        for title, sql in queries:
            print(f"\n── {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    def demo_window_functions(self) -> None:
        """
        Section 4 — CTEs and window functions.
        Ranks production runs by efficiency within each plant using
        real column names: actual_units, defective_units, efficiency_pct.
        """
        queries = [
            (
                "CTE — Plant performance summary",
                f"""
                WITH plant_summary AS (
                    SELECT
                        pl.plant_id,
                        pl.plant_name,
                        pl.city                                AS plant_location,
                        COUNT(pr.run_id)                       AS total_runs,
                        SUM(pr.actual_units)                   AS total_units_produced,
                        SUM(pr.defective_units)                AS total_defects,
                        ROUND(
                            SUM(pr.defective_units)::NUMERIC
                            / NULLIF(SUM(pr.actual_units), 0) * 100, 2
                        )                                      AS defect_rate_pct,
                        ROUND(AVG(pr.efficiency_pct)::NUMERIC, 2) AS avg_efficiency_pct,
                        SUM(pr.downtime_mins)                  AS total_downtime_mins
                    FROM {self.schema}.production_runs pr
                    JOIN {self.schema}.plants pl ON pr.plant_id = pl.plant_id
                    GROUP BY pl.plant_id, pl.plant_name, pl.city
                )
                SELECT * FROM plant_summary ORDER BY avg_efficiency_pct DESC
                """,
            ),
            (
                "Window function — Rank runs by efficiency within each plant (top 20)",
                f"""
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
                    ) AS efficiency_rank_in_plant
                FROM {self.schema}.production_runs pr
                JOIN {self.schema}.plants pl ON pr.plant_id = pl.plant_id
                ORDER BY pl.plant_name, efficiency_rank_in_plant
                LIMIT 20
                """,
            ),
            (
                "CTE — Equipment maintenance risk (days since last maintenance)",
                f"""
                WITH maintenance_age AS (
                    SELECT
                        e.equipment_name,
                        e.equipment_type,
                        e.status                               AS equipment_status,
                        e.last_maintenance,
                        e.next_maintenance,
                        CURRENT_DATE - e.last_maintenance      AS days_since_maintenance,
                        pl.plant_name
                    FROM {self.schema}.equipment e
                    JOIN {self.schema}.plants pl ON e.plant_id = pl.plant_id
                    WHERE e.last_maintenance IS NOT NULL
                )
                SELECT * FROM maintenance_age ORDER BY days_since_maintenance DESC
                LIMIT 10
                """,
            ),
            (
                "CTE + Window — Month-over-month defect rate change",
                f"""
                WITH monthly_defects AS (
                    SELECT
                        DATE_TRUNC('month', run_date)           AS month,
                        ROUND(
                            SUM(defective_units)::NUMERIC
                            / NULLIF(SUM(actual_units), 0) * 100, 2
                        )                                       AS defect_rate_pct
                    FROM {self.schema}.production_runs
                    GROUP BY month
                )
                SELECT
                    month,
                    defect_rate_pct,
                    LAG(defect_rate_pct) OVER (ORDER BY month)  AS prev_month_rate,
                    ROUND(
                        defect_rate_pct
                        - LAG(defect_rate_pct) OVER (ORDER BY month), 2
                    )                                           AS rate_change
                FROM monthly_defects
                ORDER BY month
                """,
            ),
        ]

        for title, sql in queries:
            print(f"\n── {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    # ================================================================
    # DUNDER METHODS
    # ================================================================

    def __str__(self) -> str:
        return (
            f"SQLQueryRunner("
            f"schema={self.schema!r}, "
            f"queries_run={len(self.history)})"
        )

    def __repr__(self) -> str:
        return f"SQLQueryRunner(schema={self.schema!r})"