"""Shared configuration, metadata, standardization helpers, and logging for Member 1."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "member1_config.yaml"

DATASET_ORDER: list[str] = [
    "department_master",
    "patient_master",
    "appointments",
    "visits",
    "lab_orders",
    "prescriptions",
    "pharmacy_dispensing",
    "bills",
    "payments",
    "admissions_discharge",
]

PRIMARY_KEYS: dict[str, str] = {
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

BUSINESS_KEYS: dict[str, list[str]] = {
    "department_master": ["department_id"],
    "patient_master": ["source_system", "patient_id"],
    "appointments": ["appointment_id"],
    "visits": ["visit_id"],
    "lab_orders": ["lab_order_id"],
    "prescriptions": ["prescription_id"],
    "pharmacy_dispensing": ["dispense_id"],
    "bills": ["bill_id"],
    "payments": ["payment_id"],
    "admissions_discharge": ["admission_id"],
}

STATUS_COLUMN: dict[str, str | None] = {
    "department_master": None,
    "patient_master": None,
    "appointments": "status",
    "visits": "visit_status",
    "lab_orders": "lab_status",
    "prescriptions": "prescription_status",
    "pharmacy_dispensing": "dispense_status",
    "bills": "bill_status",
    "payments": "payment_status",
    "admissions_discharge": "discharge_status",
}

DATE_COLUMNS: dict[str, list[str]] = {
    "department_master": [],
    "patient_master": ["dob", "registration_date", "updated_at"],
    "appointments": ["appointment_datetime", "updated_at"],
    "visits": ["checkin_time", "consultation_start", "consultation_end", "updated_at"],
    "lab_orders": ["ordered_at", "sample_collected_at", "result_ready_at", "updated_at"],
    "prescriptions": ["prescribed_at", "updated_at"],
    "pharmacy_dispensing": ["dispensed_at", "updated_at"],
    "bills": ["bill_date", "updated_at"],
    "payments": ["payment_datetime", "updated_at"],
    "admissions_discharge": ["admitted_at", "discharged_at", "updated_at"],
}

DATE_ONLY_COLUMNS: set[str] = {"dob", "registration_date", "bill_date"}

REQUIRED_COLUMNS: dict[str, list[str]] = {
    "department_master": ["department_id", "department_name", "department_type", "active_flag"],
    "patient_master": ["patient_id", "source_system", "name_token", "registration_date", "updated_at"],
    "appointments": ["appointment_id", "patient_id", "department_id", "doctor_id", "appointment_datetime", "status", "source_system"],
    "visits": ["visit_id", "patient_id", "department_id", "checkin_time", "visit_status"],
    "lab_orders": ["lab_order_id", "visit_id", "test_code", "ordered_at", "lab_status"],
    "prescriptions": ["prescription_id", "visit_id", "medicine_code", "prescribed_quantity", "prescribed_at", "prescription_status"],
    "pharmacy_dispensing": ["dispense_id", "prescription_id", "medicine_code", "dispensed_quantity", "dispensed_at", "dispense_status"],
    "bills": ["bill_id", "visit_id", "bill_date", "consultation_charge", "lab_charge", "pharmacy_charge", "discount", "net_amount", "bill_status"],
    "payments": ["payment_id", "bill_id", "payment_datetime", "amount", "payment_mode", "payment_status", "transaction_reference"],
    "admissions_discharge": ["admission_id", "patient_id", "visit_id", "ward_id", "admitted_at", "discharge_status"],
}

STATUS_SYNONYMS: dict[str, dict[str, str]] = {
    "appointments": {
        "SCHEDULED": "SCHEDULED", "BOOKED": "SCHEDULED", "CONFIRMED": "SCHEDULED", "SCHED": "SCHEDULED",
        "COMPLETED": "COMPLETED", "COMPLETE": "COMPLETED", "COMP": "COMPLETED", "DONE": "COMPLETED",
        "CANCELLED": "CANCELLED", "CANCELED": "CANCELLED", "CANCEL": "CANCELLED", "CNCL": "CANCELLED",
        "NO_SHOW": "NO_SHOW", "NO SHOW": "NO_SHOW", "NO-SHOW": "NO_SHOW", "NOSHOW": "NO_SHOW",
    },
    "visits": {
        "OPEN": "OPEN", "CHECKED_IN": "OPEN", "CHECKED IN": "OPEN",
        "IN_PROGRESS": "IN_PROGRESS", "IN PROGRESS": "IN_PROGRESS", "IN-PROGRESS": "IN_PROGRESS", "ACTIVE": "IN_PROGRESS",
        "COMPLETED": "COMPLETED", "COMPLETE": "COMPLETED", "COMP": "COMPLETED", "CLOSED": "COMPLETED",
        "CANCELLED": "CANCELLED", "CANCELED": "CANCELLED", "CANCEL": "CANCELLED",
        "NO_SHOW": "NO_SHOW", "NO SHOW": "NO_SHOW", "NO-SHOW": "NO_SHOW", "NOSHOW": "NO_SHOW",
    },
    "lab_orders": {
        "ORDERED": "ORDERED", "NEW": "ORDERED", "ORDER_PLACED": "ORDERED",
        "SAMPLE_COLLECTED": "SAMPLE_COLLECTED", "SAMPLE COLLECTED": "SAMPLE_COLLECTED", "COLLECTED": "SAMPLE_COLLECTED",
        "PENDING": "PENDING", "IN_PROCESS": "PENDING", "AWAITING_RESULT": "PENDING",
        "COMPLETED": "COMPLETED", "COMPLETE": "COMPLETED", "READY": "COMPLETED", "RESULT_READY": "COMPLETED",
        "CANCELLED": "CANCELLED", "CANCELED": "CANCELLED", "CANCEL": "CANCELLED",
    },
    "prescriptions": {
        "ACTIVE": "ACTIVE", "ISSUED": "ACTIVE", "PRESCRIBED": "ACTIVE", "OPEN": "ACTIVE",
        "PARTIALLY_DISPENSED": "PARTIALLY_DISPENSED", "PARTIAL": "PARTIALLY_DISPENSED", "PARTIALLY DISPENSED": "PARTIALLY_DISPENSED",
        "DISPENSED": "DISPENSED", "COMPLETED": "DISPENSED", "COMPLETE": "DISPENSED", "FULFILLED": "DISPENSED",
        "CANCELLED": "CANCELLED", "CANCELED": "CANCELLED", "CANCEL": "CANCELLED",
    },
    "pharmacy_dispensing": {
        "DISPENSED": "DISPENSED", "COMPLETED": "DISPENSED", "COMPLETE": "DISPENSED", "FULL": "DISPENSED",
        "PARTIAL": "PARTIAL", "PARTIALLY_DISPENSED": "PARTIAL", "PARTIALLY DISPENSED": "PARTIAL", "UNDER_DISPENSED": "PARTIAL",
        "CANCELLED": "CANCELLED", "CANCELED": "CANCELLED", "CANCEL": "CANCELLED",
    },
    "bills": {
        "ISSUED": "ISSUED", "OPEN": "ISSUED", "GENERATED": "ISSUED", "UNPAID": "ISSUED",
        "PARTIALLY_PAID": "PARTIALLY_PAID", "PARTIAL": "PARTIALLY_PAID", "PARTIALLY PAID": "PARTIALLY_PAID",
        "PAID": "PAID", "SETTLED": "PAID", "CLOSED": "PAID", "COMPLETED": "PAID",
        "REVISED": "REVISED", "CORRECTED": "REVISED", "ADJUSTED": "REVISED",
        "CANCELLED": "CANCELLED", "CANCELED": "CANCELLED", "VOID": "CANCELLED",
    },
    "payments": {
        "SUCCESS": "SUCCESS", "SUCCESSFUL": "SUCCESS", "COMPLETED": "SUCCESS", "COMPLETE": "SUCCESS", "PAID": "SUCCESS",
        "FAILED": "FAILED", "FAIL": "FAILED", "DECLINED": "FAILED", "ERROR": "FAILED",
        "PENDING": "PENDING", "PROCESSING": "PENDING", "INITIATED": "PENDING",
        "REFUNDED": "REFUNDED", "REFUND": "REFUNDED", "REVERSED": "REFUNDED",
    },
    "admissions_discharge": {
        "ADMITTED": "ADMITTED", "ACTIVE": "ADMITTED", "INPATIENT": "ADMITTED", "OPEN": "ADMITTED",
        "DISCHARGED": "DISCHARGED", "COMPLETE": "DISCHARGED", "COMPLETED": "DISCHARGED", "CLOSED": "DISCHARGED",
        "TRANSFERRED": "TRANSFERRED", "TRANSFER": "TRANSFERRED",
        "AMA": "AMA", "AGAINST_MEDICAL_ADVICE": "AMA", "LAMA": "AMA",
    },
}

GENDER_SYNONYMS: dict[str, str] = {
    "M": "M", "MALE": "M", "MAN": "M",
    "F": "F", "FEMALE": "F", "WOMAN": "F",
    "O": "O", "OTHER": "O", "NON_BINARY": "O",
    "U": "U", "UNKNOWN": "U", "UNSPECIFIED": "U",
}

PAYMENT_MODE_SYNONYMS: dict[str, str] = {
    "UPI": "UPI", "G_PAY": "UPI", "PHONEPE": "UPI",
    "CARD": "CARD", "CREDIT_CARD": "CARD", "DEBIT_CARD": "CARD", "CREDIT CARD": "CARD", "DEBIT CARD": "CARD",
    "CASH": "CASH",
    "NET_BANKING": "NET_BANKING", "NETBANKING": "NET_BANKING", "NET BANKING": "NET_BANKING", "NEFT": "NET_BANKING",
    "INSURANCE": "INSURANCE", "TPA": "INSURANCE", "CLAIM": "INSURANCE",
}

ACTIVE_FLAG_SYNONYMS: dict[str, str] = {
    "Y": "Y", "YES": "Y", "TRUE": "Y", "1": "Y", "ACTIVE": "Y",
    "N": "N", "NO": "N", "FALSE": "N", "0": "N", "INACTIVE": "N",
}

SUPPORTED_DATETIME_FORMATS: list[str] = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y/%m/%d",
    "%d-%m-%Y %H:%M:%S",
    "%d-%m-%Y %H:%M",
    "%d-%m-%Y",
    "%m-%d-%Y %H:%M:%S",
    "%m-%d-%Y %H:%M",
    "%m-%d-%Y",
]

CANONICAL_DATETIME_FMT = "%Y-%m-%d %H:%M:%S"
CANONICAL_DATE_FMT = "%Y-%m-%d"


def load_config(config_path: Path | str | None = None) -> dict[str, Any]:
    """Load YAML configuration for Member 1."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    if not isinstance(config, dict):
        raise ValueError(f"Invalid configuration structure in {path}")
    return config


