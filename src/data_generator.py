"""Synthetic healthcare source dataset generator for CarePoint Day 10 (Member 1).

Generates all 10 completely synthetic, PII-free CSV datasets with controlled,
documented data-quality issues using a deterministic random seed.
"""

from __future__ import annotations

import argparse
import hashlib
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config_loader import (
    DATASET_ORDER,
    ensure_directories,
    load_config,
    setup_logger,
)

DEPARTMENTS_SEED: list[tuple[str, str, str, str]] = [
    ("DEP001", "General Medicine OPD", "OPD", "Y"),
    ("DEP002", "Cardiology OPD", "OPD", "Y"),
    ("DEP003", "Orthopedics OPD", "OPD", "Y"),
    ("DEP004", "Pediatrics OPD", "OPD", "Y"),
    ("DEP005", "Neurology OPD", "OPD", "Y"),
    ("DEP006", "Dermatology OPD", "OPD", "Y"),
    ("DEP007", "General Surgery IPD", "IPD", "Y"),
    ("DEP008", "Cardiology IPD", "IPD", "Y"),
    ("DEP009", "Obstetrics & Gynecology IPD", "IPD", "Y"),
    ("DEP010", "Intensive Care Unit", "IPD", "Y"),
    ("DEP011", "Emergency & Trauma", "EMERGENCY", "Y"),
    ("DEP012", "Diagnostic Laboratory", "DIAGNOSTICS", "Y"),
    ("DEP013", "Radiology & Imaging", "DIAGNOSTICS", "Y"),
    ("DEP014", "Central Pharmacy", "PHARMACY", "Y"),
    ("DEP015", "Revenue & Billing", "BILLING", "Y"),
    ("DEP016", "Oncology OPD", "OPD", "Y"),
    ("DEP017", "Legacy ENT Annex", "OPD", "N"),
    ("DEP018", "Decommissioned Fever Clinic", "EMERGENCY", "N"),
]


def _make_name_token(rng: random.Random, idx: int) -> str:
    """Create a synthetic non-PII name token like NAME_A83F2B."""
    digest = hashlib.sha256(f"CAREPOINT_SYNTH_{idx}_{rng.randint(1000, 999999)}".encode("utf-8")).hexdigest()
    return f"NAME_{digest[:6].upper()}"


def _random_dt(rng: random.Random, start_dt: datetime, end_dt: datetime) -> datetime:
    delta_seconds = int((end_dt - start_dt).total_seconds())
    return start_dt + timedelta(seconds=rng.randint(0, max(1, delta_seconds)))


def _format_date_variant(dt: datetime, rng: random.Random) -> str:
    """Return an unambiguous alternate date format (DD/MM/YYYY or YYYY/MM/DD or DD-MM-YYYY)."""
    fmt = rng.choice(["%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y"])
    return dt.strftime(fmt)


def _format_datetime_variant(dt: datetime, rng: random.Random) -> str:
    """Return an unambiguous alternate datetime format."""
    fmt = rng.choice(["%Y-%m-%dT%H:%M:%S", "%Y/%m/%d %H:%M:%S", "%d/%m/%Y %H:%M", "%d-%m-%Y %H:%M:%S"])
    return dt.strftime(fmt)


def _late_updated_at(cutoff_dt: datetime, rng: random.Random) -> str:
    """Generate a late-arriving updated_at strictly after batch_cutoff_timestamp."""
    return (cutoff_dt + timedelta(minutes=rng.randint(10, 720))).strftime("%Y-%m-%d %H:%M:%S")


def _status_variant(canonical: str, variants: dict[str, list[str]], rng: random.Random, rate: float) -> str:
    if rng.random() < rate and canonical in variants:
        return rng.choice(variants[canonical])
    return canonical


def _id_variant(identifier: str, rng: random.Random) -> str:
    choice = rng.choice(["lower", "spaces", "hyphen"])
    if choice == "lower":
        return identifier.lower()
    if choice == "spaces":
        return f"  {identifier} "
    if len(identifier) > 3 and identifier[:3].isalpha() and identifier[3:].isdigit():
        return f"{identifier[:3]}-{identifier[3:]}"
    if len(identifier) > 4 and identifier[:4].isalpha() and identifier[4:].isdigit():
        return f"{identifier[:4]}-{identifier[4:]}"
    return f" {identifier.lower()} "


def _generate_department_master(cfg: dict[str, Any], rng: random.Random) -> tuple[pd.DataFrame, list[str], list[str]]:
    rows = [
        {
            "department_id": dep_id,
            "department_name": dep_name,
            "department_type": dep_type,
            "active_flag": flag,
        }
        for dep_id, dep_name, dep_type, flag in DEPARTMENTS_SEED
    ]
    qcfg = cfg["quality_injection_counts"]["department_master"]
    # Format variants on active_flag (safe standardization test)
    if qcfg.get("flag_format_variants", 0) >= 1:
        rows[0]["active_flag"] = "yes"
    if qcfg.get("flag_format_variants", 0) >= 2:
        rows[16]["active_flag"] = "inactive"
    # Exact duplicate row injection
    for i in range(qcfg.get("exact_duplicates", 0)):
        rows.append(dict(rows[i % len(DEPARTMENTS_SEED)]))

    active_ids = [d[0] for d in DEPARTMENTS_SEED if d[3] == "Y"]
    inactive_ids = [d[0] for d in DEPARTMENTS_SEED if d[3] == "N"]
    return pd.DataFrame(rows), active_ids, inactive_ids


