"""Automated tests for Member 2 MySQL Data Warehouse deliverables."""

import sqlite3
from pathlib import Path
import pandas as pd
import pytest

from src.benchmark_indexes import run_benchmark


SQL_DIR = Path("sql")
DOCS_DIR = Path("docs")
CLEANED_DIR = Path("data/cleaned")

REQUIRED_TABLES = [
    "Department",
    "Doctor",
    "Patient",
    "Appointment",
    "Visit",
    "Lab_Order",
    "Prescription",
    "Pharmacy_Dispensing",
    "Admission",
    "Bill",
    "Payment",
]


def test_required_deliverables_exist():
    expected_files = [
        SQL_DIR / "create_database.sql",
        SQL_DIR / "create_tables.sql",
        SQL_DIR / "create_constraints.sql",
        SQL_DIR / "create_indexes.sql",
        SQL_DIR / "create_staging_tables.sql",
        SQL_DIR / "load_staging_to_warehouse.sql",
        DOCS_DIR / "erd.png",
        DOCS_DIR / "erd.mmd",
        DOCS_DIR / "data_dictionary.md",
    ]
    for path in expected_files:
        assert path.exists(), f"Missing deliverable: {path}"
        assert path.stat().st_size > 0, f"Empty deliverable: {path}"


def test_all_11_business_tables_and_run_control_defined():
    ddl = (SQL_DIR / "create_tables.sql").read_text(encoding="utf-8")
    for table in REQUIRED_TABLES + ["Patient_Cross_Reference", "ETL_Run_Control"]:
        assert f"CREATE TABLE IF NOT EXISTS {table}" in ddl, f"Missing table {table}"


def test_constraints_and_indexes_defined():
    constraints_sql = (SQL_DIR / "create_constraints.sql").read_text(encoding="utf-8")
    indexes_sql = (SQL_DIR / "create_indexes.sql").read_text(encoding="utf-8")

    assert "ADD CONSTRAINT uq_patient_source_id UNIQUE" in constraints_sql
    assert "ADD CONSTRAINT uq_payment_txn_ref UNIQUE" in constraints_sql
    assert "FOREIGN KEY" in constraints_sql
    assert "CHECK (" in constraints_sql

    for idx_name in [
        "idx_patient_canonical_key",
        "idx_appt_dept_status_dt",
        "idx_visit_dept_checkin_status",
        "idx_lab_status_ordered",
        "idx_bill_date_status",
        "idx_payment_bill_status",
    ]:
        assert idx_name in indexes_sql, f"Missing index {idx_name}"


def test_transaction_safe_staging_and_publish():
    staging_sql = (SQL_DIR / "create_staging_tables.sql").read_text(encoding="utf-8")
    publish_sql = (SQL_DIR / "load_staging_to_warehouse.sql").read_text(encoding="utf-8")

    for stg in [
        "stg_department_master",
        "stg_patient_master",
        "stg_appointments",
        "stg_visits",
        "stg_lab_orders",
        "stg_prescriptions",
        "stg_pharmacy_dispensing",
        "stg_admissions_discharge",
        "stg_bills",
        "stg_payments",
    ]:
        assert stg in staging_sql, f"Missing staging table {stg}"

    assert "START TRANSACTION;" in publish_sql
    assert "ROLLBACK;" in publish_sql
    assert "COMMIT;" in publish_sql
    assert "ON DUPLICATE KEY UPDATE" in publish_sql


