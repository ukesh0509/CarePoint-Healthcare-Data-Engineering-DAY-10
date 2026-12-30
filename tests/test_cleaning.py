"""Automated tests for src/cleaning.py (Member 1)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from src.cleaning import clean_all_datasets
from src.config_loader import (
    DATASET_ORDER,
    load_config,
    parse_and_format_datetime,
    read_raw_csv,
    standardize_status,
)


def _raw_hashes(raw_dir: Path) -> dict[str, str]:
    return {
        f"{name}.csv": hashlib.sha256((raw_dir / f"{name}.csv").read_bytes()).hexdigest()
        for name in DATASET_ORDER
    }


def test_timestamp_and_status_standardization_helpers() -> None:
    assert parse_and_format_datetime("2026/05/19 14:30:00") == ("2026-05-19 14:30:00", True, True)
    assert parse_and_format_datetime("19/05/2026 14:30") == ("2026-05-19 14:30:00", True, True)
    assert parse_and_format_datetime("2026-05-19T14:30:00") == ("2026-05-19 14:30:00", True, True)
    assert parse_and_format_datetime("19-05-2026", date_only=True) == ("2026-05-19", True, True)
    assert parse_and_format_datetime("2026-02-30", date_only=True)[1] is False
    assert parse_and_format_datetime("NOT_A_DATE")[1] is False

    assert standardize_status("appointments", "completed") == ("COMPLETED", True, True)
    assert standardize_status("appointments", "COMPLETE") == ("COMPLETED", True, True)
    assert standardize_status("appointments", "no-show") == ("NO_SHOW", True, True)
    assert standardize_status("appointments", "BOGUS_STATUS")[1] is False


def test_cleaning_reconciliation_100_percent() -> None:
    summary = pd.read_csv("reports/cleaning_summary.csv")
    scorecard = pd.read_csv("reports/validation_scorecard.csv")

    assert (summary["reconciles_100pct"]).all()
    assert (scorecard["reconcile_check"] == "PASS").all()

    for _, row in summary.iterrows():
        lhs = (
            int(row["accepted_rows"])
            + int(row["corrected_rows"])
            + int(row["quarantined_rows"])
            + int(row["unresolved_rows"])
            + int(row["rejected_rows"])
        )
        assert lhs == int(row["total_input_rows"]), f"Reconciliation mismatch in {row['dataset']}"


def test_cleaned_datasets_meet_minimums_and_have_unique_pks() -> None:
    cfg = load_config()
    pks = {
        "department_master": "department_id",
        "patient_master": "patient_id",
        "appointments": "appointment_id",
        "visits": "visit_id",
        "lab_orders": "lab_order_id",
        "prescriptions": "prescription_id",
        "pharmacy_dispensing": "dispense_id",
        "bills": "bill_id",
        "payments": "payment_id",
        "admissions_discharge": "admission_id",
    }
    for name in DATASET_ORDER:
        df = read_raw_csv(Path("data/cleaned") / f"{name}.csv")
        assert len(df) >= cfg["minimum_required_rows"][name], f"{name} cleaned below min!"
        pk = pks[name]
        assert (df[pk] != "").all(), f"Null PK leaked into cleaned {name}"
        assert df[pk].is_unique, f"Duplicate PK leaked into cleaned {name}"


def test_quarantine_metadata_and_key_incident_rules() -> None:
    q_df = read_raw_csv(Path("data/quarantine/all_quarantined_records.csv"))
    required_meta = {
        "source_dataset",
        "original_source_id",
        "record_classification",
        "rejection_reason",
        "validation_rule",
        "batch_id",
        "processing_timestamp",
    }
    assert required_meta.issubset(set(q_df.columns))
    assert (q_df["rejection_reason"] != "").all()
    assert (q_df["validation_rule"] != "").all()
    assert (q_df["batch_id"] != "").all()

    rules = set(q_df["validation_rule"].str.split("|").explode())
    assert "RULE_NULL_PK" in rules
    assert "RULE_EXACT_DUP" in rules
    assert "RULE_INVALID_CHRONOLOGY" in rules          # Incident Card 19
    assert "RULE_MEDICINE_MISMATCH" in rules           # Incident Card 16
    assert "RULE_BILL_TOTAL_MISMATCH" in rules
    assert "RULE_SUPERSEDED_BILL_REVISION" in rules    # Incident Card 18
    assert "RULE_ORPHAN_PAYMENT" in rules
    assert "RULE_DUP_TRANSACTION_REF" in rules
    assert "RULE_COLLISION_GUARD" in rules             # Incident Card 13


def test_cleaned_bills_totals_and_payments_positive() -> None:
    bills = pd.read_csv("data/cleaned/bills.csv")
    expected = (
        bills["consultation_charge"]
        + bills["lab_charge"]
        + bills["pharmacy_charge"]
        - bills["discount"]
    ).round(2)
    assert ((bills["net_amount"] - expected).abs() <= 0.01).all()

    pays = pd.read_csv("data/cleaned/payments.csv")
    assert (pays["amount"] > 0).all()
    assert pays["transaction_reference"].is_unique


def test_repeat_run_idempotency_and_raw_preservation(tmp_path: Path) -> None:
    raw_dir = Path("data/raw")
    before_raw = _raw_hashes(raw_dir)
    cfg = load_config()
    run1 = tmp_path / "r1"
    cfg_same = {**cfg, "paths": {**cfg["paths"], "raw_dir": str(raw_dir.resolve()), "cleaned_dir": str(run1 / "cleaned"), "quarantine_dir": str(run1 / "quarantine"), "reports_dir": str(run1 / "reports"), "logs_dir": str(run1 / "logs")}}

    res1 = clean_all_datasets(cfg_same)
    snap1 = {n: len(read_raw_csv(run1 / "cleaned" / f"{n}.csv")) for n in DATASET_ORDER}
    # Second run writes to the EXACT same folders — must NOT append duplicates!
    res2 = clean_all_datasets(cfg_same)
    snap2 = {n: len(read_raw_csv(run1 / "cleaned" / f"{n}.csv")) for n in DATASET_ORDER}

    assert snap1 == snap2
    assert res1["cleaning_summary"].iloc[-1]["cleaned_output_rows"] == res2["cleaning_summary"].iloc[-1]["cleaned_output_rows"]
    assert _raw_hashes(raw_dir) == before_raw
