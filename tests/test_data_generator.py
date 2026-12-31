"""Automated tests for src/data_generator.py (Member 1)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pandas as pd

from src.config_loader import DATASET_ORDER, load_config, read_raw_csv
from src.data_generator import generate_all_datasets, validate_generated_files


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def test_all_10_datasets_exist_and_meet_minimum_rows() -> None:
    cfg = load_config()
    raw_dir = Path("data/raw")
    counts = validate_generated_files(raw_dir, cfg)
    assert set(counts.keys()) == set(DATASET_ORDER)
    for name in DATASET_ORDER:
        assert (raw_dir / f"{name}.csv").exists()
        assert counts[name] >= cfg["minimum_required_rows"][name]


def test_required_columns_present_in_all_raw_datasets() -> None:
    expected_cols = {
        "department_master": {"department_id", "department_name", "department_type", "active_flag"},
        "patient_master": {"patient_id", "source_system", "name_token", "dob", "gender_code", "phone_token", "city", "registration_date", "updated_at"},
        "appointments": {"appointment_id", "patient_id", "department_id", "doctor_id", "appointment_datetime", "status", "source_system"},
        "visits": {"visit_id", "appointment_id", "patient_id", "department_id", "checkin_time", "consultation_start", "consultation_end", "visit_status"},
        "lab_orders": {"lab_order_id", "visit_id", "test_code", "ordered_at", "sample_collected_at", "result_ready_at", "lab_status"},
        "prescriptions": {"prescription_id", "visit_id", "medicine_code", "prescribed_quantity", "prescribed_at", "prescription_status"},
        "pharmacy_dispensing": {"dispense_id", "prescription_id", "medicine_code", "dispensed_quantity", "dispensed_at", "dispense_status"},
        "bills": {"bill_id", "visit_id", "bill_date", "consultation_charge", "lab_charge", "pharmacy_charge", "discount", "net_amount", "bill_status"},
        "payments": {"payment_id", "bill_id", "payment_datetime", "amount", "payment_mode", "payment_status", "transaction_reference"},
        "admissions_discharge": {"admission_id", "patient_id", "visit_id", "ward_id", "admitted_at", "discharged_at", "discharge_status"},
    }
    for name, cols in expected_cols.items():
        df = read_raw_csv(Path("data/raw") / f"{name}.csv")
        assert cols.issubset(set(df.columns)), f"Missing columns in {name}: {cols - set(df.columns)}"


def test_synthetic_tokens_only_no_real_phone_numbers() -> None:
    pat_df = read_raw_csv(Path("data/raw/patient_master.csv"))
    non_blank_phones = pat_df["phone_token"][pat_df["phone_token"].str.strip() != ""]
    assert (non_blank_phones.str.startswith("PHONE_TOKEN_")).all()
    assert not non_blank_phones.str.match(r"^\+?\d{10,12}$").any()

    non_blank_names = pat_df["name_token"][pat_df["name_token"].str.strip() != ""]
    assert (non_blank_names.str.startswith("NAME_")).all()
    assert all(re.match(r"^NAME_[A-Z0-9_]+$", v) for v in non_blank_names)


def test_deterministic_generation_same_seed(tmp_path: Path) -> None:
    cfg = load_config()
    small_cfg = {
        **cfg,
        "dataset_targets": {
            "department_master": 18,
            "patient_master": 1200,
            "appointments": 1500,
            "visits": 1200,
            "lab_orders": 1000,
            "prescriptions": 1000,
            "pharmacy_dispensing": 800,
            "bills": 1000,
            "payments": 1000,
            "admissions_discharge": 400,
        },
        "minimum_required_rows": {k: 15 for k in DATASET_ORDER},
    }
    # Adjust injection counts proportionally for fast temp run
    q = {k: dict(v) for k, v in cfg["quality_injection_counts"].items()}
    q["patient_master"] = {**q["patient_master"], "exact_duplicates": 10, "conflicting_pk_duplicates": 5, "cross_system_exact_matches": 10, "uncertain_partial_matches": 6, "name_only_collisions": 5, "cross_system_id_collisions": 3}
    q["appointments"] = {**q["appointments"], "exact_duplicates": 10, "conflicting_pk_duplicates": 5, "id_format_variant_count": 10}
    q["visits"] = {**q["visits"], "exact_duplicates": 10, "conflicting_pk_duplicates": 5, "id_format_variant_count": 10}
    q["lab_orders"] = {**q["lab_orders"], "exact_duplicates": 10, "conflicting_pk_duplicates": 5}
    q["prescriptions"] = {**q["prescriptions"], "exact_duplicates": 10, "conflicting_pk_duplicates": 5}
    q["pharmacy_dispensing"] = {**q["pharmacy_dispensing"], "exact_duplicates": 10, "conflicting_pk_duplicates": 5}
    q["bills"] = {**q["bills"], "exact_duplicates": 10, "revised_bill_corrections": 5}
    q["payments"] = {**q["payments"], "exact_duplicates": 10, "conflicting_pk_duplicates": 5, "partial_payment_count": 30, "failed_payment_count": 20, "overpayment_count": 5}
    q["admissions_discharge"] = {**q["admissions_discharge"], "exact_duplicates": 5, "conflicting_pk_duplicates": 3}
    small_cfg["quality_injection_counts"] = q

    run_a = tmp_path / "run_a"
    run_b = tmp_path / "run_b"
    generate_all_datasets(small_cfg, base_dir=run_a)
    generate_all_datasets(small_cfg, base_dir=run_b)

    for name in DATASET_ORDER:
        ha = _sha256(run_a / "data" / "raw" / f"{name}.csv")
        hb = _sha256(run_b / "data" / "raw" / f"{name}.csv")
        assert ha == hb, f"Non-deterministic output detected for {name}.csv"


def test_deliberate_quality_issues_injected() -> None:
    pat_df = read_raw_csv(Path("data/raw/patient_master.csv"))
    apt_df = read_raw_csv(Path("data/raw/appointments.csv"))
    disp_df = read_raw_csv(Path("data/raw/pharmacy_dispensing.csv"))
    bill_df = read_raw_csv(Path("data/raw/bills.csv"))
    pay_df = read_raw_csv(Path("data/raw/payments.csv"))

    assert (pat_df["patient_id"] == "").sum() >= 10
    assert pat_df.duplicated().sum() >= 50
    assert apt_df["status"].str.lower().isin(["completed", "complete", "comp"]).sum() > 0
    assert disp_df["medicine_code"].isin(["MED999", "UNKMED"]).sum() > 0
    assert (pd.to_numeric(bill_df["net_amount"], errors="coerce") < 0).sum() > 0
    assert pay_df["bill_id"].str.startswith("BILL999").sum() > 0