def test_cleaned_datasets_satisfy_warehouse_keys_and_fk_integrity():
    dept = pd.read_csv(CLEANED_DIR / "department_master.csv")
    pat = pd.read_csv(CLEANED_DIR / "patient_master.csv")
    appt = pd.read_csv(CLEANED_DIR / "appointments.csv")
    visit = pd.read_csv(CLEANED_DIR / "visits.csv")
    lab = pd.read_csv(CLEANED_DIR / "lab_orders.csv")
    rx = pd.read_csv(CLEANED_DIR / "prescriptions.csv")
    disp = pd.read_csv(CLEANED_DIR / "pharmacy_dispensing.csv")
    adm = pd.read_csv(CLEANED_DIR / "admissions_discharge.csv")
    bill = pd.read_csv(CLEANED_DIR / "bills.csv")
    pay = pd.read_csv(CLEANED_DIR / "payments.csv")

    # Primary/unique key uniqueness
    assert dept["department_id"].is_unique
    assert pat["patient_id"].is_unique
    assert appt["appointment_id"].is_unique
    assert visit["visit_id"].is_unique
    assert lab["lab_order_id"].is_unique
    assert rx["prescription_id"].is_unique
    assert disp["dispense_id"].is_unique
    assert adm["admission_id"].is_unique
    assert bill["bill_id"].is_unique
    assert pay["payment_id"].is_unique
    assert pay["transaction_reference"].is_unique

    # Foreign key referential integrity
    dept_ids = set(dept["department_id"])
    pat_ids = set(pat["patient_id"])
    appt_ids = set(appt["appointment_id"])
    visit_ids = set(visit["visit_id"])
    rx_ids = set(rx["prescription_id"])
    bill_ids = set(bill["bill_id"])

    assert set(appt["patient_id"]).issubset(pat_ids)
    assert set(appt["department_id"]).issubset(dept_ids)
    assert set(visit["patient_id"]).issubset(pat_ids)
    assert set(visit["department_id"]).issubset(dept_ids)
    assert set(visit["appointment_id"].dropna()).issubset(appt_ids)
    assert set(lab["visit_id"]).issubset(visit_ids)
    assert set(rx["visit_id"]).issubset(visit_ids)
    assert set(disp["prescription_id"]).issubset(rx_ids)
    assert set(adm["patient_id"]).issubset(pat_ids)
    assert set(adm["visit_id"]).issubset(visit_ids)
    assert set(bill["visit_id"]).issubset(visit_ids)
    assert set(pay["bill_id"]).issubset(bill_ids)


def test_idempotent_upsert_and_transaction_rollback():
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute(
        "CREATE TABLE Department (department_id TEXT PRIMARY KEY, department_name TEXT NOT NULL);"
    )
    conn.execute(
        "CREATE TABLE Bill (bill_id TEXT PRIMARY KEY, net_amount REAL NOT NULL CHECK (net_amount >= 0));"
    )

    # First batch load
    conn.execute("BEGIN;")
    conn.execute("INSERT INTO Department VALUES ('DEP001', 'General Medicine OPD');")
    conn.execute("INSERT INTO Bill VALUES ('BILL000001', 1500.00);")
    conn.commit()

    # Idempotent rerun (upsert)
    conn.execute("BEGIN;")
    conn.execute(
        "INSERT INTO Bill VALUES ('BILL000001', 1500.00) "
        "ON CONFLICT(bill_id) DO UPDATE SET net_amount = excluded.net_amount;"
    )
    conn.commit()
    assert conn.execute("SELECT COUNT(*), SUM(net_amount) FROM Bill;").fetchone() == (1, 1500.0)

    # Failed transaction must roll back cleanly
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("BEGIN;")
        conn.execute("INSERT INTO Bill VALUES ('BILL000002', 500.00);")
        conn.execute("INSERT INTO Bill VALUES ('BILL000003', -10.00);")  # violates CHECK
        conn.commit()
    conn.rollback()
    assert conn.execute("SELECT COUNT(*) FROM Bill;").fetchone()[0] == 1
    conn.close()


def test_index_performance_benchmark_runs():
    df = run_benchmark()
    assert len(df) == 6
    assert df["plan_after"].str.contains("INDEX").all()
    assert df["speedup_factor"].median() >= 2.0
    assert (df["after_index_ms"] < df["before_index_ms"]).sum() >= 5