def resolve_path(relative_or_abs: str | Path, base_dir: Path | None = None) -> Path:
    """Resolve a path relative to the repository root (or optional override base_dir)."""
    p = Path(relative_or_abs)
    if p.is_absolute():
        return p
    return (base_dir or REPO_ROOT) / p


def ensure_directories(config: dict[str, Any], base_dir: Path | None = None) -> dict[str, Path]:
    """Ensure all required output directories exist and return their resolved Paths."""
    paths_cfg = config["paths"]
    resolved: dict[str, Path] = {}
    for key, rel in paths_cfg.items():
        directory = resolve_path(rel, base_dir)
        directory.mkdir(parents=True, exist_ok=True)
        resolved[key] = directory
    return resolved


def setup_logger(name: str, logs_dir: Path, filename: str = "member1_pipeline.log") -> logging.Logger:
    """Configure a console + file logger without duplicating handlers across reruns."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if logger.handlers:
        return logger

    formatter = logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")
    file_handler = logging.FileHandler(logs_dir / filename, encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


def utc_now_str() -> str:
    """Return current UTC timestamp in canonical ISO-like format."""
    return datetime.now(timezone.utc).strftime(CANONICAL_DATETIME_FMT)


def is_blank(value: Any) -> bool:
    """Return True if value is None, NaN, or whitespace-only string."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return True
    s = str(value).strip()
    return s == "" or s.lower() in {"nan", "none", "null", "na"}


