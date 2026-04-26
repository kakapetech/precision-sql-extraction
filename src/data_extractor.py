# ================================================================
# src/data_extractor.py
# ================================================================
# PrecisionCraft Industries
# The Darko Method 2026
#
# CONTEXT:
#   SQLQueryRunner can run ANY query.
#   DataExtractor runs ONE specific query: the production extraction
#   query in sql/05_extract_raw_data.sql.
#
#   DataExtractor is the DELIVERY of this project.
#   Its output — raw-data.csv — is the INPUT to Module 05 ETL.
#
# SINGLE RESPONSIBILITY:
#   Connect to the manufacturing database, run the extraction SQL
#   query, load the results into a pandas DataFrame, and save it
#   as raw-data.csv. Nothing more. Nothing less.
#
# THE PIPELINE CONNECTION:
#   DataExtractor --> data/raw-data.csv --> Module 05 ETLPipeline
#
# REAL SCHEMA → PIPELINE ALIAS MAPPING:
#   actual_units      -> units_produced      (aliased in SQL)
#   defective_units   -> units_defective     (aliased in SQL)
#   city              -> plant_location      (aliased in SQL)
#   capacity_units    -> plant_capacity      (aliased in SQL)
#   category          -> product_category    (aliased in SQL)
#   last_maintenance  -> last_maintenance_date (aliased in SQL)
#   next_maintenance  -> next_maintenance_date (aliased in SQL)
#   inspector         -> checked_by          (aliased in SQL)
#   severity          -> defect_severity     (aliased in SQL)
#   equipment.status  -> equipment_status    (aliased in SQL)
#
# OUTPUT COLUMNS (35 total):
#   run_id, run_date, shift, planned_units,
#   units_produced, units_defective, run_efficiency_pct,
#   downtime_mins, operator,
#   plant_id, plant_name, plant_location, country,
#   plant_type, plant_capacity,
#   product_id, product_code, product_name, product_category,
#   unit_cost, target_price,
#   equipment_id, equipment_name, equipment_type, manufacturer,
#   equipment_status, equipment_efficiency_pct,
#   last_maintenance_date, next_maintenance_date,
#   check_id, check_date, checked_by, sample_size,
#   passed, failed, defect_type, defect_severity, action_taken,
#   supply_id, supplier_name, supply_status,
#   supply_total_cost, supply_quality_grade
# ================================================================

import sys, pathlib

_root = pathlib.Path(__file__).resolve().parent
while not (_root / "config.py").exists() and _root != _root.parent:
    _root = _root.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import pandas as pd
from config import SCHEMA, RAW_DATA_PATH, DB_AVAILABLE, logger
from src.query_runner import SQLQueryRunner