def _generate_patient_master(
    cfg: dict[str, Any],
    rng: random.Random,
    np_rng: np.random.Generator,
    start_dt: datetime,
    cutoff_dt: datetime,
) -> tuple[pd.DataFrame, list[str]]:
    target = int(cfg["dataset_targets"]["patient_master"])
    qcfg = cfg["quality_injection_counts"]["patient_master"]
    vocab = cfg["reference_vocabularies"]
    patient_systems = ["OPD_SYS", "IPD_SYS", "EMERG_SYS", "BILL_SYS"]
    genders = ["M", "F", "O"]
    gender_weights = [0.49, 0.49, 0.02]

    rows: list[dict[str, Any]] = []
    valid_patient_ids: list[str] = []
    reg_end = cutoff_dt - timedelta(days=2)

    for i in range(1, target + 1):
        pid = f"PAT{i:06d}"
        sys_name = rng.choice(patient_systems)
        name_tok = _make_name_token(rng, i)
        dob_year = int(np_rng.integers(1940, 2024))
        dob_dt = datetime(dob_year, rng.randint(1, 12), rng.randint(1, 28))
        gender = str(np_rng.choice(genders, p=gender_weights))
        phone_tok = f"PHONE_TOKEN_{i:05d}"
        city = rng.choice(vocab["cities"])
        reg_dt = _random_dt(rng, start_dt, reg_end)
        upd_dt = _random_dt(rng, reg_dt, cutoff_dt - timedelta(minutes=5))

        rows.append(
            {
                "patient_id": pid,
                "source_system": sys_name,
                "name_token": name_tok,
                "dob": dob_dt.strftime("%Y-%m-%d"),
                "gender_code": gender,
                "phone_token": phone_tok,
                "city": city,
                "registration_date": reg_dt.strftime("%Y-%m-%d"),
                "updated_at": upd_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        valid_patient_ids.append(pid)

    base_count = len(rows)

    # Missing optional attributes on a subset of base rows (warning level)
    for idx in rng.sample(range(base_count), int(base_count * qcfg["missing_dob_rate"])):
        rows[idx]["dob"] = ""
    for idx in rng.sample(range(base_count), int(base_count * qcfg["missing_gender_rate"])):
        rows[idx]["gender_code"] = ""
    for idx in rng.sample(range(base_count), int(base_count * qcfg["missing_phone_rate"])):
        rows[idx]["phone_token"] = ""
    for idx in rng.sample(range(base_count), int(base_count * qcfg["missing_city_rate"])):
        rows[idx]["city"] = ""

    # Format variants (gender, dates, IDs)
    fmt_indices = rng.sample(range(base_count), int(base_count * qcfg["format_variant_rate"]))
    for idx in fmt_indices:
        g = rows[idx]["gender_code"]
        if g == "M":
            rows[idx]["gender_code"] = rng.choice(["m", "Male", "MALE"])
        elif g == "F":
            rows[idx]["gender_code"] = rng.choice(["f", "Female", "FEMALE"])
        elif g == "O":
            rows[idx]["gender_code"] = rng.choice(["o", "Other"])
        if rows[idx]["dob"]:
            dt = datetime.strptime(rows[idx]["dob"], "%Y-%m-%d")
            rows[idx]["dob"] = _format_date_variant(dt, rng)
        if rows[idx]["registration_date"]:
            dt = datetime.strptime(rows[idx]["registration_date"], "%Y-%m-%d")
            rows[idx]["registration_date"] = _format_date_variant(dt, rng)
        upd = datetime.strptime(rows[idx]["updated_at"], "%Y-%m-%d %H:%M:%S")
        rows[idx]["updated_at"] = _format_datetime_variant(upd, rng)

    for idx in rng.sample(range(base_count), qcfg["id_format_variant_count"]):
        rows[idx]["patient_id"] = _id_variant(rows[idx]["patient_id"], rng)

    # Protected clean candidate indices for deterministic identity test scenarios
    clean_pool = [
        i for i in range(100, base_count - 200)
        if rows[i]["dob"] and "-" in rows[i]["dob"] and len(rows[i]["dob"]) == 10
        and rows[i]["gender_code"] in {"M", "F", "O"}
        and rows[i]["phone_token"]
        and rows[i]["patient_id"].startswith("PAT")
    ]
    rng.shuffle(clean_pool)

    next_pid_num = target + 1
    # 1. Cross-system EXACT matches (different patient_id & source_system, same 4 attrs -> merge!)
    n_exact_match = qcfg["cross_system_exact_matches"]
    exact_match_indices = clean_pool[:n_exact_match]
    for idx in exact_match_indices:
        src = rows[idx]
        alt_sys = rng.choice([s for s in patient_systems if s != src["source_system"]])
        new_pid = f"PAT{next_pid_num:06d}"
        next_pid_num += 1
        src_reg_dt = datetime.strptime(src["registration_date"], "%Y-%m-%d")
        rows.append(
            {
                "patient_id": new_pid,
                "source_system": alt_sys,
                "name_token": src["name_token"],
                "dob": src["dob"],
                "gender_code": src["gender_code"],
                "phone_token": src["phone_token"],
                "city": src["city"],
                "registration_date": src["registration_date"],
                "updated_at": _random_dt(rng, src_reg_dt, cutoff_dt - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        valid_patient_ids.append(new_pid)

    # 2. Uncertain partial matches (same name_token + dob, missing/different phone_token -> UNRESOLVED!)
    n_unc = qcfg["uncertain_partial_matches"]
    unc_indices = clean_pool[n_exact_match : n_exact_match + n_unc]
    for j, idx in enumerate(unc_indices):
        src = rows[idx]
        alt_sys = rng.choice([s for s in patient_systems if s != src["source_system"]])
        new_pid = f"PAT{next_pid_num:06d}"
        next_pid_num += 1
        src_reg_dt = datetime.strptime(src["registration_date"], "%Y-%m-%d")
        rows.append(
            {
                "patient_id": new_pid,
                "source_system": alt_sys,
                "name_token": src["name_token"],
                "dob": src["dob"],
                "gender_code": src["gender_code"] if j % 3 != 0 else ("F" if src["gender_code"] == "M" else "M"),
                "phone_token": "" if j % 2 == 0 else f"PHONE_TOKEN_UNC_{j:04d}",
                "city": rng.choice(vocab["cities"]),
                "registration_date": src["registration_date"],
                "updated_at": _random_dt(rng, src_reg_dt, cutoff_dt - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    # 3. Name-only collisions (same name_token ONLY; different dob, phone, gender -> NEVER merge!)
    n_name = qcfg["name_only_collisions"]
    name_indices = clean_pool[n_exact_match + n_unc : n_exact_match + n_unc + n_name]
    for j, idx in enumerate(name_indices):
        src = rows[idx]
        alt_sys = rng.choice([s for s in patient_systems if s != src["source_system"]])
        new_pid = f"PAT{next_pid_num:06d}"
        next_pid_num += 1
        orig_year = int(src["dob"][:4])
        diff_year = orig_year - 12 if orig_year > 1975 else orig_year + 14
        src_reg_dt = datetime.strptime(src["registration_date"], "%Y-%m-%d")
        rows.append(
            {
                "patient_id": new_pid,
                "source_system": alt_sys,
                "name_token": src["name_token"],
                "dob": f"{diff_year}-{(j % 12) + 1:02d}-{(j % 25) + 1:02d}",
                "gender_code": "F" if src["gender_code"] == "M" else "M",
                "phone_token": f"PHONE_TOKEN_DIFF_{j:04d}",
                "city": rng.choice(vocab["cities"]),
                "registration_date": src["registration_date"],
                "updated_at": _random_dt(rng, src_reg_dt, cutoff_dt - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        valid_patient_ids.append(new_pid)

    # 4. Incident Card 13: Cross-system patient_id COLLISION (same patient_id, DIFFERENT people!)
    n_col = qcfg["cross_system_id_collisions"]
    for c in range(1, n_col + 1):
        col_pid = f"PAT900{c:03d}"
        rows.append(
            {
                "patient_id": col_pid,
                "source_system": "OPD_SYS",
                "name_token": f"NAME_COL{c:02d}A",
                "dob": f"{1970 + c}-04-12",
                "gender_code": "M",
                "phone_token": f"PHONE_TOKEN_COLA_{c:03d}",
                "city": "Chennai",
                "registration_date": "2026-03-10",
                "updated_at": "2026-03-10 10:15:00",
            }
        )
        rows.append(
            {
                "patient_id": col_pid,
                "source_system": "EMERG_SYS",
                "name_token": f"NAME_COL{c:02d}B",
                "dob": f"{1994 + (c % 5)}-11-22",
                "gender_code": "F",
                "phone_token": f"PHONE_TOKEN_COLB_{c:03d}",
                "city": "Mumbai",
                "registration_date": "2026-07-18",
                "updated_at": "2026-07-18 22:40:00",
            }
        )

    # Reserve tail range for critical-defect injections so identity pairs stay clean
    tail_pool = list(range(base_count - 180, base_count))
    rng.shuffle(tail_pool)
    cursor = 0

    def take_tail(n: int) -> list[int]:
        nonlocal cursor
        chosen = tail_pool[cursor : cursor + n]
        cursor += n
        return chosen

    # Null patient_id rows
    for _ in range(qcfg["null_patient_id"]):
        rows.append(
            {
                "patient_id": "",
                "source_system": rng.choice(patient_systems),
                "name_token": _make_name_token(rng, rng.randint(800000, 999999)),
                "dob": "1988-05-14",
                "gender_code": rng.choice(["M", "F"]),
                "phone_token": f"PHONE_TOKEN_NUL_{rng.randint(100,999)}",
                "city": rng.choice(vocab["cities"]),
                "registration_date": "2026-05-01",
                "updated_at": "2026-05-01 09:00:00",
            }
        )

    # Invalid dates (kept in reserved tail — remove from valid_patient_ids? Keep raw references realistic)
    invalid_date_pids: set[str] = set()
    for idx in take_tail(qcfg["invalid_date_count"]):
        rows[idx]["dob"] = rng.choice(["2025-02-30", "1999-13-40", "INVALID_DATE", "2035-01-01"])
        invalid_date_pids.add(rows[idx]["patient_id"].strip().upper())

    for idx in take_tail(qcfg["invalid_gender_count"]):
        rows[idx]["gender_code"] = rng.choice(["X", "ZZ", "INVALID", "9"])
        invalid_date_pids.add(rows[idx]["patient_id"].strip().upper())

    for idx in take_tail(qcfg["invalid_chronology_count"]):
        rows[idx]["registration_date"] = "2026-08-20"
        rows[idx]["updated_at"] = "2026-08-10 10:00:00"
        invalid_date_pids.add(rows[idx]["patient_id"].strip().upper())

    # Exact duplicate rows
    dup_candidates = clean_pool[n_exact_match + n_unc + n_name : n_exact_match + n_unc + n_name + qcfg["exact_duplicates"]]
    for idx in dup_candidates:
        rows.append(dict(rows[idx]))

    # Conflicting same-(source_system, patient_id) duplicates
    conf_candidates = clean_pool[
        n_exact_match + n_unc + n_name + qcfg["exact_duplicates"] :
        n_exact_match + n_unc + n_name + qcfg["exact_duplicates"] + qcfg["conflicting_pk_duplicates"]
    ]
    for j, idx in enumerate(conf_candidates):
        dup = dict(rows[idx])
        dup["name_token"] = f"NAME_CONF_{j:04d}"
        dup["dob"] = f"{1965 + (j % 30)}-09-15"
        dup["updated_at"] = "2026-12-28 12:00:00"
        rows.append(dup)

    # Filter out intentionally corrupted patient_ids from downstream FK pool
    # Also exclude conflicting PKs and uncertain secondary IDs (already excluded)
    conf_pids = {rows[idx]["patient_id"].strip().upper() for idx in conf_candidates}
    usable_pids = [p for p in valid_patient_ids if p not in invalid_date_pids and p not in conf_pids]
    # Deduplicate preserving order
    seen: set[str] = set()
    usable_unique = [p for p in usable_pids if not (p in seen or seen.add(p))]
    return pd.DataFrame(rows), usable_unique


def _generate_appointments(
    cfg: dict[str, Any],
    rng: random.Random,
    valid_patient_ids: list[str],
    active_depts: list[str],
    inactive_depts: list[str],
    start_dt: datetime,
    cutoff_dt: datetime,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    target = int(cfg["dataset_targets"]["appointments"])
    qcfg = cfg["quality_injection_counts"]["appointments"]
    clinical_depts = [d for d in active_depts if d not in {"DEP014", "DEP015"}]
    doctors = [f"DOC{i:03d}" for i in range(1, 61)]
    statuses = ["COMPLETED", "COMPLETED", "COMPLETED", "SCHEDULED", "CANCELLED", "NO_SHOW"]
    status_vars = {
        "COMPLETED": ["Completed", "completed", "COMPLETE", "comp"],
        "SCHEDULED": ["Scheduled", "scheduled", "BOOKED"],
        "CANCELLED": ["Cancelled", "canceled", "CANCEL"],
        "NO_SHOW": ["No Show", "no-show", "NOSHOW"],
    }
    sources = ["OPD_SYS", "IPD_SYS", "EMERG_SYS"]

    rows: list[dict[str, Any]] = []
    valid_apts: list[dict[str, Any]] = []

    for i in range(1, target + 1):
        aid = f"APT{i:06d}"
        pid = rng.choice(valid_patient_ids)
        dep = rng.choice(clinical_depts)
        doc = rng.choice(doctors)
        apt_dt = _random_dt(rng, start_dt, cutoff_dt - timedelta(hours=2))
        upd_dt = _random_dt(rng, apt_dt, cutoff_dt - timedelta(minutes=5))
        canon_status = rng.choice(statuses)
        raw_status = _status_variant(canon_status, status_vars, rng, qcfg["status_variant_rate"])
        raw_dt = _format_datetime_variant(apt_dt, rng) if rng.random() < qcfg["timestamp_variant_rate"] else apt_dt.strftime("%Y-%m-%d %H:%M:%S")
        src_sys = "EMERG_SYS" if dep == "DEP011" else ("IPD_SYS" if dep in {"DEP007", "DEP008", "DEP009", "DEP010"} else rng.choice(sources[:1]))

        rows.append(
            {
                "appointment_id": aid,
                "patient_id": pid,
                "department_id": dep,
                "doctor_id": doc,
                "appointment_datetime": raw_dt,
                "status": raw_status,
                "source_system": src_sys,
                "updated_at": upd_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        valid_apts.append(
            {
                "appointment_id": aid,
                "patient_id": pid,
                "department_id": dep,
                "apt_dt": apt_dt,
                "status": canon_status,
                "idx": i - 1,
            }
        )

    # Injections on dedicated slices at tail so majority remain clean FK targets
    tail = list(range(target - 400, target))
    rng.shuffle(tail)
    t_cur = 0

    def take(n: int) -> list[int]:
        nonlocal t_cur
        sl = tail[t_cur : t_cur + n]
        t_cur += n
        return sl

    bad_apt_idxs: set[int] = set()
    for idx in take(qcfg["null_patient_id"]):
        rows[idx]["patient_id"] = ""
        bad_apt_idxs.add(idx)
    for idx in take(qcfg["invalid_patient_ref"]):
        rows[idx]["patient_id"] = f"PAT999{rng.randint(100, 999)}"
        bad_apt_idxs.add(idx)
    for idx in take(qcfg["unknown_department_ref"]):
        rows[idx]["department_id"] = rng.choice(["DEP999", "DEP888", "DEP777"])
        bad_apt_idxs.add(idx)
    for idx in take(qcfg["inactive_department_ref"]):
        rows[idx]["department_id"] = rng.choice(inactive_depts)
        # Inactive dept is warning (still exists in department_master)
    for idx in take(qcfg["invalid_status_count"]):
        rows[idx]["status"] = rng.choice(["UNKNOWN_STS", "PENDING_XYZ", "BAD_STATUS"])
        bad_apt_idxs.add(idx)
    for idx in take(qcfg["invalid_timestamp_count"]):
        rows[idx]["appointment_datetime"] = rng.choice(["2026-13-45 99:00:00", "NOT_A_TIMESTAMP", "2026-02-30 10:00:00"])
        bad_apt_idxs.add(idx)
    for idx in take(qcfg["late_arrival_count"]):
        rows[idx]["updated_at"] = _late_updated_at(cutoff_dt, rng)

    for idx in rng.sample(range(target - 400), qcfg["id_format_variant_count"]):
        field = rng.choice(["appointment_id", "patient_id", "department_id"])
        rows[idx][field] = _id_variant(rows[idx][field], rng)

    # Null appointment_id rows
    for _ in range(qcfg["null_appointment_id"]):
        rows.append(
            {
                "appointment_id": "",
                "patient_id": rng.choice(valid_patient_ids),
                "department_id": rng.choice(clinical_depts),
                "doctor_id": rng.choice(doctors),
                "appointment_datetime": _random_dt(rng, start_dt, cutoff_dt - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "SCHEDULED",
                "source_system": "OPD_SYS",
                "updated_at": cutoff_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    # Exact duplicate appointments
    for idx in rng.sample(range(target - 450), qcfg["exact_duplicates"]):
        rows.append(dict(rows[idx]))

    # Conflicting duplicate appointment_id
    for idx in rng.sample(range(target - 900, target - 450), qcfg["conflicting_pk_duplicates"]):
        dup = dict(rows[idx])
        dup["status"] = "CANCELLED"
        dup["doctor_id"] = rng.choice(doctors)
        dup["updated_at"] = _late_updated_at(cutoff_dt - timedelta(hours=3), rng)
        rows.append(dup)

    clean_apts = [a for a in valid_apts if a["idx"] not in bad_apt_idxs]
    return pd.DataFrame(rows), clean_apts


def _generate_visits(
    cfg: dict[str, Any],
    rng: random.Random,
    valid_patient_ids: list[str],
    active_depts: list[str],
    clean_apts: list[dict[str, Any]],
    start_dt: datetime,
    cutoff_dt: datetime,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    target = int(cfg["dataset_targets"]["visits"])
    qcfg = cfg["quality_injection_counts"]["visits"]
    clinical_depts = [d for d in active_depts if d not in {"DEP014", "DEP015"}]
    status_vars = {
        "COMPLETED": ["Completed", "completed", "COMPLETE"],
        "IN_PROGRESS": ["In Progress", "in_progress", "in-progress"],
        "OPEN": ["Open", "CHECKED_IN"],
        "CANCELLED": ["Cancelled", "canceled"],
        "NO_SHOW": ["No Show", "NOSHOW"],
    }

    apt_pool = [a for a in clean_apts if a["status"] in {"COMPLETED", "SCHEDULED"}]
    rng.shuffle(apt_pool)

    rows: list[dict[str, Any]] = []
    valid_visits: list[dict[str, Any]] = []

    for i in range(1, target + 1):
        vid = f"VIS{i:06d}"
        is_walkin = rng.random() < qcfg["walkin_no_appointment_rate"] or i > len(apt_pool)
        if is_walkin:
            apt_id = ""
            pid = rng.choice(valid_patient_ids)
            dep = rng.choice(["DEP011", "DEP001", "DEP002", "DEP004", "DEP007", "DEP008", "DEP009", "DEP010"])
            checkin_dt = _random_dt(rng, start_dt, cutoff_dt - timedelta(hours=3))
        else:
            apt = apt_pool[i - 1]
            apt_id = apt["appointment_id"]
            pid = apt["patient_id"]
            dep = apt["department_id"]
            checkin_dt = apt["apt_dt"] + timedelta(minutes=rng.randint(-5, 35))
            if checkin_dt > cutoff_dt - timedelta(hours=2):
                checkin_dt = cutoff_dt - timedelta(hours=2)

        consult_start = checkin_dt + timedelta(minutes=rng.randint(5, 45))
        consult_end = consult_start + timedelta(minutes=rng.randint(8, 40))
        canon_status = rng.choices(["COMPLETED", "IN_PROGRESS", "OPEN", "CANCELLED"], weights=[0.84, 0.06, 0.04, 0.06])[0]
        if canon_status in {"OPEN", "CANCELLED"}:
            c_start_str = ""
            c_end_str = ""
        elif canon_status == "IN_PROGRESS":
            c_start_str = consult_start.strftime("%Y-%m-%d %H:%M:%S")
            c_end_str = ""
        else:
            c_start_str = consult_start.strftime("%Y-%m-%d %H:%M:%S")
            c_end_str = consult_end.strftime("%Y-%m-%d %H:%M:%S")

        if c_start_str and rng.random() < qcfg["timestamp_variant_rate"]:
            c_start_str = _format_datetime_variant(consult_start, rng)
        raw_checkin = _format_datetime_variant(checkin_dt, rng) if rng.random() < qcfg["timestamp_variant_rate"] else checkin_dt.strftime("%Y-%m-%d %H:%M:%S")
        upd_dt = min(cutoff_dt - timedelta(minutes=5), max(checkin_dt, consult_end) + timedelta(minutes=rng.randint(5, 180)))
        src_sys = "EMERG_SYS" if dep == "DEP011" else ("IPD_SYS" if dep in {"DEP007", "DEP008", "DEP009", "DEP010"} else "OPD_SYS")

        rows.append(
            {
                "visit_id": vid,
                "appointment_id": apt_id,
                "patient_id": pid,
                "department_id": dep,
                "checkin_time": raw_checkin,
                "consultation_start": c_start_str,
                "consultation_end": c_end_str,
                "visit_status": _status_variant(canon_status, status_vars, rng, qcfg["status_variant_rate"]),
                "source_system": src_sys,
                "updated_at": upd_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        valid_visits.append(
            {
                "visit_id": vid,
                "patient_id": pid,
                "department_id": dep,
                "checkin_dt": checkin_dt,
                "consult_end": consult_end,
                "status": canon_status,
                "idx": i - 1,
            }
        )

    tail = list(range(target - 360, target))
    rng.shuffle(tail)
    t_cur = 0

    def take(n: int) -> list[int]:
        nonlocal t_cur
        sl = tail[t_cur : t_cur + n]
        t_cur += n
        return sl

    bad_idxs: set[int] = set()
    for idx in take(qcfg["invalid_patient_ref"]):
        rows[idx]["patient_id"] = f"PAT998{rng.randint(100, 999)}"
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_department_ref"]):
        rows[idx]["department_id"] = rng.choice(["DEP999", "DEP888"])
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_appointment_ref"]):
        rows[idx]["appointment_id"] = f"APT999{rng.randint(100, 999)}"
        bad_idxs.add(idx)
    # Incident Card 19: invalid chronology
    for j, idx in enumerate(take(qcfg["invalid_chronology_count"])):
        base = datetime(2026, 6, 15, 10, 0, 0)
        if j % 2 == 0:
            rows[idx]["checkin_time"] = base.strftime("%Y-%m-%d %H:%M:%S")
            rows[idx]["consultation_start"] = (base - timedelta(minutes=25)).strftime("%Y-%m-%d %H:%M:%S")
            rows[idx]["consultation_end"] = (base + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:%S")
        else:
            rows[idx]["checkin_time"] = base.strftime("%Y-%m-%d %H:%M:%S")
            rows[idx]["consultation_start"] = (base + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
            rows[idx]["consultation_end"] = (base + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
        rows[idx]["visit_status"] = "COMPLETED"
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_status_count"]):
        rows[idx]["visit_status"] = rng.choice(["INVALID_VIS", "UNKNOWN"])
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_timestamp_count"]):
        rows[idx]["checkin_time"] = rng.choice(["2026-99-01 00:00:00", "BAD_TS"])
        bad_idxs.add(idx)
    for idx in take(qcfg["late_arrival_count"]):
        rows[idx]["updated_at"] = _late_updated_at(cutoff_dt, rng)

    for idx in rng.sample(range(target - 360), qcfg["id_format_variant_count"]):
        rows[idx]["visit_id"] = _id_variant(rows[idx]["visit_id"], rng)

    for _ in range(qcfg["null_visit_id"]):
        rows.append(
            {
                "visit_id": "",
                "appointment_id": "",
                "patient_id": rng.choice(valid_patient_ids),
                "department_id": rng.choice(clinical_depts),
                "checkin_time": _random_dt(rng, start_dt, cutoff_dt - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
                "consultation_start": "",
                "consultation_end": "",
                "visit_status": "OPEN",
                "source_system": "OPD_SYS",
                "updated_at": cutoff_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    for idx in rng.sample(range(target - 400), qcfg["exact_duplicates"]):
        rows.append(dict(rows[idx]))

    for idx in rng.sample(range(target - 800, target - 400), qcfg["conflicting_pk_duplicates"]):
        dup = dict(rows[idx])
        dup["visit_status"] = "CANCELLED"
        dup["updated_at"] = _late_updated_at(cutoff_dt - timedelta(hours=2), rng)
        rows.append(dup)

    clean_visits = [v for v in valid_visits if v["idx"] not in bad_idxs]
    return pd.DataFrame(rows), clean_visits


def _generate_lab_orders(
    cfg: dict[str, Any],
    rng: random.Random,
    clean_visits: list[dict[str, Any]],
    cutoff_dt: datetime,
) -> pd.DataFrame:
    target = int(cfg["dataset_targets"]["lab_orders"])
    qcfg = cfg["quality_injection_counts"]["lab_orders"]
    test_codes = cfg["reference_vocabularies"]["test_codes"]
    sla_hours = int(cfg["validation_thresholds"]["lab_turnaround_sla_hours"])
    status_vars = {
        "COMPLETED": ["Completed", "completed", "COMPLETE", "READY"],
        "PENDING": ["Pending", "pending"],
        "SAMPLE_COLLECTED": ["Collected", "sample_collected"],
        "ORDERED": ["Ordered", "NEW"],
        "CANCELLED": ["Cancelled", "canceled"],
    }

    rows: list[dict[str, Any]] = []
    for i in range(1, target + 1):
        lid = f"LAB{i:06d}"
        vis = rng.choice(clean_visits)
        ord_dt = vis["checkin_dt"] + timedelta(minutes=rng.randint(15, 90))
        if ord_dt > cutoff_dt - timedelta(hours=4):
            ord_dt = cutoff_dt - timedelta(hours=4)
        sample_dt = ord_dt + timedelta(minutes=rng.randint(10, 120))
        is_pending = rng.random() < qcfg["pending_result_rate"]
        if is_pending:
            canon_status = rng.choice(["PENDING", "SAMPLE_COLLECTED"])
            sample_str = sample_dt.strftime("%Y-%m-%d %H:%M:%S")
            result_str = ""
            upd_dt = min(cutoff_dt - timedelta(minutes=5), sample_dt + timedelta(minutes=30))
        else:
            canon_status = "COMPLETED"
            res_dt = sample_dt + timedelta(minutes=rng.randint(45, sla_hours * 60 - 90))
            if res_dt > cutoff_dt - timedelta(minutes=10):
                res_dt = cutoff_dt - timedelta(minutes=10)
            if res_dt < sample_dt:
                sample_dt = res_dt - timedelta(minutes=20)
            sample_str = sample_dt.strftime("%Y-%m-%d %H:%M:%S")
            result_str = _format_datetime_variant(res_dt, rng) if rng.random() < qcfg["timestamp_variant_rate"] else res_dt.strftime("%Y-%m-%d %H:%M:%S")
            upd_dt = min(cutoff_dt - timedelta(minutes=5), res_dt + timedelta(minutes=10))

        raw_ord = _format_datetime_variant(ord_dt, rng) if rng.random() < qcfg["timestamp_variant_rate"] else ord_dt.strftime("%Y-%m-%d %H:%M:%S")
        rows.append(
            {
                "lab_order_id": lid,
                "visit_id": vis["visit_id"],
                "test_code": rng.choice(test_codes),
                "ordered_at": raw_ord,
                "sample_collected_at": sample_str,
                "result_ready_at": result_str,
                "lab_status": _status_variant(canon_status, status_vars, rng, qcfg["status_variant_rate"]),
                "updated_at": upd_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    tail = list(range(target - 450, target))
    rng.shuffle(tail)
    t_cur = 0

    def take(n: int) -> list[int]:
        nonlocal t_cur
        sl = tail[t_cur : t_cur + n]
        t_cur += n
        return sl

    for idx in take(qcfg["null_visit_id"]):
        rows[idx]["visit_id"] = ""
    for idx in take(qcfg["invalid_visit_ref"]):
        rows[idx]["visit_id"] = f"VIS999{rng.randint(100, 999)}"
    # Incident Card 14: late laboratory results (> SLA turnaround, warning not critical!)
    for idx in take(qcfg["late_result_count"]):
        ord_base = datetime(2026, 9, 10, 9, 0, 0)
        samp_base = ord_base + timedelta(hours=2)
        late_res = ord_base + timedelta(hours=rng.randint(sla_hours + 6, sla_hours + 96))
        rows[idx]["ordered_at"] = ord_base.strftime("%Y-%m-%d %H:%M:%S")
        rows[idx]["sample_collected_at"] = samp_base.strftime("%Y-%m-%d %H:%M:%S")
        rows[idx]["result_ready_at"] = late_res.strftime("%Y-%m-%d %H:%M:%S")
        rows[idx]["lab_status"] = "COMPLETED"
        rows[idx]["updated_at"] = late_res.strftime("%Y-%m-%d %H:%M:%S")
    for j, idx in enumerate(take(qcfg["invalid_chronology_count"])):
        base = datetime(2026, 7, 5, 11, 0, 0)
        rows[idx]["ordered_at"] = base.strftime("%Y-%m-%d %H:%M:%S")
        if j % 2 == 0:
            rows[idx]["sample_collected_at"] = (base - timedelta(minutes=45)).strftime("%Y-%m-%d %H:%M:%S")
            rows[idx]["result_ready_at"] = (base + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
        else:
            rows[idx]["sample_collected_at"] = (base + timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S")
            rows[idx]["result_ready_at"] = (base + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
        rows[idx]["lab_status"] = "COMPLETED"
    for idx in take(qcfg["invalid_status_count"]):
        rows[idx]["lab_status"] = rng.choice(["LAB_ERR", "MYSTERY"])
    for idx in take(qcfg["invalid_timestamp_count"]):
        rows[idx]["ordered_at"] = rng.choice(["BAD_DATE", "2026-02-31 12:00:00"])
    for idx in take(qcfg["late_arrival_count"]):
        rows[idx]["updated_at"] = _late_updated_at(cutoff_dt, rng)

    for _ in range(qcfg["null_lab_order_id"]):
        rows.append(
            {
                "lab_order_id": "",
                "visit_id": rng.choice(clean_visits)["visit_id"],
                "test_code": rng.choice(test_codes),
                "ordered_at": "2026-08-01 10:00:00",
                "sample_collected_at": "",
                "result_ready_at": "",
                "lab_status": "ORDERED",
                "updated_at": "2026-08-01 10:05:00",
            }
        )

    for idx in rng.sample(range(target - 500), qcfg["exact_duplicates"]):
        rows.append(dict(rows[idx]))
    for idx in rng.sample(range(target - 900, target - 500), qcfg["conflicting_pk_duplicates"]):
        dup = dict(rows[idx])
        dup["test_code"] = rng.choice(test_codes)
        dup["lab_status"] = "CANCELLED"
        rows.append(dup)

    return pd.DataFrame(rows)


def _generate_prescriptions(
    cfg: dict[str, Any],
    rng: random.Random,
    clean_visits: list[dict[str, Any]],
    cutoff_dt: datetime,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    target = int(cfg["dataset_targets"]["prescriptions"])
    qcfg = cfg["quality_injection_counts"]["prescriptions"]
    meds = cfg["reference_vocabularies"]["medicine_codes"]
    status_vars = {
        "DISPENSED": ["Dispensed", "dispensed", "COMPLETED"],
        "ACTIVE": ["Active", "active", "ISSUED"],
        "PARTIALLY_DISPENSED": ["Partially Dispensed", "partial"],
        "CANCELLED": ["Cancelled", "canceled"],
    }

    rows: list[dict[str, Any]] = []
    valid_rx: list[dict[str, Any]] = []
    for i in range(1, target + 1):
        rxid = f"RX{i:06d}"
        vis = rng.choice(clean_visits)
        med = rng.choice(meds)
        qty = rng.choice([5, 10, 14, 15, 20, 30, 60])
        rx_dt = min(cutoff_dt - timedelta(hours=1), vis["consult_end"] + timedelta(minutes=rng.randint(2, 30)))
        canon_status = rng.choices(["DISPENSED", "ACTIVE", "PARTIALLY_DISPENSED", "CANCELLED"], weights=[0.74, 0.14, 0.06, 0.06])[0]
        raw_dt = _format_datetime_variant(rx_dt, rng) if rng.random() < qcfg["timestamp_variant_rate"] else rx_dt.strftime("%Y-%m-%d %H:%M:%S")
        upd_dt = min(cutoff_dt - timedelta(minutes=5), rx_dt + timedelta(minutes=rng.randint(5, 120)))

        rows.append(
            {
                "prescription_id": rxid,
                "visit_id": vis["visit_id"],
                "medicine_code": med,
                "prescribed_quantity": str(qty),
                "prescribed_at": raw_dt,
                "prescription_status": _status_variant(canon_status, status_vars, rng, qcfg["status_variant_rate"]),
                "updated_at": upd_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        valid_rx.append(
            {
                "prescription_id": rxid,
                "medicine_code": med,
                "qty": qty,
                "rx_dt": rx_dt,
                "idx": i - 1,
            }
        )

    tail = list(range(target - 300, target))
    rng.shuffle(tail)
    t_cur = 0

    def take(n: int) -> list[int]:
        nonlocal t_cur
        sl = tail[t_cur : t_cur + n]
        t_cur += n
        return sl

    bad_idxs: set[int] = set()
    for idx in take(qcfg["null_visit_id"]):
        rows[idx]["visit_id"] = ""
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_visit_ref"]):
        rows[idx]["visit_id"] = f"VIS998{rng.randint(100, 999)}"
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_quantity_count"]):
        rows[idx]["prescribed_quantity"] = rng.choice(["0", "-5", "-10", "5000", "ABC"])
        bad_idxs.add(idx)
    for idx in take(qcfg["unknown_medicine_count"]):
        rows[idx]["medicine_code"] = rng.choice(["MED999", "BADMED", "MED888"])
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_status_count"]):
        rows[idx]["prescription_status"] = rng.choice(["BAD_RX_STS", "HOLD_X"])
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_timestamp_count"]):
        rows[idx]["prescribed_at"] = "INVALID_RX_DATE"
        bad_idxs.add(idx)
    for idx in take(qcfg["late_arrival_count"]):
        rows[idx]["updated_at"] = _late_updated_at(cutoff_dt, rng)

    for _ in range(qcfg["null_prescription_id"]):
        rows.append(
            {
                "prescription_id": "",
                "visit_id": rng.choice(clean_visits)["visit_id"],
                "medicine_code": rng.choice(meds),
                "prescribed_quantity": "10",
                "prescribed_at": "2026-08-12 14:00:00",
                "prescription_status": "ACTIVE",
                "updated_at": "2026-08-12 14:05:00",
            }
        )

    for idx in rng.sample(range(target - 350), qcfg["exact_duplicates"]):
        rows.append(dict(rows[idx]))
    for idx in rng.sample(range(target - 700, target - 350), qcfg["conflicting_pk_duplicates"]):
        dup = dict(rows[idx])
        dup["prescribed_quantity"] = "99"
        dup["prescription_status"] = "CANCELLED"
        rows.append(dup)

    clean_rx = [r for r in valid_rx if r["idx"] not in bad_idxs]
    return pd.DataFrame(rows), clean_rx


def _generate_pharmacy_dispensing(
    cfg: dict[str, Any],
    rng: random.Random,
    clean_rx: list[dict[str, Any]],
    cutoff_dt: datetime,
) -> pd.DataFrame:
    target = int(cfg["dataset_targets"]["pharmacy_dispensing"])
    qcfg = cfg["quality_injection_counts"]["pharmacy_dispensing"]
    meds = cfg["reference_vocabularies"]["medicine_codes"]
    status_vars = {
        "DISPENSED": ["Dispensed", "dispensed", "COMPLETE", "Completed"],
        "PARTIAL": ["Partial", "partially_dispensed"],
        "CANCELLED": ["Cancelled", "canceled"],
    }

    rx_pool = list(clean_rx)
    rng.shuffle(rx_pool)
    rows: list[dict[str, Any]] = []

    for i in range(1, target + 1):
        did = f"DSP{i:06d}"
        rx = rx_pool[(i - 1) % len(rx_pool)]
        disp_dt = min(cutoff_dt - timedelta(minutes=15), rx["rx_dt"] + timedelta(minutes=rng.randint(15, 240)))
        raw_dt = _format_datetime_variant(disp_dt, rng) if rng.random() < qcfg["timestamp_variant_rate"] else disp_dt.strftime("%Y-%m-%d %H:%M:%S")
        upd_dt = min(cutoff_dt - timedelta(minutes=5), disp_dt + timedelta(minutes=rng.randint(5, 60)))

        rows.append(
            {
                "dispense_id": did,
                "prescription_id": rx["prescription_id"],
                "medicine_code": rx["medicine_code"],
                "dispensed_quantity": str(rx["qty"]),
                "dispensed_at": raw_dt,
                "dispense_status": _status_variant("DISPENSED", status_vars, rng, qcfg["status_variant_rate"]),
                "updated_at": upd_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    tail = list(range(target - 460, target))
    rng.shuffle(tail)
    t_cur = 0

    def take(n: int) -> list[int]:
        nonlocal t_cur
        sl = tail[t_cur : t_cur + n]
        t_cur += n
        return sl

    for idx in take(qcfg["null_prescription_id"]):
        rows[idx]["prescription_id"] = ""
    for idx in take(qcfg["invalid_prescription_ref"]):
        rows[idx]["prescription_id"] = f"RX999{rng.randint(100, 999)}"
    # Incident Card 16: wrong medicine code vs prescription
    for idx in take(qcfg["medicine_mismatch_count"]):
        curr = rows[idx]["medicine_code"]
        rows[idx]["medicine_code"] = rng.choice([m for m in meds if m != curr])
    for idx in take(qcfg["unknown_medicine_count"]):
        rows[idx]["medicine_code"] = rng.choice(["MED999", "UNKMED"])
    # Over-dispensing (warning/reconciliation flag!)
    for idx in take(qcfg["over_dispense_count"]):
        rows[idx]["dispensed_quantity"] = str(int(rows[idx]["dispensed_quantity"]) + rng.randint(2, 15))
    # Under/partial dispensing (warning/reconciliation flag!)
    for idx in take(qcfg["under_dispense_count"]):
        q = int(rows[idx]["dispensed_quantity"])
        rows[idx]["dispensed_quantity"] = str(max(1, q - rng.randint(1, max(1, q // 2))))
        rows[idx]["dispense_status"] = _status_variant("PARTIAL", status_vars, rng, qcfg["status_variant_rate"])
    for idx in take(qcfg["invalid_quantity_count"]):
        rows[idx]["dispensed_quantity"] = rng.choice(["0", "-3", "NAN_QTY", "900"])
    for idx in take(qcfg["invalid_status_count"]):
        rows[idx]["dispense_status"] = rng.choice(["BAD_DISP", "UNKNOWN"])
    for idx in take(qcfg["invalid_timestamp_count"]):
        rows[idx]["dispensed_at"] = "NOT_A_DATE"
    for idx in take(qcfg["late_arrival_count"]):
        rows[idx]["updated_at"] = _late_updated_at(cutoff_dt, rng)

    for _ in range(qcfg["null_dispense_id"]):
        rx = rng.choice(clean_rx)
        rows.append(
            {
                "dispense_id": "",
                "prescription_id": rx["prescription_id"],
                "medicine_code": rx["medicine_code"],
                "dispensed_quantity": "5",
                "dispensed_at": "2026-09-01 11:00:00",
                "dispense_status": "DISPENSED",
                "updated_at": "2026-09-01 11:10:00",
            }
        )

    for idx in rng.sample(range(target - 500), qcfg["exact_duplicates"]):
        rows.append(dict(rows[idx]))
    for idx in rng.sample(range(target - 900, target - 500), qcfg["conflicting_pk_duplicates"]):
        dup = dict(rows[idx])
        dup["dispensed_quantity"] = "2"
        dup["dispense_status"] = "CANCELLED"
        rows.append(dup)

    return pd.DataFrame(rows)


def _generate_bills(
    cfg: dict[str, Any],
    rng: random.Random,
    clean_visits: list[dict[str, Any]],
    cutoff_dt: datetime,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    target = int(cfg["dataset_targets"]["bills"])
    qcfg = cfg["quality_injection_counts"]["bills"]
    status_vars = {
        "PAID": ["Paid", "paid", "SETTLED"],
        "ISSUED": ["Issued", "issued", "OPEN"],
        "PARTIALLY_PAID": ["Partially Paid", "partial"],
        "CANCELLED": ["Cancelled", "canceled"],
        "REVISED": ["Revised", "corrected"],
    }

    rows: list[dict[str, Any]] = []
    valid_bills: list[dict[str, Any]] = []
    for i in range(1, target + 1):
        bid = f"BILL{i:06d}"
        vis = rng.choice(clean_visits)
        b_dt = vis["checkin_dt"].date()
        consult = round(rng.uniform(300, 2500), 2)
        lab = round(rng.choice([0, 0, rng.uniform(250, 4500)]), 2)
        pharm = round(rng.choice([0, rng.uniform(120, 3200)]), 2)
        gross = consult + lab + pharm
        disc = round(rng.choice([0, 0, gross * rng.uniform(0.02, 0.15)]), 2)
        net = round(gross - disc, 2)
        canon_status = rng.choices(["PAID", "ISSUED", "PARTIALLY_PAID", "CANCELLED"], weights=[0.74, 0.12, 0.10, 0.04])[0]
        raw_bdate = _format_date_variant(vis["checkin_dt"], rng) if rng.random() < qcfg["timestamp_variant_rate"] else b_dt.strftime("%Y-%m-%d")
        upd_dt = min(cutoff_dt - timedelta(minutes=10), vis["consult_end"] + timedelta(minutes=rng.randint(20, 480)))

        rows.append(
            {
                "bill_id": bid,
                "visit_id": vis["visit_id"],
                "bill_date": raw_bdate,
                "consultation_charge": f"{consult:.2f}",
                "lab_charge": f"{lab:.2f}",
                "pharmacy_charge": f"{pharm:.2f}",
                "discount": f"{disc:.2f}",
                "net_amount": f"{net:.2f}",
                "bill_status": _status_variant(canon_status, status_vars, rng, qcfg["status_variant_rate"]),
                "updated_at": upd_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        valid_bills.append(
            {
                "bill_id": bid,
                "bill_date": vis["checkin_dt"],
                "net_amount": net,
                "status": canon_status,
                "idx": i - 1,
            }
        )

    tail = list(range(target - 300, target))
    rng.shuffle(tail)
    t_cur = 0

    def take(n: int) -> list[int]:
        nonlocal t_cur
        sl = tail[t_cur : t_cur + n]
        t_cur += n
        return sl

    bad_idxs: set[int] = set()
    for idx in take(qcfg["null_visit_id"]):
        rows[idx]["visit_id"] = ""
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_visit_ref"]):
        rows[idx]["visit_id"] = f"VIS997{rng.randint(100, 999)}"
        bad_idxs.add(idx)
    for idx in take(qcfg["incorrect_total_count"]):
        wrong_net = float(rows[idx]["net_amount"]) + rng.choice([125.50, -80.00, 500.00, 45.75])
        rows[idx]["net_amount"] = f"{max(10.0, wrong_net):.2f}"
        bad_idxs.add(idx)
    for j, idx in enumerate(take(qcfg["negative_value_count"])):
        if j % 3 == 0:
            rows[idx]["consultation_charge"] = "-500.00"
        elif j % 3 == 1:
            rows[idx]["discount"] = "99999.00"
        else:
            rows[idx]["net_amount"] = "-250.00"
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_status_count"]):
        rows[idx]["bill_status"] = rng.choice(["BILL_BAD", "UNKNOWN"])
        bad_idxs.add(idx)
    for idx in take(qcfg["invalid_timestamp_count"]):
        rows[idx]["bill_date"] = rng.choice(["2026-02-30", "BAD_DATE"])
        bad_idxs.add(idx)
    for idx in take(qcfg["late_arrival_count"]):
        rows[idx]["updated_at"] = _late_updated_at(cutoff_dt, rng)

    for _ in range(qcfg["null_bill_id"]):
        rows.append(
            {
                "bill_id": "",
                "visit_id": rng.choice(clean_visits)["visit_id"],
                "bill_date": "2026-09-15",
                "consultation_charge": "500.00",
                "lab_charge": "0.00",
                "pharmacy_charge": "200.00",
                "discount": "0.00",
                "net_amount": "700.00",
                "bill_status": "ISSUED",
                "updated_at": "2026-09-15 12:00:00",
            }
        )

    for idx in rng.sample(range(target - 350), qcfg["exact_duplicates"]):
        rows.append(dict(rows[idx]))

    # Incident Card 18: Revised bill corrections (newer updated_at + valid recomputed total!)
    rev_idxs = rng.sample(range(target - 700, target - 350), qcfg["revised_bill_corrections"])
    for idx in rev_idxs:
        rev = dict(rows[idx])
        c = round(float(rev["consultation_charge"]) + 150.0, 2)
        l = float(rev["lab_charge"])
        p = float(rev["pharmacy_charge"])
        d = float(rev["discount"])
        rev["consultation_charge"] = f"{c:.2f}"
        rev["net_amount"] = f"{round(c + l + p - d, 2):.2f}"
        rev["bill_status"] = rng.choice(["REVISED", "corrected"])
        rev["updated_at"] = (cutoff_dt - timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S")
        rows.append(rev)

    clean_bills = [b for b in valid_bills if b["idx"] not in bad_idxs]
    return pd.DataFrame(rows), clean_bills


def _generate_payments(
    cfg: dict[str, Any],
    rng: random.Random,
    clean_bills: list[dict[str, Any]],
    cutoff_dt: datetime,
) -> pd.DataFrame:
    target = int(cfg["dataset_targets"]["payments"])
    qcfg = cfg["quality_injection_counts"]["payments"]
    modes = ["UPI", "CARD", "CASH", "NET_BANKING", "INSURANCE"]
    mode_vars = {
        "UPI": ["upi", "UPI", "G_PAY"],
        "CARD": ["Card", "CARD", "credit_card"],
        "CASH": ["cash", "CASH"],
        "NET_BANKING": ["NetBanking", "net_banking"],
        "INSURANCE": ["Insurance", "INSURANCE"],
    }
    status_vars = {
        "SUCCESS": ["Success", "success", "COMPLETED", "paid"],
        "FAILED": ["Failed", "failed", "FAIL"],
        "PENDING": ["Pending", "pending"],
        "REFUNDED": ["Refunded", "refunded"],
    }

    rows: list[dict[str, Any]] = []
    n_partial = qcfg["partial_payment_count"]
    n_failed = qcfg["failed_payment_count"]
    n_over = qcfg["overpayment_count"]

    for i in range(1, target + 1):
        pay_id = f"PAY{i:06d}"
        bill = clean_bills[(i - 1) % len(clean_bills)]
        p_dt = min(cutoff_dt - timedelta(minutes=10), bill["bill_date"] + timedelta(hours=rng.randint(1, 36)))
        mode = rng.choice(modes)
        raw_mode = rng.choice(mode_vars[mode]) if rng.random() < qcfg["mode_variant_rate"] else mode
        if i <= n_partial:
            amt = round(max(10.0, bill["net_amount"] * rng.uniform(0.3, 0.7)), 2)
            canon_status = "SUCCESS"
        elif i <= n_partial + n_failed:
            amt = round(bill["net_amount"], 2)
            canon_status = "FAILED"
        elif i <= n_partial + n_failed + n_over:
            amt = round(bill["net_amount"] + rng.uniform(50.0, 300.0), 2)
            canon_status = "SUCCESS"
        else:
            amt = round(bill["net_amount"], 2)
            canon_status = "SUCCESS"

        raw_dt = _format_datetime_variant(p_dt, rng) if rng.random() < qcfg["timestamp_variant_rate"] else p_dt.strftime("%Y-%m-%d %H:%M:%S")
        upd_dt = min(cutoff_dt - timedelta(minutes=5), p_dt + timedelta(minutes=rng.randint(5, 60)))

        rows.append(
            {
                "payment_id": pay_id,
                "bill_id": bill["bill_id"],
                "payment_datetime": raw_dt,
                "amount": f"{amt:.2f}",
                "payment_mode": raw_mode,
                "payment_status": _status_variant(canon_status, status_vars, rng, qcfg["status_variant_rate"]),
                "transaction_reference": f"TXN{i:08d}",
                "updated_at": upd_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    tail = list(range(target - 250, target))
    rng.shuffle(tail)
    t_cur = 0

    def take(n: int) -> list[int]:
        nonlocal t_cur
        sl = tail[t_cur : t_cur + n]
        t_cur += n
        return sl

    for idx in take(qcfg["null_bill_id"]):
        rows[idx]["bill_id"] = ""
    for idx in take(qcfg["orphan_bill_ref_count"]):
        rows[idx]["bill_id"] = f"BILL999{rng.randint(100, 999)}"
    for idx in take(qcfg["invalid_amount_count"]):
        rows[idx]["amount"] = rng.choice(["-150.00", "0.00", "-25.50", "BAD_AMT"])
    for idx in take(qcfg["invalid_status_count"]):
        rows[idx]["payment_status"] = rng.choice(["PAY_ERR", "UNKNOWN"])
    for idx in take(qcfg["invalid_timestamp_count"]):
        rows[idx]["payment_datetime"] = "INVALID_PAY_TS"
    for idx in take(qcfg["late_arrival_count"]):
        rows[idx]["updated_at"] = _late_updated_at(cutoff_dt, rng)

    # Duplicate transaction_reference with distinct payment_id
    dup_txn_idxs = take(qcfg["duplicate_txn_ref_count"])
    for j, idx in enumerate(dup_txn_idxs):
        rows[idx]["transaction_reference"] = rows[n_partial + n_failed + n_over + 10 + j]["transaction_reference"]

    for _ in range(qcfg["null_payment_id"]):
        bill = rng.choice(clean_bills)
        rows.append(
            {
                "payment_id": "",
                "bill_id": bill["bill_id"],
                "payment_datetime": "2026-10-01 12:00:00",
                "amount": f"{bill['net_amount']:.2f}",
                "payment_mode": "UPI",
                "payment_status": "SUCCESS",
                "transaction_reference": f"TXN999{rng.randint(10000, 99999)}",
                "updated_at": "2026-10-01 12:05:00",
            }
        )

    # Incident Card 15: Exact duplicate payment export rows
    for idx in rng.sample(range(n_partial + n_failed + n_over + 50, target - 300), qcfg["exact_duplicates"]):
        rows.append(dict(rows[idx]))
    for idx in rng.sample(range(target - 600, target - 300), qcfg["conflicting_pk_duplicates"]):
        dup = dict(rows[idx])
        dup["amount"] = f"{float(dup['amount']) + 100.0:.2f}"
        dup["payment_status"] = "REFUNDED"
        rows.append(dup)

    return pd.DataFrame(rows)


def _generate_admissions_discharge(
    cfg: dict[str, Any],
    rng: random.Random,
    clean_visits: list[dict[str, Any]],
    cutoff_dt: datetime,
) -> pd.DataFrame:
    target = int(cfg["dataset_targets"]["admissions_discharge"])
    qcfg = cfg["quality_injection_counts"]["admissions_discharge"]
    wards = cfg["reference_vocabularies"]["wards"]
    ipd_visits = [v for v in clean_visits if v["department_id"] in {"DEP007", "DEP008", "DEP009", "DEP010", "DEP011"}]
    if not ipd_visits:
        ipd_visits = clean_visits
    status_vars = {
        "DISCHARGED": ["Discharged", "discharged", "COMPLETE"],
        "ADMITTED": ["Admitted", "admitted", "ACTIVE"],
        "TRANSFERRED": ["Transferred", "transferred"],
        "AMA": ["AMA", "lama"],
    }

    rows: list[dict[str, Any]] = []
    for i in range(1, target + 1):
        aid = f"ADM{i:06d}"
        vis = rng.choice(ipd_visits)
        adm_dt = min(cutoff_dt - timedelta(hours=6), vis["checkin_dt"] + timedelta(minutes=rng.randint(15, 180)))
        is_active = rng.random() < qcfg["pending_discharge_rate"]
        if is_active:
            canon_status = "ADMITTED"
            disch_str = ""
            upd_dt = min(cutoff_dt - timedelta(minutes=5), adm_dt + timedelta(hours=2))
        else:
            canon_status = rng.choices(["DISCHARGED", "TRANSFERRED", "AMA"], weights=[0.90, 0.06, 0.04])[0]
            disch_dt = min(cutoff_dt - timedelta(minutes=15), adm_dt + timedelta(hours=rng.randint(12, 240)))
            disch_str = _format_datetime_variant(disch_dt, rng) if rng.random() < qcfg["timestamp_variant_rate"] else disch_dt.strftime("%Y-%m-%d %H:%M:%S")
            upd_dt = min(cutoff_dt - timedelta(minutes=5), disch_dt + timedelta(minutes=30))

        raw_adm = _format_datetime_variant(adm_dt, rng) if rng.random() < qcfg["timestamp_variant_rate"] else adm_dt.strftime("%Y-%m-%d %H:%M:%S")
        rows.append(
            {
                "admission_id": aid,
                "patient_id": vis["patient_id"],
                "visit_id": vis["visit_id"],
                "ward_id": rng.choice(wards),
                "admitted_at": raw_adm,
                "discharged_at": disch_str,
                "discharge_status": _status_variant(canon_status, status_vars, rng, qcfg["status_variant_rate"]),
                "updated_at": upd_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    tail = list(range(target - 160, target))
    rng.shuffle(tail)
    t_cur = 0

    def take(n: int) -> list[int]:
        nonlocal t_cur
        sl = tail[t_cur : t_cur + n]
        t_cur += n
        return sl

    for idx in take(qcfg["null_visit_id"]):
        rows[idx]["visit_id"] = ""
    for idx in take(qcfg["invalid_visit_ref"]):
        rows[idx]["visit_id"] = f"VIS996{rng.randint(100, 999)}"
    for idx in take(qcfg["invalid_patient_ref"]):
        rows[idx]["patient_id"] = f"PAT996{rng.randint(100, 999)}"
    # Incident Card 19: discharged_at < admitted_at
    for idx in take(qcfg["invalid_chronology_count"]):
        base = datetime(2026, 8, 10, 14, 0, 0)
        rows[idx]["admitted_at"] = base.strftime("%Y-%m-%d %H:%M:%S")
        rows[idx]["discharged_at"] = (base - timedelta(days=rng.randint(1, 5))).strftime("%Y-%m-%d %H:%M:%S")
        rows[idx]["discharge_status"] = "DISCHARGED"
    for idx in take(qcfg["excessive_stay_count"]):
        base = datetime(2025, 1, 10, 10, 0, 0)
        rows[idx]["admitted_at"] = base.strftime("%Y-%m-%d %H:%M:%S")
        rows[idx]["discharged_at"] = (base + timedelta(days=rng.randint(400, 520))).strftime("%Y-%m-%d %H:%M:%S")
        rows[idx]["discharge_status"] = "DISCHARGED"
    for idx in take(qcfg["invalid_status_count"]):
        rows[idx]["discharge_status"] = rng.choice(["ADM_BAD", "UNKNOWN"])
    for idx in take(qcfg["invalid_timestamp_count"]):
        rows[idx]["admitted_at"] = "BAD_ADM_DATE"
    for idx in take(qcfg["late_arrival_count"]):
        rows[idx]["updated_at"] = _late_updated_at(cutoff_dt, rng)

    for _ in range(qcfg["null_admission_id"]):
        vis = rng.choice(ipd_visits)
        rows.append(
            {
                "admission_id": "",
                "patient_id": vis["patient_id"],
                "visit_id": vis["visit_id"],
                "ward_id": rng.choice(wards),
                "admitted_at": "2026-10-05 09:00:00",
                "discharged_at": "",
                "discharge_status": "ADMITTED",
                "updated_at": "2026-10-05 09:10:00",
            }
        )

    for idx in rng.sample(range(target - 200), qcfg["exact_duplicates"]):
        rows.append(dict(rows[idx]))
    for idx in rng.sample(range(target - 350, target - 200), qcfg["conflicting_pk_duplicates"]):
        dup = dict(rows[idx])
        dup["ward_id"] = rng.choice(wards)
        dup["discharge_status"] = "TRANSFERRED"
        rows.append(dup)

    return pd.DataFrame(rows)


def validate_generated_files(raw_dir: Path, config: dict[str, Any]) -> dict[str, int]:
    """Validate that all 10 expected source CSVs exist and meet minimum row counts."""
    counts: dict[str, int] = {}
    min_rows = config["minimum_required_rows"]
    for name in DATASET_ORDER:
        path = raw_dir / f"{name}.csv"
        if not path.exists():
            raise FileNotFoundError(f"Expected generated source file missing: {path}")
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        counts[name] = len(df)
        if len(df) < min_rows[name]:
            raise ValueError(f"{name}.csv has {len(df)} rows, below required minimum {min_rows[name]}")
    return counts


def generate_all_datasets(config: dict[str, Any] | None = None, base_dir: Path | None = None) -> dict[str, int]:
    """Generate all 10 synthetic raw CSV datasets deterministically into data/raw/."""
    cfg = config or load_config()
    dirs = ensure_directories(cfg, base_dir=base_dir)
    logger = setup_logger("member1.generator", dirs["logs_dir"])

    seed = int(cfg["project"]["random_seed"])
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    start_dt = datetime.strptime(cfg["date_window"]["start_date"], "%Y-%m-%d")
    cutoff_dt = datetime.strptime(cfg["project"]["batch_cutoff_timestamp"], "%Y-%m-%d %H:%M:%S")
    raw_dir = dirs["raw_dir"]

    logger.info("Starting synthetic dataset generation (seed=%d) -> %s", seed, raw_dir)

    dept_df, active_depts, inactive_depts = _generate_department_master(cfg, rng)
    pat_df, usable_pids = _generate_patient_master(cfg, rng, np_rng, start_dt, cutoff_dt)
    apt_df, clean_apts = _generate_appointments(cfg, rng, usable_pids, active_depts, inactive_depts, start_dt, cutoff_dt)
    vis_df, clean_visits = _generate_visits(cfg, rng, usable_pids, active_depts, clean_apts, start_dt, cutoff_dt)
    lab_df = _generate_lab_orders(cfg, rng, clean_visits, cutoff_dt)
    rx_df, clean_rx = _generate_prescriptions(cfg, rng, clean_visits, cutoff_dt)
    disp_df = _generate_pharmacy_dispensing(cfg, rng, clean_rx, cutoff_dt)
    bill_df, clean_bills = _generate_bills(cfg, rng, clean_visits, cutoff_dt)
    pay_df = _generate_payments(cfg, rng, clean_bills, cutoff_dt)
    adm_df = _generate_admissions_discharge(cfg, rng, clean_visits, cutoff_dt)

    datasets = {
        "department_master": dept_df,
        "patient_master": pat_df,
        "appointments": apt_df,
        "visits": vis_df,
        "lab_orders": lab_df,
        "prescriptions": rx_df,
        "pharmacy_dispensing": disp_df,
        "bills": bill_df,
        "payments": pay_df,
        "admissions_discharge": adm_df,
    }

    for name in DATASET_ORDER:
        out_path = raw_dir / f"{name}.csv"
        datasets[name].to_csv(out_path, index=False, encoding="utf-8")
        logger.info("Generated %-24s -> %6d rows | %2d cols", f"{name}.csv", len(datasets[name]), len(datasets[name].columns))

    counts = validate_generated_files(raw_dir, cfg)
    logger.info("All 10 raw datasets validated successfully (total rows=%d).", sum(counts.values()))
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate all 10 synthetic CarePoint raw healthcare datasets.")
    parser.add_argument("--config", type=str, default=None, help="Optional path to YAML config file.")
    args = parser.parse_args()
    cfg = load_config(args.config)
    counts = generate_all_datasets(cfg)
    print("\n=== GENERATED RAW DATASETS ===")
    total = 0
    for name in DATASET_ORDER:
        print(f"  {name}.csv : {counts[name]:,} rows")
        total += counts[name]
    print(f"  TOTAL RAW ROWS : {total:,}")


if __name__ == "__main__":
    main()
