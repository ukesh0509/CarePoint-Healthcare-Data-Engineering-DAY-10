"""Source data profiling, anomaly discovery, mapping, and data dictionary module (Member 1).

Reads raw CSV files strictly read-only without mutating or silently dropping any record.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

from src.config_loader import (
    ACTIVE_FLAG_SYNONYMS,
    BUSINESS_KEYS,
    DATASET_ORDER,
    DATE_COLUMNS,
    DATE_ONLY_COLUMNS,
    GENDER_SYNONYMS,
    PAYMENT_MODE_SYNONYMS,
    PRIMARY_KEYS,
    STATUS_COLUMN,
    ensure_directories,
    is_blank,
    load_config,
    parse_and_format_datetime,
    read_raw_csv,
    setup_logger,
    standardize_code_with_map,
    standardize_identifier,
    standardize_status,
)

DATASET_GRAINS: dict[str, tuple[str, str]] = {
    "department_master": ("dim_department", "One row per hospital department (department_id)"),
    "patient_master": ("dim_patient / patient_xref", "One row per source patient registration (source_system, patient_id)"),
    "appointments": ("fact_appointment", "One row per scheduled appointment booking (appointment_id)"),
    "visits": ("fact_visit", "One row per patient clinical visit/encounter (visit_id)"),
    "lab_orders": ("fact_lab_order", "One row per diagnostic laboratory test order (lab_order_id)"),
    "prescriptions": ("fact_prescription", "One row per prescribed medication line item (prescription_id)"),
    "pharmacy_dispensing": ("fact_pharmacy_dispensing", "One row per pharmacy dispensing transaction (dispense_id)"),
    "bills": ("fact_bill", "One row per visit billing header (bill_id)"),
    "payments": ("fact_payment", "One row per payment transaction attempt/settlement (payment_id)"),
    "admissions_discharge": ("fact_admission", "One row per inpatient admission/discharge episode (admission_id)"),
}

TARGET_TYPES: dict[str, dict[str, str]] = {
    "department_master": {
        "department_id": "VARCHAR(20) PK",
        "department_name": "VARCHAR(120) NOT NULL",
        "department_type": "VARCHAR(30) NOT NULL",
        "active_flag": "CHAR(1) NOT NULL",
    },
    "patient_master": {
        "patient_id": "VARCHAR(20) NOT NULL",
        "source_system": "VARCHAR(20) NOT NULL",
        "name_token": "VARCHAR(40) NOT NULL",
        "dob": "DATE NULL",
        "gender_code": "CHAR(1) NULL",
        "phone_token": "VARCHAR(40) NULL",
        "city": "VARCHAR(60) NULL",
        "registration_date": "DATE NOT NULL",
        "updated_at": "DATETIME NOT NULL",
    },
    "appointments": {
        "appointment_id": "VARCHAR(20) PK",
        "patient_id": "VARCHAR(20) FK",
        "department_id": "VARCHAR(20) FK",
        "doctor_id": "VARCHAR(20) FK",
        "appointment_datetime": "DATETIME NOT NULL",
        "status": "VARCHAR(20) NOT NULL",
        "source_system": "VARCHAR(20) NOT NULL",
        "updated_at": "DATETIME NOT NULL",
    },
    "visits": {
        "visit_id": "VARCHAR(20) PK",
        "appointment_id": "VARCHAR(20) FK NULL",
        "patient_id": "VARCHAR(20) FK",
        "department_id": "VARCHAR(20) FK",
        "checkin_time": "DATETIME NOT NULL",
        "consultation_start": "DATETIME NULL",
        "consultation_end": "DATETIME NULL",
        "visit_status": "VARCHAR(20) NOT NULL",
        "source_system": "VARCHAR(20) NOT NULL",
        "updated_at": "DATETIME NOT NULL",
    },
    "lab_orders": {
        "lab_order_id": "VARCHAR(20) PK",
        "visit_id": "VARCHAR(20) FK",
        "test_code": "VARCHAR(20) NOT NULL",
        "ordered_at": "DATETIME NOT NULL",
        "sample_collected_at": "DATETIME NULL",
        "result_ready_at": "DATETIME NULL",
        "lab_status": "VARCHAR(20) NOT NULL",
        "updated_at": "DATETIME NOT NULL",
    },
    "prescriptions": {
        "prescription_id": "VARCHAR(20) PK",
        "visit_id": "VARCHAR(20) FK",
        "medicine_code": "VARCHAR(20) NOT NULL",
        "prescribed_quantity": "INT NOT NULL",
        "prescribed_at": "DATETIME NOT NULL",
        "prescription_status": "VARCHAR(25) NOT NULL",
        "updated_at": "DATETIME NOT NULL",
    },
    "pharmacy_dispensing": {
        "dispense_id": "VARCHAR(20) PK",
        "prescription_id": "VARCHAR(20) FK",
        "medicine_code": "VARCHAR(20) NOT NULL",
        "dispensed_quantity": "INT NOT NULL",
        "dispensed_at": "DATETIME NOT NULL",
        "dispense_status": "VARCHAR(20) NOT NULL",
        "updated_at": "DATETIME NOT NULL",
    },
    "bills": {
        "bill_id": "VARCHAR(20) PK",
        "visit_id": "VARCHAR(20) FK",
        "bill_date": "DATE NOT NULL",
        "consultation_charge": "DECIMAL(12,2) NOT NULL",
        "lab_charge": "DECIMAL(12,2) NOT NULL",
        "pharmacy_charge": "DECIMAL(12,2) NOT NULL",
        "discount": "DECIMAL(12,2) NOT NULL",
        "net_amount": "DECIMAL(12,2) NOT NULL",
        "bill_status": "VARCHAR(20) NOT NULL",
        "updated_at": "DATETIME NOT NULL",
    },
    "payments": {
        "payment_id": "VARCHAR(20) PK",
        "bill_id": "VARCHAR(20) FK",
        "payment_datetime": "DATETIME NOT NULL",
        "amount": "DECIMAL(12,2) NOT NULL",
        "payment_mode": "VARCHAR(20) NOT NULL",
        "payment_status": "VARCHAR(20) NOT NULL",
        "transaction_reference": "VARCHAR(30) UNIQUE",
        "updated_at": "DATETIME NOT NULL",
    },
    "admissions_discharge": {
        "admission_id": "VARCHAR(20) PK",
        "patient_id": "VARCHAR(20) FK",
        "visit_id": "VARCHAR(20) FK",
        "ward_id": "VARCHAR(20) NOT NULL",
        "admitted_at": "DATETIME NOT NULL",
        "discharged_at": "DATETIME NULL",
        "discharge_status": "VARCHAR(20) NOT NULL",
        "updated_at": "DATETIME NOT NULL",
    },
}

COLUMN_DESCRIPTIONS: dict[tuple[str, str], tuple[str, str, str]] = {
    ("department_master", "department_id"): ("Hospital department unique identifier", "Y", "Trim/uppercase"),
    ("department_master", "department_name"): ("Display name of hospital department", "Y", "Trim"),
    ("department_master", "department_type"): ("OPD, IPD, EMERGENCY, DIAGNOSTICS, PHARMACY, or BILLING", "Y", "Uppercase"),
    ("department_master", "active_flag"): ("Department operational status (Y/N)", "Y", "Map synonyms to Y/N"),
    ("patient_master", "patient_id"): ("Source-system synthetic patient identifier", "Y", "Trim/uppercase/remove hyphen"),
    ("patient_master", "source_system"): ("Originating hospital source application", "Y", "Trim/uppercase"),
    ("patient_master", "name_token"): ("Synthetic non-PII patient name token", "Y", "Trim/uppercase"),
    ("patient_master", "dob"): ("Synthetic date of birth", "N", "ISO YYYY-MM-DD"),
    ("patient_master", "gender_code"): ("Standardized gender code (M/F/O/U)", "N", "Map synonyms"),
    ("patient_master", "phone_token"): ("Synthetic non-PII phone token", "N", "Trim/uppercase"),
    ("patient_master", "city"): ("Patient city label", "N", "Title case/trim"),
    ("patient_master", "registration_date"): ("Initial registration date", "Y", "ISO YYYY-MM-DD"),
    ("patient_master", "updated_at"): ("Last record update timestamp (watermark)", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("appointments", "appointment_id"): ("Unique appointment booking ID", "Y", "Trim/uppercase"),
    ("appointments", "patient_id"): ("Referenced source patient ID", "Y", "Validate against patient_master"),
    ("appointments", "department_id"): ("Referenced department ID", "Y", "Validate against department_master"),
    ("appointments", "doctor_id"): ("Assigned doctor synthetic identifier", "Y", "Trim/uppercase"),
    ("appointments", "appointment_datetime"): ("Scheduled appointment date and time", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("appointments", "status"): ("Canonical appointment status", "Y", "Map status variants"),
    ("appointments", "source_system"): ("Originating booking system", "Y", "Uppercase"),
    ("appointments", "updated_at"): ("Last update timestamp (watermark)", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("visits", "visit_id"): ("Unique clinical encounter/visit ID", "Y", "Trim/uppercase"),
    ("visits", "appointment_id"): ("Optional linked appointment ID (blank for walk-ins)", "N", "Validate if populated"),
    ("visits", "patient_id"): ("Referenced source patient ID", "Y", "Validate against patient_master"),
    ("visits", "department_id"): ("Referenced department ID", "Y", "Validate against department_master"),
    ("visits", "checkin_time"): ("Patient check-in timestamp", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("visits", "consultation_start"): ("Consultation start timestamp", "N", "Must be >= checkin_time"),
    ("visits", "consultation_end"): ("Consultation completion timestamp", "N", "Must be >= consultation_start"),
    ("visits", "visit_status"): ("Canonical visit status", "Y", "Map status variants"),
    ("visits", "source_system"): ("Originating encounter system", "Y", "Uppercase"),
    ("visits", "updated_at"): ("Last update timestamp (watermark)", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("lab_orders", "lab_order_id"): ("Unique lab test order ID", "Y", "Trim/uppercase"),
    ("lab_orders", "visit_id"): ("Referenced clinical visit ID", "Y", "Validate against visits"),
    ("lab_orders", "test_code"): ("Diagnostic test code", "Y", "Uppercase"),
    ("lab_orders", "ordered_at"): ("Timestamp test was ordered", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("lab_orders", "sample_collected_at"): ("Timestamp sample collected", "N", "Must be >= ordered_at"),
    ("lab_orders", "result_ready_at"): ("Timestamp lab result finalized", "N", "Must be >= sample_collected_at"),
    ("lab_orders", "lab_status"): ("Canonical lab order status", "Y", "Map status variants"),
    ("lab_orders", "updated_at"): ("Last update timestamp (watermark)", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("prescriptions", "prescription_id"): ("Unique prescription ID", "Y", "Trim/uppercase"),
    ("prescriptions", "visit_id"): ("Referenced clinical visit ID", "Y", "Validate against visits"),
    ("prescriptions", "medicine_code"): ("Formulary synthetic medicine code", "Y", "Validate in vocabulary"),
    ("prescriptions", "prescribed_quantity"): ("Quantity prescribed (units)", "Y", "Positive integer <= max threshold"),
    ("prescriptions", "prescribed_at"): ("Timestamp prescribed", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("prescriptions", "prescription_status"): ("Canonical prescription status", "Y", "Map status variants"),
    ("prescriptions", "updated_at"): ("Last update timestamp (watermark)", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("pharmacy_dispensing", "dispense_id"): ("Unique dispensing record ID", "Y", "Trim/uppercase"),
    ("pharmacy_dispensing", "prescription_id"): ("Referenced prescription ID", "Y", "Validate against prescriptions"),
    ("pharmacy_dispensing", "medicine_code"): ("Dispensed medicine code", "Y", "Must match prescription medicine_code"),
    ("pharmacy_dispensing", "dispensed_quantity"): ("Quantity dispensed (units)", "Y", "Positive integer; compare to prescribed"),
    ("pharmacy_dispensing", "dispensed_at"): ("Timestamp dispensed", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("pharmacy_dispensing", "dispense_status"): ("Canonical dispense status", "Y", "Map status variants"),
    ("pharmacy_dispensing", "updated_at"): ("Last update timestamp (watermark)", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("bills", "bill_id"): ("Unique billing header ID", "Y", "Trim/uppercase"),
    ("bills", "visit_id"): ("Referenced clinical visit ID", "Y", "Validate against visits"),
    ("bills", "bill_date"): ("Invoice generation date", "Y", "ISO YYYY-MM-DD"),
    ("bills", "consultation_charge"): ("Consultation fee charge", "Y", "Numeric >= 0"),
    ("bills", "lab_charge"): ("Laboratory charge", "Y", "Numeric >= 0"),
    ("bills", "pharmacy_charge"): ("Pharmacy charge", "Y", "Numeric >= 0"),
    ("bills", "discount"): ("Applied discount amount", "Y", "0 <= discount <= gross"),
    ("bills", "net_amount"): ("Net bill payable amount", "Y", "Must equal gross - discount"),
    ("bills", "bill_status"): ("Canonical bill status", "Y", "Map status variants"),
    ("bills", "updated_at"): ("Last update timestamp (watermark)", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("payments", "payment_id"): ("Unique payment record ID", "Y", "Trim/uppercase"),
    ("payments", "bill_id"): ("Referenced bill ID", "Y", "Validate against bills"),
    ("payments", "payment_datetime"): ("Payment transaction timestamp", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("payments", "amount"): ("Payment amount", "Y", "Numeric > 0"),
    ("payments", "payment_mode"): ("Normalized payment mode", "Y", "Map mode variants"),
    ("payments", "payment_status"): ("Canonical payment status", "Y", "Map status variants"),
    ("payments", "transaction_reference"): ("External gateway synthetic reference", "Y", "Unique check"),
    ("payments", "updated_at"): ("Last update timestamp (watermark)", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("admissions_discharge", "admission_id"): ("Unique inpatient admission ID", "Y", "Trim/uppercase"),
    ("admissions_discharge", "patient_id"): ("Referenced source patient ID", "Y", "Validate against patient_master"),
    ("admissions_discharge", "visit_id"): ("Referenced clinical visit ID", "Y", "Validate against visits"),
    ("admissions_discharge", "ward_id"): ("Hospital ward identifier", "Y", "Uppercase"),
    ("admissions_discharge", "admitted_at"): ("Inpatient admission timestamp", "Y", "YYYY-MM-DD HH:MM:SS"),
    ("admissions_discharge", "discharged_at"): ("Inpatient discharge timestamp", "N", "Must be >= admitted_at"),
    ("admissions_discharge", "discharge_status"): ("Canonical discharge status", "Y", "Map status variants"),
    ("admissions_discharge", "updated_at"): ("Last update timestamp (watermark)", "Y", "YYYY-MM-DD HH:MM:SS"),
}


def _infer_semantic_type(series: pd.Series, col_name: str) -> str:
    non_blank = [str(v).strip() for v in series if not is_blank(v)]
    if not non_blank:
        return "EMPTY"
    if col_name in DATE_ONLY_COLUMNS:
        return "DATE"
    if col_name.endswith("_at") or col_name.endswith("_time") or col_name.endswith("_datetime"):
        return "DATETIME"
    if col_name.endswith("_id") or col_name in {"transaction_reference", "test_code", "medicine_code", "name_token", "phone_token"}:
        return "IDENTIFIER"
    if col_name.endswith("_quantity"):
        return "INTEGER"
    if any(k in col_name for k in ("charge", "discount", "amount")):
        return "DECIMAL"
    if col_name == "active_flag":
        return "FLAG"
    return "STRING"


def _to_float(val: Any) -> float | None:
    if is_blank(val):
        return None
    try:
        return float(str(val).strip())
    except ValueError:
        return None


def _count_invalid_dates(df: pd.DataFrame, dataset: str) -> int:
    invalid = 0
    for col in DATE_COLUMNS[dataset]:
        if col not in df.columns:
            continue
        date_only = col in DATE_ONLY_COLUMNS
        for val in df[col]:
            if is_blank(val):
                continue
            _, ok, _ = parse_and_format_datetime(val, date_only=date_only)
            if not ok:
                invalid += 1
    return invalid


def _count_format_variant_dates(df: pd.DataFrame, dataset: str) -> int:
    variants = 0
    for col in DATE_COLUMNS[dataset]:
        if col not in df.columns:
            continue
        date_only = col in DATE_ONLY_COLUMNS
        for val in df[col]:
            if is_blank(val):
                continue
            _, ok, modified = parse_and_format_datetime(val, date_only=date_only)
            if ok and modified:
                variants += 1
    return variants


def _count_invalid_statuses(df: pd.DataFrame, dataset: str) -> tuple[int, int]:
    """Return (invalid_status_count, variant_status_count)."""
    scol = STATUS_COLUMN[dataset]
    if not scol or scol not in df.columns:
        return 0, 0
    invalid = 0
    variant = 0
    for val in df[scol]:
        _, ok, modified = standardize_status(dataset, val)
        if not ok:
            invalid += 1
        elif modified:
            variant += 1
    return invalid, variant


def _build_norm_id_set(df: pd.DataFrame, col: str) -> set[str]:
    result: set[str] = set()
    if col not in df.columns:
        return result
    for val in df[col]:
        norm, _ = standardize_identifier(val)
        if norm:
            result.add(norm)
    return result


def profile_all_sources(config: dict[str, Any] | None = None, base_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """Profile all 10 raw CSV datasets and export all profiling/discovery CSV reports."""
    cfg = config or load_config()
    dirs = ensure_directories(cfg, base_dir=base_dir)
    logger = setup_logger("member1.profiling", dirs["logs_dir"])
    raw_dir = dirs["raw_dir"]
    reports_dir = dirs["reports_dir"]

    logger.info("Starting read-only profiling of raw datasets in %s", raw_dir)

    raw_dfs: dict[str, pd.DataFrame] = {}
    for name in DATASET_ORDER:
        path = raw_dir / f"{name}.csv"
        if not path.exists():
            raise FileNotFoundError(f"Raw source dataset missing: {path}")
        raw_dfs[name] = read_raw_csv(path)

    # Reference ID sets for foreign-key discovery (using normalized raw IDs)
    dept_ids = _build_norm_id_set(raw_dfs["department_master"], "department_id")
    inactive_depts: set[str] = set()
    for _, row in raw_dfs["department_master"].iterrows():
        did, _ = standardize_identifier(row.get("department_id", ""))
        flg, ok, _ = standardize_code_with_map(row.get("active_flag", ""), ACTIVE_FLAG_SYNONYMS)
        if did and ok and flg == "N":
            inactive_depts.add(did)

    pat_ids = _build_norm_id_set(raw_dfs["patient_master"], "patient_id")
    apt_ids = _build_norm_id_set(raw_dfs["appointments"], "appointment_id")
    vis_ids = _build_norm_id_set(raw_dfs["visits"], "visit_id")
    rx_ids = _build_norm_id_set(raw_dfs["prescriptions"], "prescription_id")
    bill_ids = _build_norm_id_set(raw_dfs["bills"], "bill_id")
    valid_meds = set(cfg["reference_vocabularies"]["medicine_codes"])
    tolerance = float(cfg["validation_thresholds"]["bill_total_tolerance"])
    max_rx_qty = int(cfg["validation_thresholds"]["max_prescribed_quantity"])
    max_disp_qty = int(cfg["validation_thresholds"]["max_dispensed_quantity"])

    # Prescription -> medicine_code map (for detecting mismatch in profiling)
    rx_med_map: dict[str, set[str]] = {}
    for _, row in raw_dfs["prescriptions"].iterrows():
        rid, _ = standardize_identifier(row.get("prescription_id", ""))
        med, _ = standardize_identifier(row.get("medicine_code", ""))
        if rid and med:
            rx_med_map.setdefault(rid, set()).add(med)

    source_profile_rows: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []
    null_rows: list[dict[str, Any]] = []
    dup_rows: list[dict[str, Any]] = []
    ref_rows: list[dict[str, Any]] = []
    s2t_rows: list[dict[str, Any]] = []
    dd_rows: list[dict[str, Any]] = []

    def check_fk(dataset: str, col: str, target_dataset: str, target_set: set[str], allow_blank: bool = False, extra_inactive: set[str] | None = None) -> int:
        df = raw_dfs[dataset]
        if col not in df.columns:
            return 0
        viol_count = 0
        missing_count = 0
        inactive_count = 0
        null_samples: list[str] = []
        invalid_samples: list[str] = []
        for idx, raw_val in enumerate(df[col], start=1):
            norm, _ = standardize_identifier(raw_val)
            if not norm:
                if not allow_blank:
                    missing_count += 1
                    if len(null_samples) < 5:
                        null_samples.append(f"row:{idx}=NULL")
                continue
            if norm not in target_set:
                viol_count += 1
                if len(invalid_samples) < 5:
                    invalid_samples.append(f"row:{idx}={norm}")
            elif extra_inactive and norm in extra_inactive:
                inactive_count += 1

        if missing_count > 0:
            ref_rows.append(
                {
                    "source_dataset": dataset,
                    "source_column": col,
                    "referenced_dataset": target_dataset,
                    "issue_type": "NULL_FOREIGN_KEY",
                    "violation_count": missing_count,
                    "total_rows": len(df),
                    "violation_pct": round(100.0 * missing_count / max(1, len(df)), 3),
                    "sample_values": "|".join(null_samples[:3]),
                }
            )
        if viol_count > 0:
            ref_rows.append(
                {
                    "source_dataset": dataset,
                    "source_column": col,
                    "referenced_dataset": target_dataset,
                    "issue_type": "INVALID_FOREIGN_KEY",
                    "violation_count": viol_count,
                    "total_rows": len(df),
                    "violation_pct": round(100.0 * viol_count / max(1, len(df)), 3),
                    "sample_values": "|".join(invalid_samples[:5]),
                }
            )
        if inactive_count > 0:
            ref_rows.append(
                {
                    "source_dataset": dataset,
                    "source_column": col,
                    "referenced_dataset": target_dataset,
                    "issue_type": "INACTIVE_DEPARTMENT_REF",
                    "violation_count": inactive_count,
                    "total_rows": len(df),
                    "violation_pct": round(100.0 * inactive_count / max(1, len(df)), 3),
                    "sample_values": "|".join(sorted(extra_inactive or set())),
                }
            )
        return missing_count + viol_count

    fk_counts_by_dataset: dict[str, int] = {d: 0 for d in DATASET_ORDER}
    fk_counts_by_dataset["appointments"] += check_fk("appointments", "patient_id", "patient_master", pat_ids)
    fk_counts_by_dataset["appointments"] += check_fk("appointments", "department_id", "department_master", dept_ids, extra_inactive=inactive_depts)
    fk_counts_by_dataset["visits"] += check_fk("visits", "appointment_id", "appointments", apt_ids, allow_blank=True)
    fk_counts_by_dataset["visits"] += check_fk("visits", "patient_id", "patient_master", pat_ids)
    fk_counts_by_dataset["visits"] += check_fk("visits", "department_id", "department_master", dept_ids, extra_inactive=inactive_depts)
    fk_counts_by_dataset["lab_orders"] += check_fk("lab_orders", "visit_id", "visits", vis_ids)
    fk_counts_by_dataset["prescriptions"] += check_fk("prescriptions", "visit_id", "visits", vis_ids)
    fk_counts_by_dataset["pharmacy_dispensing"] += check_fk("pharmacy_dispensing", "prescription_id", "prescriptions", rx_ids)
    fk_counts_by_dataset["bills"] += check_fk("bills", "visit_id", "visits", vis_ids)
    fk_counts_by_dataset["payments"] += check_fk("payments", "bill_id", "bills", bill_ids)
    fk_counts_by_dataset["admissions_discharge"] += check_fk("admissions_discharge", "patient_id", "patient_master", pat_ids)
    fk_counts_by_dataset["admissions_discharge"] += check_fk("admissions_discharge", "visit_id", "visits", vis_ids)

    # Medicine code vocabulary / mismatch profiling
    for ds_name in ("prescriptions", "pharmacy_dispensing"):
        df = raw_dfs[ds_name]
        bad_med = sum(1 for v in df["medicine_code"] if standardize_identifier(v)[0] not in valid_meds)
        if bad_med:
            ref_rows.append(
                {
                    "source_dataset": ds_name,
                    "source_column": "medicine_code",
                    "referenced_dataset": "medicine_vocabulary",
                    "issue_type": "UNKNOWN_MEDICINE_CODE",
                    "violation_count": bad_med,
                    "total_rows": len(df),
                    "violation_pct": round(100.0 * bad_med / max(1, len(df)), 3),
                    "sample_values": "MED999|BADMED|UNKMED",
                }
            )
            fk_counts_by_dataset[ds_name] += bad_med

    # Pharmacy dispensing medicine_code mismatch against prescription
    mismatch_count = 0
    for _, row in raw_dfs["pharmacy_dispensing"].iterrows():
        rid, _ = standardize_identifier(row.get("prescription_id", ""))
        med, _ = standardize_identifier(row.get("medicine_code", ""))
        if rid in rx_med_map and med and med in valid_meds and med not in rx_med_map[rid]:
            mismatch_count += 1
    if mismatch_count:
        ref_rows.append(
            {
                "source_dataset": "pharmacy_dispensing",
                "source_column": "medicine_code",
                "referenced_dataset": "prescriptions.medicine_code",
                "issue_type": "MEDICINE_CODE_MISMATCH",
                "violation_count": mismatch_count,
                "total_rows": len(raw_dfs["pharmacy_dispensing"]),
                "violation_pct": round(100.0 * mismatch_count / max(1, len(raw_dfs["pharmacy_dispensing"])), 3),
                "sample_values": "dispensed_med != prescribed_med",
            }
        )
        fk_counts_by_dataset["pharmacy_dispensing"] += mismatch_count

    for name in DATASET_ORDER:
        df = raw_dfs[name]
        row_count = len(df)
        col_count = len(df.columns)
        pk_col = PRIMARY_KEYS[name]
        bk_cols = BUSINESS_KEYS[name]
        target_table, grain_desc = DATASET_GRAINS[name]

        # Normalized business key series
        norm_bk_df = pd.DataFrame({c: df[c].map(lambda v: standardize_identifier(v)[0]) for c in bk_cols})
        bk_non_null_mask = (norm_bk_df != "").all(axis=1)
        exact_dup_count = int(df.duplicated(keep="first").sum())
        bk_dup_count = int(norm_bk_df[bk_non_null_mask].duplicated(keep="first").sum())
        bk_distinct_count = int(norm_bk_df[bk_non_null_mask].drop_duplicates().shape[0])
        null_pk_count = int((norm_bk_df[pk_col] == "").sum()) if pk_col in norm_bk_df.columns else 0

        # Conflicting duplicate business key (same BK, different non-BK attributes)
        dup_bk_groups = norm_bk_df[bk_non_null_mask].duplicated(keep=False)
        dup_bk_rows = df.loc[bk_non_null_mask].loc[dup_bk_groups]
        conflicting_bk_dups = 0
        if not dup_bk_rows.empty:
            exact_in_group = dup_bk_rows.duplicated(keep="first")
            conflicting_bk_dups = max(0, bk_dup_count - int(exact_in_group.sum()))

        dup_rows.append(
            {
                "dataset": name,
                "business_key": "+".join(bk_cols),
                "row_count": row_count,
                "exact_duplicate_rows": exact_dup_count,
                "duplicate_business_key_rows": bk_dup_count,
                "conflicting_business_key_rows": conflicting_bk_dups,
                "distinct_business_keys": bk_distinct_count,
                "null_primary_key_rows": null_pk_count,
            }
        )

        # Also check duplicate transaction_reference in payments
        if name == "payments":
            txn_norm = df["transaction_reference"].map(lambda v: standardize_identifier(v)[0])
            txn_non_null = txn_norm[txn_norm != ""]
            dup_txn = int(txn_non_null.duplicated(keep="first").sum())
            dup_rows.append(
                {
                    "dataset": "payments (txn_ref)",
                    "business_key": "transaction_reference",
                    "row_count": row_count,
                    "exact_duplicate_rows": 0,
                    "duplicate_business_key_rows": dup_txn,
                    "conflicting_business_key_rows": dup_txn,
                    "distinct_business_keys": int(txn_non_null.nunique()),
                    "null_primary_key_rows": int((txn_norm == "").sum()),
                }
            )

        invalid_date_cnt = _count_invalid_dates(df, name)
        variant_date_cnt = _count_format_variant_dates(df, name)
        invalid_status_cnt, variant_status_cnt = _count_invalid_statuses(df, name)

        # Suspicious financial / quantity counts
        suspicious_fin_qty = 0
        if name == "bills":
            for _, r in df.iterrows():
                c, l, p, d, n = (_to_float(r[k]) for k in ("consultation_charge", "lab_charge", "pharmacy_charge", "discount", "net_amount"))
                if any(x is None for x in (c, l, p, d, n)):
                    suspicious_fin_qty += 1
                elif c < 0 or l < 0 or p < 0 or d < 0 or n < 0 or d > (c + l + p) or abs((c + l + p - d) - n) > tolerance:
                    suspicious_fin_qty += 1
        elif name == "payments":
            for v in df["amount"]:
                amt = _to_float(v)
                if amt is None or amt <= 0:
                    suspicious_fin_qty += 1
        elif name == "prescriptions":
            for v in df["prescribed_quantity"]:
                q = _to_float(v)
                if q is None or q <= 0 or q > max_rx_qty or not q.is_integer():
                    suspicious_fin_qty += 1
        elif name == "pharmacy_dispensing":
            for v in df["dispensed_quantity"]:
                q = _to_float(v)
                if q is None or q <= 0 or q > max_disp_qty or not q.is_integer():
                    suspicious_fin_qty += 1

        # Invalid gender/payment_mode checks
        extra_invalid_codes = 0
        if name == "patient_master":
            extra_invalid_codes = sum(1 for v in df["gender_code"] if not standardize_code_with_map(v, GENDER_SYNONYMS, allow_blank=True)[1])
        elif name == "payments":
            extra_invalid_codes = sum(1 for v in df["payment_mode"] if not standardize_code_with_map(v, PAYMENT_MODE_SYNONYMS, allow_blank=False)[1])

        total_null_cells = 0
        for col in df.columns:
            null_cnt = int(sum(1 for v in df[col] if is_blank(v)))
            total_null_cells += null_cnt
            null_pct = round(100.0 * null_cnt / max(1, row_count), 3)
            distinct_cnt = int(df[col].map(lambda v: str(v).strip()).replace("", pd.NA).dropna().nunique())
            sem_type = _infer_semantic_type(df[col], col)
            sample_vals = [str(v) for v in df[col] if not is_blank(v)][:3]

            null_rows.append(
                {
                    "dataset": name,
                    "column_name": col,
                    "row_count": row_count,
                    "null_count": null_cnt,
                    "null_percentage": null_pct,
                    "distinct_non_null_values": distinct_cnt,
                    "inferred_type": sem_type,
                }
            )
            source_profile_rows.append(
                {
                    "dataset_name": name,
                    "column_name": col,
                    "row_count": row_count,
                    "column_count": col_count,
                    "raw_dtype": str(df[col].dtype),
                    "inferred_type": sem_type,
                    "null_count": null_cnt,
                    "null_pct": null_pct,
                    "distinct_count": distinct_cnt,
                    "sample_values": " | ".join(sample_vals),
                }
            )

            desc, req_flag, rule = COLUMN_DESCRIPTIONS.get((name, col), ("Operational source attribute", "N", "Trim/standardize"))
            tgt_type = TARGET_TYPES.get(name, {}).get(col, "VARCHAR(100)")
            s2t_rows.append(
                {
                    "source_file": f"{name}.csv",
                    "source_column": col,
                    "source_type": sem_type,
                    "target_table": target_table,
                    "target_column": col,
                    "target_type": tgt_type,
                    "business_grain": grain_desc,
                    "required_flag": req_flag,
                    "transformation_rule": rule,
                    "downstream_owner": "Member 2 (MySQL Warehouse)",
                }
            )
            dd_rows.append(
                {
                    "dataset": name,
                    "target_table": target_table,
                    "column_name": col,
                    "data_type": tgt_type,
                    "nullable": "NO" if req_flag == "Y" else "YES",
                    "key_type": "PK" if col == pk_col else ("FK" if "FK" in tgt_type else ("BK" if col in bk_cols else "")),
                    "business_grain": grain_desc,
                    "description": desc,
                    "validation_rule": rule,
                }
            )

        summary_rows.append(
            {
                "dataset_name": name,
                "business_grain": grain_desc,
                "row_count": row_count,
                "column_count": col_count,
                "columns": "|".join(df.columns),
                "total_null_cells": total_null_cells,
                "exact_duplicate_rows": exact_dup_count,
                "duplicate_business_key_rows": bk_dup_count,
                "distinct_business_keys": bk_distinct_count,
                "null_primary_key_rows": null_pk_count,
                "invalid_date_timestamp_count": invalid_date_cnt,
                "date_format_variant_count": variant_date_cnt,
                "invalid_status_count": invalid_status_cnt + extra_invalid_codes,
                "status_format_variant_count": variant_status_cnt,
                "potential_fk_violations": fk_counts_by_dataset[name],
                "suspicious_financial_or_qty_rows": suspicious_fin_qty,
            }
        )
        logger.info(
            "Profiled %-22s | rows=%5d | dups=%3d | null_pk=%2d | bad_dt=%2d | bad_sts=%2d | fk_viol=%3d | fin_qty=%3d",
            name, row_count, bk_dup_count, null_pk_count, invalid_date_cnt, invalid_status_cnt, fk_counts_by_dataset[name], suspicious_fin_qty,
        )

    outputs = {
        "source_profile": pd.DataFrame(source_profile_rows),
        "source_profile_summary": pd.DataFrame(summary_rows),
        "duplicate_report": pd.DataFrame(dup_rows),
        "null_analysis": pd.DataFrame(null_rows),
        "invalid_reference_report": pd.DataFrame(ref_rows),
        "source_to_target_mapping": pd.DataFrame(s2t_rows),
        "data_dictionary": pd.DataFrame(dd_rows),
    }

    for report_name, report_df in outputs.items():
        report_df.to_csv(reports_dir / f"{report_name}.csv", index=False, encoding="utf-8")

    logger.info("Exported %d profiling and discovery CSV reports to %s", len(outputs), reports_dir)
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description="Profile all 10 raw CarePoint healthcare datasets.")
    parser.add_argument("--config", type=str, default=None, help="Optional path to YAML config file.")
    args = parser.parse_args()
    cfg = load_config(args.config)
    outputs = profile_all_sources(cfg)
    summary = outputs["source_profile_summary"]
    print("\n=== SOURCE PROFILING SUMMARY ===")
    cols = [
        "dataset_name", "row_count", "column_count", "duplicate_business_key_rows",
        "invalid_date_timestamp_count", "invalid_status_count", "potential_fk_violations",
        "suspicious_financial_or_qty_rows",
    ]
    print(summary[cols].to_string(index=False))


if __name__ == "__main__":
    main()