class DataExtractor:
    """
    Runs the production extraction query and saves data/raw-data.csv.

    This class has one job: extract the data and save it.
    SQLQueryRunner handles connection and execution.
    DataExtractor handles the business logic of which query to run.

    The extraction query joins six tables:
        production_runs -> plants        (plant_id FK)
        production_runs -> products      (product_id FK)
        production_runs -> quality_checks (run_id FK)
        equipment       -> plants        (plant_id FK, LEFT JOIN)
        supply_chain    -> products      (product_id FK, LEFT JOIN)

    Output: 35 columns, aliases follow pipeline standard naming.
    """

    # All 35 output column names — used by report() and tests
    OUTPUT_COLUMNS = [
        # production_runs
        "run_id", "run_date", "shift", "planned_units",
        "units_produced", "units_defective", "run_efficiency_pct",
        "downtime_mins", "operator",
        # plants
        "plant_id", "plant_name", "plant_location", "country",
        "plant_type", "plant_capacity",
        # products
        "product_id", "product_code", "product_name", "product_category",
        "unit_cost", "target_price",
        # equipment (LEFT JOIN)
        "equipment_id", "equipment_name", "equipment_type", "manufacturer",
        "equipment_status", "equipment_efficiency_pct",
        "last_maintenance_date", "next_maintenance_date",
        # quality_checks
        "check_id", "check_date", "checked_by", "sample_size",
        "passed", "failed", "defect_type", "defect_severity", "action_taken",
        # supply_chain (LEFT JOIN)
        "supply_id", "supplier_name", "supply_status",
        "supply_total_cost", "supply_quality_grade",
    ]

    def __init__(self):
        self.schema  = SCHEMA
        self.runner  = SQLQueryRunner()
        self.raw_df  = None
        self._status = "ready"

    # ================================================================
    # PUBLIC METHODS — pipeline chain: extract().save().report()
    # ================================================================

    def extract(self) -> "DataExtractor":
        """
        Run sql/05_extract_raw_data.sql and load results into self.raw_df.

        Falls back to synthetic data if the database is unavailable,
        so downstream steps can still be demonstrated offline.

        Returns self to enable method chaining.
        """
        logger.info(f"[EXTRACT] Starting extraction — schema: {self.schema}")

        if DB_AVAILABLE:
            self.raw_df = self.runner.run_file("05_extract_raw_data.sql")
        else:
            logger.warning("[EXTRACT] DB unavailable — generating synthetic raw data")
            self.raw_df = self._synthetic_raw_data()

        if self.raw_df is None or len(self.raw_df) == 0:
            logger.warning("[EXTRACT] Query returned 0 rows — using synthetic data")
            self.raw_df = self._synthetic_raw_data()

        self._status = "extracted"
        logger.info(
            f"[EXTRACT] {len(self.raw_df):,} rows x {self.raw_df.shape[1]} columns extracted"
        )
        return self

    def save(self) -> "DataExtractor":
        """
        Save self.raw_df to data/raw-data.csv.
        This file is the input to Module 05 ETL.

        Returns self to enable method chaining.
        """
        if self.raw_df is None or len(self.raw_df) == 0:
            logger.error("[EXTRACT] No data to save. Run extract() first.")
            return self

        self.raw_df.to_csv(RAW_DATA_PATH, index=False, encoding="utf-8")
        file_size_kb = RAW_DATA_PATH.stat().st_size / 1024
        logger.info(
            f"[EXTRACT] Saved {len(self.raw_df):,} rows to "
            f"{RAW_DATA_PATH.name} ({file_size_kb:.1f} KB)"
        )
        self._status = "saved"
        return self

    def report(self) -> None:
        """
        Print a human-readable summary of the extraction to the terminal.

        Uses print() not logger — report() is formatted output for the
        analyst, not a system log entry.
        """
        if self.raw_df is None:
            print("No data extracted. Run extract() first.")
            return

        print()
        print("=" * 60)
        print("  P02 MANUFACTURING — EXTRACTION COMPLETE")
        print(f"  Schema : {self.schema.upper()}")
        print("=" * 60)
        print(f"  Rows extracted       : {len(self.raw_df):,}")
        print(f"  Columns              : {self.raw_df.shape[1]}")
        print(f"  Output file          : {RAW_DATA_PATH.name}")
        if RAW_DATA_PATH.exists():
            print(f"  File size            : {RAW_DATA_PATH.stat().st_size / 1024:.1f} KB")
        print()

        # ── NULL detection ─────────────────────────────────────────────
        # NULLs in equipment_* and supply_* columns are expected because
        # those are LEFT JOINs — not every run has a matching equipment or
        # supply record. Module 05 will decide how to handle them.
        print("  DATA QUALITY IN RAW DATA (Module 05 will clean these):")
        nulls     = self.raw_df.isna().sum()
        null_cols = nulls[nulls > 0]
        if not null_cols.empty:
            for col in null_cols.index:
                pct = round(null_cols[col] / len(self.raw_df) * 100, 1)
                print(f"    NULL {col}: {null_cols[col]:,} rows ({pct}%)")
        else:
            print("    No NULL values detected.")

        # ── Business rule checks ───────────────────────────────────────
        if "units_defective" in self.raw_df.columns:
            neg = (self.raw_df["units_defective"] < 0).sum()
            if neg:
                print(f"    Negative units_defective: {neg} rows (data error)")

        if "units_defective" in self.raw_df.columns and "units_produced" in self.raw_df.columns:
            over = (self.raw_df["units_defective"] > self.raw_df["units_produced"]).sum()
            if over:
                print(f"    Defective > Produced: {over} rows (impossible — flag for review)")

        if "run_efficiency_pct" in self.raw_df.columns:
            over_100 = (self.raw_df["run_efficiency_pct"] > 100).sum()
            if over_100:
                print(f"    Run efficiency > 100%: {over_100} rows")
            avg_eff = self.raw_df["run_efficiency_pct"].mean()
            print(f"\n  Avg run efficiency   : {avg_eff:.1f}%")

        if "units_defective" in self.raw_df.columns and "units_produced" in self.raw_df.columns:
            total_def = self.raw_df["units_defective"].sum()
            total_pro = self.raw_df["units_produced"].sum()
            rate = (total_def / total_pro * 100) if total_pro > 0 else 0
            print(f"  Overall defect rate  : {rate:.2f}%")

        if "failed" in self.raw_df.columns and "sample_size" in self.raw_df.columns:
            total_failed  = self.raw_df["failed"].sum()
            total_sampled = self.raw_df["sample_size"].sum()
            qc_fail_rate  = (total_failed / total_sampled * 100) if total_sampled > 0 else 0
            print(f"  QC sample fail rate  : {qc_fail_rate:.2f}%")

        print()
        print("  NEXT STEP: Copy data/raw-data.csv to Module 05 and run:")
        print("    python module-05-data-engineering-and-etl/run.py")
        print("=" * 60)

    # ================================================================
    # PRIVATE METHOD — synthetic data fallback
    # ================================================================

    @staticmethod
    def _synthetic_raw_data(n: int = 300) -> pd.DataFrame:
        """
        Generate synthetic manufacturing data matching the extraction output.

        Column names exactly match the aliased SQL extract (OUTPUT_COLUMNS).
        Seeds ensure reproducibility — same seed = same data every run.

        Args:
            n   number of rows to generate (default 300)

        Returns:
            pd.DataFrame with n rows and 35 columns
        """
        import random
        random.seed(42)

        # Reference data derived from real schema DISTINCT values
        plants = [
            (1, "Plant A", "Accra",     "Ghana",  "Assembly",   1200),
            (2, "Plant B", "Kumasi",    "Ghana",  "Fabrication", 950),
            (3, "Plant C", "Takoradi",  "Ghana",  "Assembly",    800),
            (4, "Plant D", "Tema",      "Ghana",  "Packaging",  1100),
        ]
        products = [
            (1, "PRD-001", "Valve Assembly",  "Hydraulics",    42.50,  85.00),
            (2, "PRD-002", "Drive Shaft",     "Powertrain",    78.00, 155.00),
            (3, "PRD-003", "Brake Disc",      "Braking",       31.00,  62.00),
            (4, "PRD-004", "Gear Unit",       "Transmission",  95.00, 190.00),
            (5, "PRD-005", "Pump Housing",    "Fluid Systems", 55.00, 110.00),
        ]
        equip_types   = ["CNC Lathe", "Press Machine", "Welding Robot",
                         "Assembly Line", "Inspection Unit"]
        equip_statuses = ["Operational", "Maintenance", "Idle"]
        manufacturers = ["Siemens", "ABB", "Fanuc", "DMG Mori", "Haas"]
        shifts        = ["Morning", "Afternoon", "Night"]
        defect_types  = ["Surface Crack", "Dimension Error", "Weight Out of Spec",
                         "Weld Defect", None, None, None]
        severities    = ["Low", "Medium", "High", None]
        actions       = ["Rework", "Scrap", "Quarantine", "Pass", None]
        supply_status = ["Delivered", "Pending", "In Transit", "Cancelled"]
        quality_grades = ["A", "B", "C", "D", None]
        suppliers     = ["Accra Steel", "Kumasi Metals", "TechSupply Co",
                         "GhanaParts Ltd", "West Africa Materials"]

        rows = []
        for i in range(1, n + 1):
            plant      = random.choice(plants)
            product    = random.choice(products)
            equip_type = random.choice(equip_types)
            planned    = random.randint(100, 600)
            actual     = int(planned * random.uniform(0.75, 1.05))
            defective  = int(actual * random.uniform(0.01, 0.12))
            efficiency = round(random.uniform(60.0, 99.0), 2)
            sample     = random.randint(10, 50)
            failed_qc  = int(sample * random.uniform(0.0, 0.20))
            passed_qc  = sample - failed_qc
            year       = random.randint(2022, 2024)
            month      = random.randint(1, 12)
            day        = random.randint(1, 28)
            run_date   = f"{year}-{month:02d}-{day:02d}"
            has_defect = failed_qc > 0

            rows.append({
                # production_runs
                "run_id":                   i,
                "run_date":                 run_date,
                "shift":                    random.choice(shifts),
                "planned_units":            planned,
                "units_produced":           actual,
                "units_defective":          defective,
                "run_efficiency_pct":       efficiency,
                "downtime_mins":            random.choice([0, 0, 0, 10, 15, 30, 60, None]),
                "operator":                 f"Operator_{random.randint(1, 20):02d}",
                # plants
                "plant_id":                 plant[0],
                "plant_name":               plant[1],
                "plant_location":           plant[2],
                "country":                  plant[3],
                "plant_type":               plant[4],
                "plant_capacity":           plant[5],
                # products
                "product_id":               product[0],
                "product_code":             product[1],
                "product_name":             product[2],
                "product_category":         product[3],
                "unit_cost":                product[4],
                "target_price":             product[5],
                # equipment (LEFT JOIN — 5% chance of no match)
                "equipment_id":             random.randint(1, 15) if random.random() > 0.05 else None,
                "equipment_name":           f"{equip_type} {random.randint(1, 4)}" if random.random() > 0.05 else None,
                "equipment_type":           equip_type if random.random() > 0.05 else None,
                "manufacturer":             random.choice(manufacturers) if random.random() > 0.05 else None,
                "equipment_status":         random.choice(equip_statuses) if random.random() > 0.05 else None,
                "equipment_efficiency_pct": round(random.uniform(70.0, 99.0), 2) if random.random() > 0.05 else None,
                "last_maintenance_date":    f"{year}-{random.randint(1, month):02d}-01" if random.random() > 0.08 else None,
                "next_maintenance_date":    f"{year}-{min(month + 3, 12):02d}-01" if random.random() > 0.08 else None,
                # quality_checks
                "check_id":                 1000 + i,
                "check_date":               run_date,
                "checked_by":               f"Inspector_{random.randint(1, 8):02d}",
                "sample_size":              sample,
                "passed":                   passed_qc,
                "failed":                   failed_qc,
                "defect_type":              random.choice(defect_types) if has_defect else None,
                "defect_severity":          random.choice(severities)   if has_defect else None,
                "action_taken":             random.choice(actions)      if has_defect else None,
                # supply_chain (LEFT JOIN — 10% chance of no match)
                "supply_id":                2000 + i if random.random() > 0.10 else None,
                "supplier_name":            random.choice(suppliers) if random.random() > 0.10 else None,
                "supply_status":            random.choice(supply_status) if random.random() > 0.10 else None,
                "supply_total_cost":        round(random.uniform(500, 25000), 2) if random.random() > 0.10 else None,
                "supply_quality_grade":     random.choice(quality_grades) if random.random() > 0.10 else None,
            })

        return pd.DataFrame(rows)

    # ================================================================
    # DUNDER METHODS
    # ================================================================

    def __str__(self) -> str:
        return f"DataExtractor(schema={self.schema!r}, status={self._status!r})"

    def __repr__(self) -> str:
        return f"DataExtractor(schema={self.schema!r})"