def standardize_column_name(col: str) -> str:
    """Convert column names to clean snake_case."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", str(col).strip()).strip("_").lower()
    return cleaned


def standardize_identifier(value: Any) -> tuple[str, bool]:
    """Normalize an identifier by trimming whitespace, collapsing inner spaces/hyphens, and uppercasing.

    Returns (normalized_value, was_modified).
    """
    if is_blank(value):
        return "", False
    original = str(value)
    normalized = re.sub(r"[\s]+", "", original.strip()).upper()
    # Keep underscores in tokens/codes (e.g., WARD_GEN_A), only remove accidental hyphens inside PAT-0001 / DEP-001
    if re.match(r"^(PAT|APT|VIS|LAB|RX|DSP|BILL|PAY|ADM|DEP|DOC|MED|TXN)-\d+$", normalized):
        normalized = normalized.replace("-", "")
    was_modified = normalized != original
    return normalized, was_modified


def parse_and_format_datetime(value: Any, date_only: bool = False) -> tuple[str, bool, bool]:
    """Strictly parse a date/datetime value into canonical format.

    Returns (formatted_value, is_valid, was_modified).
    Blank input returns ("", True, False) — caller checks requiredness separately.
    """
    if is_blank(value):
        return "", True, False
    original = str(value).strip()
    canonical_fmt = CANONICAL_DATE_FMT if date_only else CANONICAL_DATETIME_FMT

    for fmt in SUPPORTED_DATETIME_FORMATS:
        try:
            dt = datetime.strptime(original, fmt)
            formatted = dt.strftime(canonical_fmt)
            was_modified = formatted != str(value)
            return formatted, True, was_modified
        except ValueError:
            continue

    return "", False, False


def parse_dt_object(value: str) -> datetime | None:
    """Parse an already-canonicalized date/datetime string back to a datetime object."""
    if is_blank(value):
        return None
    s = str(value).strip()
    for fmt in (CANONICAL_DATETIME_FMT, CANONICAL_DATE_FMT):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def standardize_status(dataset: str, value: Any) -> tuple[str, bool, bool]:
    """Standardize status code for a dataset.

    Returns (canonical_status, is_valid, was_modified).
    """
    if is_blank(value):
        return "", False, False
    original = str(value)
    lookup = re.sub(r"\s+", " ", original.strip()).upper()
    mapping = STATUS_SYNONYMS.get(dataset, {})
    if lookup in mapping:
        canonical = mapping[lookup]
        return canonical, True, canonical != original
    lookup_us = lookup.replace(" ", "_").replace("-", "_")
    if lookup_us in mapping:
        canonical = mapping[lookup_us]
        return canonical, True, canonical != original
    return original.strip().upper(), False, False


def standardize_code_with_map(value: Any, mapping: dict[str, str], allow_blank: bool = False) -> tuple[str, bool, bool]:
    """Standardize a categorical code via a synonym dictionary."""
    if is_blank(value):
        return "", allow_blank, False
    original = str(value)
    lookup = re.sub(r"\s+", " ", original.strip()).upper()
    if lookup in mapping:
        canonical = mapping[lookup]
        return canonical, True, canonical != original
    lookup_us = lookup.replace(" ", "_").replace("-", "_")
    if lookup_us in mapping:
        canonical = mapping[lookup_us]
        return canonical, True, canonical != original
    return original.strip().upper(), False, False


def read_raw_csv(path: Path) -> pd.DataFrame:
    """Read raw CSV preserving exact raw string representations (no NA auto-coercion)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)
