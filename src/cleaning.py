"""Data cleaning, standardization, validation, and quarantine module (Member 1).

Classifies every SINGLE input record into exactly one mutually exclusive bucket:
    ACCEPTED | CORRECTED | QUARANTINED | UNRESOLVED | REJECTED

Also tracks overlapping (non-mutually-exclusive) quality/warning flags separately
in validation_scorecard.csv so every figure reconciles 100% with input row counts.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from src.config_loader import (
    ACTIVE_FLAG_SYNONYMS,
    DATASET_ORDER,
    GENDER_SYNONYMS,
    PAYMENT_MODE_SYNONYMS,
    PRIMARY_KEYS,
    ensure_directories,
    is_blank,
    load_config,
    parse_and_format_datetime,
    parse_dt_object,
    read_raw_csv,
    setup_logger,
    standardize_code_with_map,
    standardize_column_name,
    standardize_identifier,
    standardize_status,
    utc_now_str,
)
from src.patient_identity import resolve_patient_identities


def _safe_float(val: Any) -> float | None:
    if is_blank(val):
        return None
    try:
        return float(str(val).strip())
    except ValueError:
        return None


def _safe_pos_int(val: Any) -> tuple[int | None, bool]:
    """Return (int_value, is_valid_int)."""
    if is_blank(val):
        return None, False
    s = str(val).strip()
    try:
        f = float(s)
    except ValueError:
        return None, False
    if not f.is_integer():
        return None, False
    return int(f), True


def _quarantine_entry(
    dataset: str,
    raw_row_num: int,
    original_id: str,
    classification: str,
    reason: str,
    rule: str,
    batch_id: str,
    proc_ts: str,
    raw_row_dict: dict[str, Any],
) -> dict[str, Any]:
    return {
        "source_dataset": dataset,
        "raw_row_num": raw_row_num,
        "original_source_id": original_id,
        "record_classification": classification,
        "rejection_reason": reason,
        "validation_rule": rule,
        "batch_id": batch_id,
        "processing_timestamp": proc_ts,
        "raw_payload_json": json.dumps(raw_row_dict, ensure_ascii=True),
    }


def _clean_department_master(
    df: pd.DataFrame,
    batch_id: str,
    proc_ts: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, int], set[str], set[str]]:
    df = df.copy()
    df.columns = [standardize_column_name(c) for c in df.columns]
    cleaned: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    seen_sigs: set[tuple[str, ...]] = set()
    seen_ids: set[str] = set()
    valid_depts: set[str] = set()
    inactive_depts: set[str] = set()
    warnings_count: dict[str, int] = {}

    for idx, row in df.iterrows():
        rnum = idx + 2
        raw_dict = row.to_dict()
        raw_sig = tuple(str(v).strip() for v in raw_dict.values())
        did, mod_id = standardize_identifier(row["department_id"])
        dname = str(row["department_name"]).strip()
        dtype, mod_dt = standardize_identifier(row["department_type"])
        aflag, ok_flag, mod_flg = standardize_code_with_map(row["active_flag"], ACTIVE_FLAG_SYNONYMS)

        if not did:
            quarantine.append(_quarantine_entry("department_master", rnum, "", "REJECTED", "Null primary key department_id", "RULE_NULL_PK", batch_id, proc_ts, raw_dict))
            continue
        if raw_sig in seen_sigs:
            quarantine.append(_quarantine_entry("department_master", rnum, did, "REJECTED", "Exact duplicate department row", "RULE_EXACT_DUP", batch_id, proc_ts, raw_dict))
            continue
        seen_sigs.add(raw_sig)
        if did in seen_ids:
            quarantine.append(_quarantine_entry("department_master", rnum, did, "QUARANTINED", "Duplicate department_id with conflicting attributes", "RULE_DUP_BK_CONFLICT", batch_id, proc_ts, raw_dict))
            continue
        if not ok_flag or not dname or not dtype:
            quarantine.append(_quarantine_entry("department_master", rnum, did, "QUARANTINED", "Invalid active_flag or missing required department field", "RULE_REQUIRED_OR_FLAG", batch_id, proc_ts, raw_dict))
            continue

        seen_ids.add(did)
        valid_depts.add(did)
        if aflag == "N":
            inactive_depts.add(did)
            warnings_count["INACTIVE_DEPARTMENT"] = warnings_count.get("INACTIVE_DEPARTMENT", 0) + 1
        modified = mod_id or mod_dt or mod_flg or (dname != str(row["department_name"]))
        cls = "CORRECTED" if modified else "ACCEPTED"
        cleaned.append(
            {
                "department_id": did,
                "department_name": dname,
                "department_type": dtype,
                "active_flag": aflag,
                "dq_warnings": "INACTIVE_DEPARTMENT" if aflag == "N" else "",
                "record_classification": cls,
                "batch_id": batch_id,
            }
        )

    return pd.DataFrame(cleaned), quarantine, warnings_count, valid_depts, inactive_depts


def _clean_patient_master(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    identity_result: dict[str, Any],
    batch_id: str,
    proc_ts: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, int], set[str]]:
    df = df.copy()
    df.columns = [standardize_column_name(c) for c in df.columns]
    cutoff_dt = parse_dt_object(cfg["project"]["batch_cutoff_timestamp"])
    min_dob_year = int(cfg["validation_thresholds"]["min_valid_dob_year"])
    max_dob_year = cutoff_dt.year if cutoff_dt else 2026

    source_key_to_cpk = identity_result["source_key_to_cpk"]
    collision_keys = identity_result["collision_source_keys"]
    unresolved_keys = identity_result["unresolved_source_keys"]

    cleaned: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    warnings_count: dict[str, int] = {}
    seen_bk: set[tuple[str, str]] = set()
    seen_raw_sigs: set[tuple[str, ...]] = set()
    clean_patient_ids: set[str] = set()

    for idx, row in df.iterrows():
        rnum = idx + 2
        raw_dict = row.to_dict()
        raw_sig = tuple(str(v).strip() for v in raw_dict.values())

        pid, mod_pid = standardize_identifier(row["patient_id"])
        src_sys, mod_sys = standardize_identifier(row["source_system"])
        name_tok, mod_name = standardize_identifier(row["name_token"])
        dob_fmt, ok_dob, mod_dob = parse_and_format_datetime(row["dob"], date_only=True)
        gender_fmt, ok_gender, mod_gen = standardize_code_with_map(row["gender_code"], GENDER_SYNONYMS, allow_blank=True)
        phone_tok, mod_phone = standardize_identifier(row["phone_token"])
        city = str(row["city"]).strip().title()
        mod_city = city != str(row["city"])
        reg_fmt, ok_reg, mod_reg = parse_and_format_datetime(row["registration_date"], date_only=True)
        upd_fmt, ok_upd, mod_upd = parse_and_format_datetime(row["updated_at"], date_only=False)

        if not pid:
            quarantine.append(_quarantine_entry("patient_master", rnum, "", "REJECTED", "Null primary key patient_id", "RULE_NULL_PK", batch_id, proc_ts, raw_dict))
            continue

        bk = (src_sys, pid)
        if bk in collision_keys:
            quarantine.append(
                _quarantine_entry(
                    "patient_master", rnum, f"{src_sys}|{pid}", "UNRESOLVED",
                    "Incident Card 13: Cross-system patient_id collision with conflicting attributes; unsafe merge blocked",
                    "RULE_COLLISION_GUARD", batch_id, proc_ts, raw_dict,
                )
            )
            continue

        if bk in unresolved_keys:
            # Distinguish same-source conflict vs uncertain partial match
            if bk in identity_result["same_source_conflicts"]:
                quarantine.append(
                    _quarantine_entry(
                        "patient_master", rnum, f"{src_sys}|{pid}", "UNRESOLVED",
                        "Conflicting identity attributes under same (source_system, patient_id); review required",
                        "RULE_SAME_SOURCE_ID_CONFLICT", batch_id, proc_ts, raw_dict,
                    )
                )
            else:
                quarantine.append(
                    _quarantine_entry(
                        "patient_master", rnum, f"{src_sys}|{pid}", "UNRESOLVED",
                        "Uncertain partial identity match (same name_token+dob, missing/conflicting phone/gender)",
                        "RULE_UNCERTAIN_PARTIAL", batch_id, proc_ts, raw_dict,
                    )
                )
            continue

        if raw_sig in seen_raw_sigs or bk in seen_bk:
            quarantine.append(
                _quarantine_entry(
                    "patient_master", rnum, f"{src_sys}|{pid}", "REJECTED",
                    "Exact duplicate patient_master record", "RULE_EXACT_DUP", batch_id, proc_ts, raw_dict,
                )
            )
            continue
        seen_raw_sigs.add(raw_sig)
        seen_bk.add(bk)

        errors: list[tuple[str, str]] = []
        if not name_tok:
            errors.append(("RULE_REQUIRED_FIELD", "Missing required name_token"))
        if not src_sys:
            errors.append(("RULE_REQUIRED_FIELD", "Missing required source_system"))
        if not ok_dob:
            errors.append(("RULE_INVALID_DATE", f"Unparseable dob: {row['dob']}"))
        elif dob_fmt:
            dob_dt = parse_dt_object(dob_fmt)
            if dob_dt and (dob_dt.year < min_dob_year or dob_dt.year > max_dob_year):
                errors.append(("RULE_INVALID_DOB_RANGE", f"DOB out of valid range: {dob_fmt}"))
        if not ok_gender:
            errors.append(("RULE_INVALID_GENDER", f"Invalid gender_code: {row['gender_code']}"))
        if not ok_reg or not reg_fmt:
            errors.append(("RULE_INVALID_DATE", f"Missing or invalid registration_date: {row['registration_date']}"))
        if not ok_upd or not upd_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Missing or invalid updated_at: {row['updated_at']}"))

        if not errors and reg_fmt and upd_fmt:
            reg_dt = parse_dt_object(reg_fmt)
            upd_dt = parse_dt_object(upd_fmt)
            if reg_dt and upd_dt and upd_dt.date() < reg_dt.date():
                errors.append(("RULE_INVALID_CHRONOLOGY", f"updated_at ({upd_fmt}) precedes registration_date ({reg_fmt})"))
            if dob_fmt and reg_dt:
                dob_dt = parse_dt_object(dob_fmt)
                if dob_dt and dob_dt.date() > reg_dt.date():
                    errors.append(("RULE_INVALID_CHRONOLOGY", f"dob ({dob_fmt}) is after registration_date ({reg_fmt})"))

        if errors:
            rules = "|".join(r for r, _ in errors)
            msgs = "; ".join(m for _, m in errors)
            quarantine.append(_quarantine_entry("patient_master", rnum, f"{src_sys}|{pid}", "QUARANTINED", msgs, rules, batch_id, proc_ts, raw_dict))
            continue

        warns: list[str] = []
        if not dob_fmt:
            warns.append("MISSING_OPTIONAL_DOB")
        if not gender_fmt:
            warns.append("MISSING_OPTIONAL_GENDER")
        if not phone_tok:
            warns.append("MISSING_OPTIONAL_PHONE")
        if not city:
            warns.append("MISSING_OPTIONAL_CITY")
        if cutoff_dt and upd_fmt:
            upd_dt = parse_dt_object(upd_fmt)
            if upd_dt and upd_dt > cutoff_dt:
                warns.append("LATE_ARRIVAL")
        for w in warns:
            warnings_count[w] = warnings_count.get(w, 0) + 1

        cpk = source_key_to_cpk.get(bk, "")
        modified = mod_pid or mod_sys or mod_name or mod_dob or mod_gen or mod_phone or mod_city or mod_reg or mod_upd
        cls = "CORRECTED" if modified else "ACCEPTED"
        clean_patient_ids.add(pid)
        cleaned.append(
            {
                "patient_id": pid,
                "source_system": src_sys,
                "canonical_patient_key": cpk,
                "name_token": name_tok,
                "dob": dob_fmt,
                "gender_code": gender_fmt,
                "phone_token": phone_tok,
                "city": city,
                "registration_date": reg_fmt,
                "updated_at": upd_fmt,
                "dq_warnings": "|".join(warns),
                "record_classification": cls,
                "batch_id": batch_id,
            }
        )

    return pd.DataFrame(cleaned), quarantine, warnings_count, clean_patient_ids


def _clean_appointments(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    valid_patients: set[str],
    valid_depts: set[str],
    inactive_depts: set[str],
    batch_id: str,
    proc_ts: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, int], set[str]]:
    df = df.copy()
    df.columns = [standardize_column_name(c) for c in df.columns]
    cutoff_dt = parse_dt_object(cfg["project"]["batch_cutoff_timestamp"])

    cleaned: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    warnings_count: dict[str, int] = {}
    seen_sigs: set[tuple[str, ...]] = set()
    seen_pks: set[str] = set()
    valid_apts: set[str] = set()

    for idx, row in df.iterrows():
        rnum = idx + 2
        raw_dict = row.to_dict()
        raw_sig = tuple(str(v).strip() for v in raw_dict.values())

        aid, mod_aid = standardize_identifier(row["appointment_id"])
        pid, mod_pid = standardize_identifier(row["patient_id"])
        dep, mod_dep = standardize_identifier(row["department_id"])
        doc, mod_doc = standardize_identifier(row["doctor_id"])
        apt_dt_fmt, ok_apt_dt, mod_apt_dt = parse_and_format_datetime(row["appointment_datetime"], date_only=False)
        sts, ok_sts, mod_sts = standardize_status("appointments", row["status"])
        src_sys, mod_sys = standardize_identifier(row["source_system"])
        upd_fmt, ok_upd, mod_upd = parse_and_format_datetime(row["updated_at"], date_only=False)

        if not aid:
            quarantine.append(_quarantine_entry("appointments", rnum, "", "REJECTED", "Null primary key appointment_id", "RULE_NULL_PK", batch_id, proc_ts, raw_dict))
            continue
        if raw_sig in seen_sigs:
            quarantine.append(_quarantine_entry("appointments", rnum, aid, "REJECTED", "Exact duplicate appointment row", "RULE_EXACT_DUP", batch_id, proc_ts, raw_dict))
            continue
        seen_sigs.add(raw_sig)
        if aid in seen_pks:
            quarantine.append(_quarantine_entry("appointments", rnum, aid, "QUARANTINED", "Duplicate appointment_id with conflicting attributes", "RULE_DUP_BK_CONFLICT", batch_id, proc_ts, raw_dict))
            continue

        errors: list[tuple[str, str]] = []
        if not pid:
            errors.append(("RULE_NULL_FK", "Missing patient_id foreign key"))
        elif pid not in valid_patients:
            errors.append(("RULE_INVALID_FK_PATIENT", f"Unknown or quarantined patient_id: {pid}"))
        if not dep or dep not in valid_depts:
            errors.append(("RULE_INVALID_FK_DEPARTMENT", f"Unknown department_id: {dep}"))
        if not doc:
            errors.append(("RULE_REQUIRED_FIELD", "Missing doctor_id"))
        if not ok_apt_dt or not apt_dt_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid appointment_datetime: {row['appointment_datetime']}"))
        if not ok_sts:
            errors.append(("RULE_INVALID_STATUS", f"Invalid appointment status: {row['status']}"))
        if not ok_upd or not upd_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid updated_at: {row['updated_at']}"))

        if errors:
            quarantine.append(_quarantine_entry("appointments", rnum, aid, "QUARANTINED", "; ".join(m for _, m in errors), "|".join(r for r, _ in errors), batch_id, proc_ts, raw_dict))
            continue

        seen_pks.add(aid)
        valid_apts.add(aid)
        warns: list[str] = []
        if dep in inactive_depts:
            warns.append("INACTIVE_DEPARTMENT_REF")
        if cutoff_dt and upd_fmt:
            upd_dt = parse_dt_object(upd_fmt)
            if upd_dt and upd_dt > cutoff_dt:
                warns.append("LATE_ARRIVAL")
        for w in warns:
            warnings_count[w] = warnings_count.get(w, 0) + 1

        modified = mod_aid or mod_pid or mod_dep or mod_doc or mod_apt_dt or mod_sts or mod_sys or mod_upd
        cleaned.append(
            {
                "appointment_id": aid,
                "patient_id": pid,
                "department_id": dep,
                "doctor_id": doc,
                "appointment_datetime": apt_dt_fmt,
                "status": sts,
                "source_system": src_sys,
                "updated_at": upd_fmt,
                "dq_warnings": "|".join(warns),
                "record_classification": "CORRECTED" if modified else "ACCEPTED",
                "batch_id": batch_id,
            }
        )

    return pd.DataFrame(cleaned), quarantine, warnings_count, valid_apts


def _clean_visits(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    valid_patients: set[str],
    valid_depts: set[str],
    inactive_depts: set[str],
    valid_apts: set[str],
    batch_id: str,
    proc_ts: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, int], set[str]]:
    df = df.copy()
    df.columns = [standardize_column_name(c) for c in df.columns]
    cutoff_dt = parse_dt_object(cfg["project"]["batch_cutoff_timestamp"])

    cleaned: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    warnings_count: dict[str, int] = {}
    seen_sigs: set[tuple[str, ...]] = set()
    seen_pks: set[str] = set()
    valid_visits: set[str] = set()

    for idx, row in df.iterrows():
        rnum = idx + 2
        raw_dict = row.to_dict()
        raw_sig = tuple(str(v).strip() for v in raw_dict.values())

        vid, mod_vid = standardize_identifier(row["visit_id"])
        aid, mod_aid = standardize_identifier(row["appointment_id"])
        pid, mod_pid = standardize_identifier(row["patient_id"])
        dep, mod_dep = standardize_identifier(row["department_id"])
        ci_fmt, ok_ci, mod_ci = parse_and_format_datetime(row["checkin_time"], date_only=False)
        cs_fmt, ok_cs, mod_cs = parse_and_format_datetime(row["consultation_start"], date_only=False)
        ce_fmt, ok_ce, mod_ce = parse_and_format_datetime(row["consultation_end"], date_only=False)
        sts, ok_sts, mod_sts = standardize_status("visits", row["visit_status"])
        src_sys, mod_sys = standardize_identifier(row["source_system"])
        upd_fmt, ok_upd, mod_upd = parse_and_format_datetime(row["updated_at"], date_only=False)

        if not vid:
            quarantine.append(_quarantine_entry("visits", rnum, "", "REJECTED", "Null primary key visit_id", "RULE_NULL_PK", batch_id, proc_ts, raw_dict))
            continue
        if raw_sig in seen_sigs:
            quarantine.append(_quarantine_entry("visits", rnum, vid, "REJECTED", "Exact duplicate visit row", "RULE_EXACT_DUP", batch_id, proc_ts, raw_dict))
            continue
        seen_sigs.add(raw_sig)
        if vid in seen_pks:
            quarantine.append(_quarantine_entry("visits", rnum, vid, "QUARANTINED", "Duplicate visit_id with conflicting attributes", "RULE_DUP_BK_CONFLICT", batch_id, proc_ts, raw_dict))
            continue

        errors: list[tuple[str, str]] = []
        if not pid or pid not in valid_patients:
            errors.append(("RULE_INVALID_FK_PATIENT", f"Unknown or invalid patient_id: {pid}"))
        if not dep or dep not in valid_depts:
            errors.append(("RULE_INVALID_FK_DEPARTMENT", f"Unknown department_id: {dep}"))
        if aid and aid not in valid_apts:
            errors.append(("RULE_INVALID_FK_APPOINTMENT", f"Unmatched appointment_id: {aid}"))
        if not ok_ci or not ci_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid checkin_time: {row['checkin_time']}"))
        if not ok_cs:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid consultation_start: {row['consultation_start']}"))
        if not ok_ce:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid consultation_end: {row['consultation_end']}"))
        if not ok_sts:
            errors.append(("RULE_INVALID_STATUS", f"Invalid visit_status: {row['visit_status']}"))
        if not ok_upd or not upd_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid updated_at: {row['updated_at']}"))

        # Incident Card 19: Chronology validation
        if not errors:
            ci_dt = parse_dt_object(ci_fmt)
            cs_dt = parse_dt_object(cs_fmt) if cs_fmt else None
            ce_dt = parse_dt_object(ce_fmt) if ce_fmt else None
            if ci_dt and cs_dt and cs_dt < ci_dt:
                errors.append(("RULE_INVALID_CHRONOLOGY", f"consultation_start ({cs_fmt}) precedes checkin_time ({ci_fmt})"))
            if cs_dt and ce_dt and ce_dt < cs_dt:
                errors.append(("RULE_INVALID_CHRONOLOGY", f"consultation_end ({ce_fmt}) precedes consultation_start ({cs_fmt})"))

        if errors:
            quarantine.append(_quarantine_entry("visits", rnum, vid, "QUARANTINED", "; ".join(m for _, m in errors), "|".join(r for r, _ in errors), batch_id, proc_ts, raw_dict))
            continue

        seen_pks.add(vid)
        valid_visits.add(vid)
        warns: list[str] = []
        if not aid:
            warns.append("WALKIN_NO_APPOINTMENT")
        if dep in inactive_depts:
            warns.append("INACTIVE_DEPARTMENT_REF")
        if cutoff_dt and upd_fmt:
            upd_dt = parse_dt_object(upd_fmt)
            if upd_dt and upd_dt > cutoff_dt:
                warns.append("LATE_ARRIVAL")
        for w in warns:
            warnings_count[w] = warnings_count.get(w, 0) + 1

        modified = mod_vid or mod_aid or mod_pid or mod_dep or mod_ci or mod_cs or mod_ce or mod_sts or mod_sys or mod_upd
        cleaned.append(
            {
                "visit_id": vid,
                "appointment_id": aid,
                "patient_id": pid,
                "department_id": dep,
                "checkin_time": ci_fmt,
                "consultation_start": cs_fmt,
                "consultation_end": ce_fmt,
                "visit_status": sts,
                "source_system": src_sys,
                "updated_at": upd_fmt,
                "dq_warnings": "|".join(warns),
                "record_classification": "CORRECTED" if modified else "ACCEPTED",
                "batch_id": batch_id,
            }
        )

    return pd.DataFrame(cleaned), quarantine, warnings_count, valid_visits


def _clean_lab_orders(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    valid_visits: set[str],
    batch_id: str,
    proc_ts: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, int]]:
    df = df.copy()
    df.columns = [standardize_column_name(c) for c in df.columns]
    cutoff_dt = parse_dt_object(cfg["project"]["batch_cutoff_timestamp"])
    sla_hours = float(cfg["validation_thresholds"]["lab_turnaround_sla_hours"])

    cleaned: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    warnings_count: dict[str, int] = {}
    seen_sigs: set[tuple[str, ...]] = set()
    seen_pks: set[str] = set()

    for idx, row in df.iterrows():
        rnum = idx + 2
        raw_dict = row.to_dict()
        raw_sig = tuple(str(v).strip() for v in raw_dict.values())

        lid, mod_lid = standardize_identifier(row["lab_order_id"])
        vid, mod_vid = standardize_identifier(row["visit_id"])
        tcode, mod_tc = standardize_identifier(row["test_code"])
        ord_fmt, ok_ord, mod_ord = parse_and_format_datetime(row["ordered_at"], date_only=False)
        samp_fmt, ok_samp, mod_samp = parse_and_format_datetime(row["sample_collected_at"], date_only=False)
        res_fmt, ok_res, mod_res = parse_and_format_datetime(row["result_ready_at"], date_only=False)
        sts, ok_sts, mod_sts = standardize_status("lab_orders", row["lab_status"])
        upd_fmt, ok_upd, mod_upd = parse_and_format_datetime(row["updated_at"], date_only=False)

        if not lid:
            quarantine.append(_quarantine_entry("lab_orders", rnum, "", "REJECTED", "Null primary key lab_order_id", "RULE_NULL_PK", batch_id, proc_ts, raw_dict))
            continue
        if raw_sig in seen_sigs:
            quarantine.append(_quarantine_entry("lab_orders", rnum, lid, "REJECTED", "Exact duplicate lab_order row", "RULE_EXACT_DUP", batch_id, proc_ts, raw_dict))
            continue
        seen_sigs.add(raw_sig)
        if lid in seen_pks:
            quarantine.append(_quarantine_entry("lab_orders", rnum, lid, "QUARANTINED", "Duplicate lab_order_id with conflicting attributes", "RULE_DUP_BK_CONFLICT", batch_id, proc_ts, raw_dict))
            continue

        errors: list[tuple[str, str]] = []
        if not vid:
            errors.append(("RULE_NULL_FK", "Missing visit_id foreign key"))
        elif vid not in valid_visits:
            errors.append(("RULE_INVALID_FK_VISIT", f"Unknown or quarantined visit_id: {vid}"))
        if not tcode:
            errors.append(("RULE_REQUIRED_FIELD", "Missing test_code"))
        if not ok_ord or not ord_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid ordered_at: {row['ordered_at']}"))
        if not ok_samp:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid sample_collected_at: {row['sample_collected_at']}"))
        if not ok_res:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid result_ready_at: {row['result_ready_at']}"))
        if not ok_sts:
            errors.append(("RULE_INVALID_STATUS", f"Invalid lab_status: {row['lab_status']}"))
        if not ok_upd or not upd_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid updated_at: {row['updated_at']}"))

        if not errors:
            ord_dt = parse_dt_object(ord_fmt)
            samp_dt = parse_dt_object(samp_fmt) if samp_fmt else None
            res_dt = parse_dt_object(res_fmt) if res_fmt else None
            if ord_dt and samp_dt and samp_dt < ord_dt:
                errors.append(("RULE_INVALID_CHRONOLOGY", f"sample_collected_at ({samp_fmt}) precedes ordered_at ({ord_fmt})"))
            if samp_dt and res_dt and res_dt < samp_dt:
                errors.append(("RULE_INVALID_CHRONOLOGY", f"result_ready_at ({res_fmt}) precedes sample_collected_at ({samp_fmt})"))
            if ord_dt and res_dt and res_dt < ord_dt:
                errors.append(("RULE_INVALID_CHRONOLOGY", f"result_ready_at ({res_fmt}) precedes ordered_at ({ord_fmt})"))

        if errors:
            quarantine.append(_quarantine_entry("lab_orders", rnum, lid, "QUARANTINED", "; ".join(m for _, m in errors), "|".join(r for r, _ in errors), batch_id, proc_ts, raw_dict))
            continue

        seen_pks.add(lid)
        warns: list[str] = []
        ord_dt = parse_dt_object(ord_fmt)
        res_dt = parse_dt_object(res_fmt) if res_fmt else None
        if ord_dt and res_dt and ((res_dt - ord_dt).total_seconds() / 3600.0) > sla_hours:
            warns.append("LATE_LAB_RESULT")
        elif not res_fmt and sts in {"PENDING", "SAMPLE_COLLECTED", "ORDERED"}:
            warns.append("PENDING_LAB_RESULT")
        if cutoff_dt and upd_fmt:
            upd_dt = parse_dt_object(upd_fmt)
            if upd_dt and upd_dt > cutoff_dt:
                warns.append("LATE_ARRIVAL")
        for w in warns:
            warnings_count[w] = warnings_count.get(w, 0) + 1

        modified = mod_lid or mod_vid or mod_tc or mod_ord or mod_samp or mod_res or mod_sts or mod_upd
        cleaned.append(
            {
                "lab_order_id": lid,
                "visit_id": vid,
                "test_code": tcode,
                "ordered_at": ord_fmt,
                "sample_collected_at": samp_fmt,
                "result_ready_at": res_fmt,
                "lab_status": sts,
                "updated_at": upd_fmt,
                "dq_warnings": "|".join(warns),
                "record_classification": "CORRECTED" if modified else "ACCEPTED",
                "batch_id": batch_id,
            }
        )

    return pd.DataFrame(cleaned), quarantine, warnings_count


def _clean_prescriptions(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    valid_visits: set[str],
    batch_id: str,
    proc_ts: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, int], dict[str, tuple[str, int]]]:
    df = df.copy()
    df.columns = [standardize_column_name(c) for c in df.columns]
    cutoff_dt = parse_dt_object(cfg["project"]["batch_cutoff_timestamp"])
    valid_meds = set(cfg["reference_vocabularies"]["medicine_codes"])
    max_qty = int(cfg["validation_thresholds"]["max_prescribed_quantity"])

    cleaned: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    warnings_count: dict[str, int] = {}
    seen_sigs: set[tuple[str, ...]] = set()
    seen_pks: set[str] = set()
    rx_lookup: dict[str, tuple[str, int]] = {}  # prescription_id -> (medicine_code, prescribed_qty)

    for idx, row in df.iterrows():
        rnum = idx + 2
        raw_dict = row.to_dict()
        raw_sig = tuple(str(v).strip() for v in raw_dict.values())

        rid, mod_rid = standardize_identifier(row["prescription_id"])
        vid, mod_vid = standardize_identifier(row["visit_id"])
        med, mod_med = standardize_identifier(row["medicine_code"])
        qty, ok_qty = _safe_pos_int(row["prescribed_quantity"])
        rx_fmt, ok_rx_dt, mod_rx_dt = parse_and_format_datetime(row["prescribed_at"], date_only=False)
        sts, ok_sts, mod_sts = standardize_status("prescriptions", row["prescription_status"])
        upd_fmt, ok_upd, mod_upd = parse_and_format_datetime(row["updated_at"], date_only=False)

        if not rid:
            quarantine.append(_quarantine_entry("prescriptions", rnum, "", "REJECTED", "Null primary key prescription_id", "RULE_NULL_PK", batch_id, proc_ts, raw_dict))
            continue
        if raw_sig in seen_sigs:
            quarantine.append(_quarantine_entry("prescriptions", rnum, rid, "REJECTED", "Exact duplicate prescription row", "RULE_EXACT_DUP", batch_id, proc_ts, raw_dict))
            continue
        seen_sigs.add(raw_sig)
        if rid in seen_pks:
            quarantine.append(_quarantine_entry("prescriptions", rnum, rid, "QUARANTINED", "Duplicate prescription_id with conflicting attributes", "RULE_DUP_BK_CONFLICT", batch_id, proc_ts, raw_dict))
            continue

        errors: list[tuple[str, str]] = []
        if not vid:
            errors.append(("RULE_NULL_FK", "Missing visit_id foreign key"))
        elif vid not in valid_visits:
            errors.append(("RULE_INVALID_FK_VISIT", f"Unknown or quarantined visit_id: {vid}"))
        if med not in valid_meds:
            errors.append(("RULE_UNKNOWN_MEDICINE", f"Unknown medicine_code: {med}"))
        if not ok_qty or qty is None or qty <= 0 or qty > max_qty:
            errors.append(("RULE_INVALID_QUANTITY", f"Invalid prescribed_quantity: {row['prescribed_quantity']}"))
        if not ok_rx_dt or not rx_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid prescribed_at: {row['prescribed_at']}"))
        if not ok_sts:
            errors.append(("RULE_INVALID_STATUS", f"Invalid prescription_status: {row['prescription_status']}"))
        if not ok_upd or not upd_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid updated_at: {row['updated_at']}"))

        if errors:
            quarantine.append(_quarantine_entry("prescriptions", rnum, rid, "QUARANTINED", "; ".join(m for _, m in errors), "|".join(r for r, _ in errors), batch_id, proc_ts, raw_dict))
            continue

        seen_pks.add(rid)
        rx_lookup[rid] = (med, int(qty))
        warns: list[str] = []
        if cutoff_dt and upd_fmt:
            upd_dt = parse_dt_object(upd_fmt)
            if upd_dt and upd_dt > cutoff_dt:
                warns.append("LATE_ARRIVAL")
        for w in warns:
            warnings_count[w] = warnings_count.get(w, 0) + 1

        modified = mod_rid or mod_vid or mod_med or mod_rx_dt or mod_sts or mod_upd
        cleaned.append(
            {
                "prescription_id": rid,
                "visit_id": vid,
                "medicine_code": med,
                "prescribed_quantity": int(qty),
                "prescribed_at": rx_fmt,
                "prescription_status": sts,
                "updated_at": upd_fmt,
                "dq_warnings": "|".join(warns),
                "record_classification": "CORRECTED" if modified else "ACCEPTED",
                "batch_id": batch_id,
            }
        )

    return pd.DataFrame(cleaned), quarantine, warnings_count, rx_lookup


def _clean_pharmacy_dispensing(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    rx_lookup: dict[str, tuple[str, int]],
    batch_id: str,
    proc_ts: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, int]]:
    df = df.copy()
    df.columns = [standardize_column_name(c) for c in df.columns]
    cutoff_dt = parse_dt_object(cfg["project"]["batch_cutoff_timestamp"])
    valid_meds = set(cfg["reference_vocabularies"]["medicine_codes"])
    max_qty = int(cfg["validation_thresholds"]["max_dispensed_quantity"])

    cleaned: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    warnings_count: dict[str, int] = {}
    seen_sigs: set[tuple[str, ...]] = set()
    seen_pks: set[str] = set()

    for idx, row in df.iterrows():
        rnum = idx + 2
        raw_dict = row.to_dict()
        raw_sig = tuple(str(v).strip() for v in raw_dict.values())

        did, mod_did = standardize_identifier(row["dispense_id"])
        rid, mod_rid = standardize_identifier(row["prescription_id"])
        med, mod_med = standardize_identifier(row["medicine_code"])
        qty, ok_qty = _safe_pos_int(row["dispensed_quantity"])
        disp_fmt, ok_disp_dt, mod_disp_dt = parse_and_format_datetime(row["dispensed_at"], date_only=False)
        sts, ok_sts, mod_sts = standardize_status("pharmacy_dispensing", row["dispense_status"])
        upd_fmt, ok_upd, mod_upd = parse_and_format_datetime(row["updated_at"], date_only=False)

        if not did:
            quarantine.append(_quarantine_entry("pharmacy_dispensing", rnum, "", "REJECTED", "Null primary key dispense_id", "RULE_NULL_PK", batch_id, proc_ts, raw_dict))
            continue
        if raw_sig in seen_sigs:
            quarantine.append(_quarantine_entry("pharmacy_dispensing", rnum, did, "REJECTED", "Exact duplicate dispense row", "RULE_EXACT_DUP", batch_id, proc_ts, raw_dict))
            continue
        seen_sigs.add(raw_sig)
        if did in seen_pks:
            quarantine.append(_quarantine_entry("pharmacy_dispensing", rnum, did, "QUARANTINED", "Duplicate dispense_id with conflicting attributes", "RULE_DUP_BK_CONFLICT", batch_id, proc_ts, raw_dict))
            continue

        errors: list[tuple[str, str]] = []
        if not rid:
            errors.append(("RULE_NULL_FK", "Missing prescription_id foreign key"))
        elif rid not in rx_lookup:
            errors.append(("RULE_INVALID_FK_PRESCRIPTION", f"Unmatched prescription_id: {rid}"))
        if med not in valid_meds:
            errors.append(("RULE_UNKNOWN_MEDICINE", f"Unknown medicine_code: {med}"))
        elif rid in rx_lookup and med != rx_lookup[rid][0]:
            errors.append(("RULE_MEDICINE_MISMATCH", f"Incident Card 16: Dispensed {med} != prescribed {rx_lookup[rid][0]} for {rid}"))
        if not ok_qty or qty is None or qty <= 0 or qty > max_qty:
            errors.append(("RULE_INVALID_QUANTITY", f"Invalid dispensed_quantity: {row['dispensed_quantity']}"))
        if not ok_disp_dt or not disp_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid dispensed_at: {row['dispensed_at']}"))
        if not ok_sts:
            errors.append(("RULE_INVALID_STATUS", f"Invalid dispense_status: {row['dispense_status']}"))
        if not ok_upd or not upd_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid updated_at: {row['updated_at']}"))

        if errors:
            quarantine.append(_quarantine_entry("pharmacy_dispensing", rnum, did, "QUARANTINED", "; ".join(m for _, m in errors), "|".join(r for r, _ in errors), batch_id, proc_ts, raw_dict))
            continue

        seen_pks.add(did)
        warns: list[str] = []
        rx_qty = rx_lookup[rid][1]
        if qty > rx_qty:
            warns.append("EXCESS_DISPENSING")
        elif qty < rx_qty:
            warns.append("PARTIAL_DISPENSING")
        if cutoff_dt and upd_fmt:
            upd_dt = parse_dt_object(upd_fmt)
            if upd_dt and upd_dt > cutoff_dt:
                warns.append("LATE_ARRIVAL")
        for w in warns:
            warnings_count[w] = warnings_count.get(w, 0) + 1

        modified = mod_did or mod_rid or mod_med or mod_disp_dt or mod_sts or mod_upd
        cleaned.append(
            {
                "dispense_id": did,
                "prescription_id": rid,
                "medicine_code": med,
                "dispensed_quantity": int(qty),
                "dispensed_at": disp_fmt,
                "dispense_status": sts,
                "updated_at": upd_fmt,
                "dq_warnings": "|".join(warns),
                "record_classification": "CORRECTED" if modified else "ACCEPTED",
                "batch_id": batch_id,
            }
        )

    return pd.DataFrame(cleaned), quarantine, warnings_count


def _clean_bills(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    valid_visits: set[str],
    batch_id: str,
    proc_ts: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, int], set[str]]:
    """Clean bills while handling Incident Card 18 revised bill corrections deterministically."""
    df = df.copy()
    df.columns = [standardize_column_name(c) for c in df.columns]
    cutoff_dt = parse_dt_object(cfg["project"]["batch_cutoff_timestamp"])
    tolerance = float(cfg["validation_thresholds"]["bill_total_tolerance"])
    max_bill = float(cfg["validation_thresholds"]["max_single_bill_amount"])

    # Pre-scan to detect valid REVISED bill revisions (keep newest revised row, reject superseded earlier row)
    revised_winner_row: dict[str, int] = {}
    revised_loser_rows: set[int] = set()
    rows_by_bid: dict[str, list[tuple[int, str, str]]] = {}

    for idx, row in df.iterrows():
        bid, _ = standardize_identifier(row["bill_id"])
        if not bid:
            continue
        sts, ok_sts, _ = standardize_status("bills", row["bill_status"])
        upd_fmt, ok_upd, _ = parse_and_format_datetime(row["updated_at"], date_only=False)
        rows_by_bid.setdefault(bid, []).append((idx + 2, sts if ok_sts else "", upd_fmt if ok_upd else ""))

    for bid, entries in rows_by_bid.items():
        if len(entries) > 1 and any(e[1] == "REVISED" for e in entries):
            revised_entries = [e for e in entries if e[1] == "REVISED"]
            winner = sorted(revised_entries, key=lambda e: (e[2], e[0]))[-1]
            revised_winner_row[bid] = winner[0]
            for e in entries:
                if e[0] != winner[0]:
                    revised_loser_rows.add(e[0])

    cleaned: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    warnings_count: dict[str, int] = {}
    seen_sigs: set[tuple[str, ...]] = set()
    seen_pks: set[str] = set()
    valid_bills: set[str] = set()

    for idx, row in df.iterrows():
        rnum = idx + 2
        raw_dict = row.to_dict()
        raw_sig = tuple(str(v).strip() for v in raw_dict.values())

        bid, mod_bid = standardize_identifier(row["bill_id"])
        vid, mod_vid = standardize_identifier(row["visit_id"])
        bdate_fmt, ok_bdate, mod_bdate = parse_and_format_datetime(row["bill_date"], date_only=True)
        consult = _safe_float(row["consultation_charge"])
        lab = _safe_float(row["lab_charge"])
        pharm = _safe_float(row["pharmacy_charge"])
        disc = _safe_float(row["discount"])
        net = _safe_float(row["net_amount"])
        sts, ok_sts, mod_sts = standardize_status("bills", row["bill_status"])
        upd_fmt, ok_upd, mod_upd = parse_and_format_datetime(row["updated_at"], date_only=False)

        if not bid:
            quarantine.append(_quarantine_entry("bills", rnum, "", "REJECTED", "Null primary key bill_id", "RULE_NULL_PK", batch_id, proc_ts, raw_dict))
            continue

        if rnum in revised_loser_rows:
            quarantine.append(
                _quarantine_entry(
                    "bills", rnum, bid, "REJECTED",
                    "Incident Card 18: Superseded by newer valid REVISED bill record",
                    "RULE_SUPERSEDED_BILL_REVISION", batch_id, proc_ts, raw_dict,
                )
            )
            continue

        is_revised_winner = revised_winner_row.get(bid) == rnum
        if not is_revised_winner:
            if raw_sig in seen_sigs:
                quarantine.append(_quarantine_entry("bills", rnum, bid, "REJECTED", "Exact duplicate bill row", "RULE_EXACT_DUP", batch_id, proc_ts, raw_dict))
                continue
            seen_sigs.add(raw_sig)
            if bid in seen_pks:
                quarantine.append(_quarantine_entry("bills", rnum, bid, "QUARANTINED", "Duplicate bill_id with conflicting attributes", "RULE_DUP_BK_CONFLICT", batch_id, proc_ts, raw_dict))
                continue

        errors: list[tuple[str, str]] = []
        if not vid:
            errors.append(("RULE_NULL_FK", "Missing visit_id foreign key"))
        elif vid not in valid_visits:
            errors.append(("RULE_INVALID_FK_VISIT", f"Unknown or quarantined visit_id: {vid}"))
        if not ok_bdate or not bdate_fmt:
            errors.append(("RULE_INVALID_DATE", f"Invalid bill_date: {row['bill_date']}"))
        if any(x is None for x in (consult, lab, pharm, disc, net)):
            errors.append(("RULE_INVALID_FINANCIAL_VALUE", "Non-numeric charge, discount, or net_amount"))
        else:
            if consult < 0 or lab < 0 or pharm < 0 or disc < 0 or net < 0:
                errors.append(("RULE_NEGATIVE_FINANCIAL_VALUE", "Negative charge, discount, or net_amount"))
            elif disc > (consult + lab + pharm):
                errors.append(("RULE_DISCOUNT_EXCEEDS_GROSS", f"Discount {disc:.2f} exceeds gross {consult + lab + pharm:.2f}"))
            elif net > max_bill:
                errors.append(("RULE_AMOUNT_OUTLIER", f"Bill net_amount {net:.2f} exceeds max threshold"))
            else:
                expected = round(consult + lab + pharm - disc, 2)
                if abs(expected - net) > tolerance:
                    errors.append(("RULE_BILL_TOTAL_MISMATCH", f"net_amount {net:.2f} != expected {expected:.2f}"))
        if not ok_sts:
            errors.append(("RULE_INVALID_STATUS", f"Invalid bill_status: {row['bill_status']}"))
        if not ok_upd or not upd_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid updated_at: {row['updated_at']}"))

        if errors:
            quarantine.append(_quarantine_entry("bills", rnum, bid, "QUARANTINED", "; ".join(m for _, m in errors), "|".join(r for r, _ in errors), batch_id, proc_ts, raw_dict))
            continue

        seen_pks.add(bid)
        valid_bills.add(bid)
        warns: list[str] = []
        if is_revised_winner:
            warns.append("BILL_CORRECTION_APPLIED")
        if cutoff_dt and upd_fmt:
            upd_dt = parse_dt_object(upd_fmt)
            if upd_dt and upd_dt > cutoff_dt:
                warns.append("LATE_ARRIVAL")
        for w in warns:
            warnings_count[w] = warnings_count.get(w, 0) + 1

        modified = is_revised_winner or mod_bid or mod_vid or mod_bdate or mod_sts or mod_upd
        cleaned.append(
            {
                "bill_id": bid,
                "visit_id": vid,
                "bill_date": bdate_fmt,
                "consultation_charge": f"{consult:.2f}",
                "lab_charge": f"{lab:.2f}",
                "pharmacy_charge": f"{pharm:.2f}",
                "discount": f"{disc:.2f}",
                "net_amount": f"{net:.2f}",
                "bill_status": sts,
                "updated_at": upd_fmt,
                "dq_warnings": "|".join(warns),
                "record_classification": "CORRECTED" if modified else "ACCEPTED",
                "batch_id": batch_id,
            }
        )

    return pd.DataFrame(cleaned), quarantine, warnings_count, valid_bills


def _clean_payments(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    valid_bills: set[str],
    batch_id: str,
    proc_ts: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, int]]:
    df = df.copy()
    df.columns = [standardize_column_name(c) for c in df.columns]
    cutoff_dt = parse_dt_object(cfg["project"]["batch_cutoff_timestamp"])

    cleaned: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    warnings_count: dict[str, int] = {}
    seen_sigs: set[tuple[str, ...]] = set()
    seen_pks: set[str] = set()
    seen_txns: set[str] = set()

    for idx, row in df.iterrows():
        rnum = idx + 2
        raw_dict = row.to_dict()
        raw_sig = tuple(str(v).strip() for v in raw_dict.values())

        pay_id, mod_pid = standardize_identifier(row["payment_id"])
        bill_id, mod_bid = standardize_identifier(row["bill_id"])
        pdt_fmt, ok_pdt, mod_pdt = parse_and_format_datetime(row["payment_datetime"], date_only=False)
        amt = _safe_float(row["amount"])
        mode, ok_mode, mod_mode = standardize_code_with_map(row["payment_mode"], PAYMENT_MODE_SYNONYMS)
        sts, ok_sts, mod_sts = standardize_status("payments", row["payment_status"])
        txn, mod_txn = standardize_identifier(row["transaction_reference"])
        upd_fmt, ok_upd, mod_upd = parse_and_format_datetime(row["updated_at"], date_only=False)

        if not pay_id:
            quarantine.append(_quarantine_entry("payments", rnum, "", "REJECTED", "Null primary key payment_id", "RULE_NULL_PK", batch_id, proc_ts, raw_dict))
            continue
        if raw_sig in seen_sigs:
            quarantine.append(_quarantine_entry("payments", rnum, pay_id, "REJECTED", "Incident Card 15: Exact duplicate payment export row", "RULE_EXACT_DUP", batch_id, proc_ts, raw_dict))
            continue
        seen_sigs.add(raw_sig)
        if pay_id in seen_pks:
            quarantine.append(_quarantine_entry("payments", rnum, pay_id, "QUARANTINED", "Duplicate payment_id with conflicting attributes", "RULE_DUP_BK_CONFLICT", batch_id, proc_ts, raw_dict))
            continue

        errors: list[tuple[str, str]] = []
        if txn and txn in seen_txns:
            errors.append(("RULE_DUP_TRANSACTION_REF", f"Duplicate transaction_reference: {txn}"))
        if not bill_id:
            errors.append(("RULE_NULL_FK", "Missing bill_id foreign key (orphan payment)"))
        elif bill_id not in valid_bills:
            errors.append(("RULE_ORPHAN_PAYMENT", f"Unknown or quarantined bill_id: {bill_id}"))
        if amt is None or amt <= 0:
            errors.append(("RULE_INVALID_AMOUNT", f"Invalid or non-positive payment amount: {row['amount']}"))
        if not ok_mode:
            errors.append(("RULE_INVALID_PAYMENT_MODE", f"Invalid payment_mode: {row['payment_mode']}"))
        if not ok_sts:
            errors.append(("RULE_INVALID_STATUS", f"Invalid payment_status: {row['payment_status']}"))
        if not ok_pdt or not pdt_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid payment_datetime: {row['payment_datetime']}"))
        if not ok_upd or not upd_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid updated_at: {row['updated_at']}"))

        if errors:
            quarantine.append(_quarantine_entry("payments", rnum, pay_id, "QUARANTINED", "; ".join(m for _, m in errors), "|".join(r for r, _ in errors), batch_id, proc_ts, raw_dict))
            continue

        seen_pks.add(pay_id)
        if txn:
            seen_txns.add(txn)
        warns: list[str] = []
        if sts == "FAILED":
            warns.append("FAILED_PAYMENT")
        if cutoff_dt and upd_fmt:
            upd_dt = parse_dt_object(upd_fmt)
            if upd_dt and upd_dt > cutoff_dt:
                warns.append("LATE_ARRIVAL")
        for w in warns:
            warnings_count[w] = warnings_count.get(w, 0) + 1

        modified = mod_pid or mod_bid or mod_pdt or mod_mode or mod_sts or mod_txn or mod_upd
        cleaned.append(
            {
                "payment_id": pay_id,
                "bill_id": bill_id,
                "payment_datetime": pdt_fmt,
                "amount": f"{amt:.2f}",
                "payment_mode": mode,
                "payment_status": sts,
                "transaction_reference": txn,
                "updated_at": upd_fmt,
                "dq_warnings": "|".join(warns),
                "record_classification": "CORRECTED" if modified else "ACCEPTED",
                "batch_id": batch_id,
            }
        )

    return pd.DataFrame(cleaned), quarantine, warnings_count


def _clean_admissions_discharge(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    valid_patients: set[str],
    valid_visits: set[str],
    batch_id: str,
    proc_ts: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, int]]:
    df = df.copy()
    df.columns = [standardize_column_name(c) for c in df.columns]
    cutoff_dt = parse_dt_object(cfg["project"]["batch_cutoff_timestamp"])
    max_stay_days = int(cfg["validation_thresholds"]["max_inpatient_stay_days"])

    cleaned: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    warnings_count: dict[str, int] = {}
    seen_sigs: set[tuple[str, ...]] = set()
    seen_pks: set[str] = set()

    for idx, row in df.iterrows():
        rnum = idx + 2
        raw_dict = row.to_dict()
        raw_sig = tuple(str(v).strip() for v in raw_dict.values())

        aid, mod_aid = standardize_identifier(row["admission_id"])
        pid, mod_pid = standardize_identifier(row["patient_id"])
        vid, mod_vid = standardize_identifier(row["visit_id"])
        ward, mod_ward = standardize_identifier(row["ward_id"])
        adm_fmt, ok_adm, mod_adm = parse_and_format_datetime(row["admitted_at"], date_only=False)
        dis_fmt, ok_dis, mod_dis = parse_and_format_datetime(row["discharged_at"], date_only=False)
        sts, ok_sts, mod_sts = standardize_status("admissions_discharge", row["discharge_status"])
        upd_fmt, ok_upd, mod_upd = parse_and_format_datetime(row["updated_at"], date_only=False)

        if not aid:
            quarantine.append(_quarantine_entry("admissions_discharge", rnum, "", "REJECTED", "Null primary key admission_id", "RULE_NULL_PK", batch_id, proc_ts, raw_dict))
            continue
        if raw_sig in seen_sigs:
            quarantine.append(_quarantine_entry("admissions_discharge", rnum, aid, "REJECTED", "Exact duplicate admission row", "RULE_EXACT_DUP", batch_id, proc_ts, raw_dict))
            continue
        seen_sigs.add(raw_sig)
        if aid in seen_pks:
            quarantine.append(_quarantine_entry("admissions_discharge", rnum, aid, "QUARANTINED", "Duplicate admission_id with conflicting attributes", "RULE_DUP_BK_CONFLICT", batch_id, proc_ts, raw_dict))
            continue

        errors: list[tuple[str, str]] = []
        if not pid or pid not in valid_patients:
            errors.append(("RULE_INVALID_FK_PATIENT", f"Unknown or quarantined patient_id: {pid}"))
        if not vid:
            errors.append(("RULE_NULL_FK", "Missing visit_id foreign key"))
        elif vid not in valid_visits:
            errors.append(("RULE_INVALID_FK_VISIT", f"Unknown or quarantined visit_id: {vid}"))
        if not ward:
            errors.append(("RULE_REQUIRED_FIELD", "Missing ward_id"))
        if not ok_adm or not adm_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid admitted_at: {row['admitted_at']}"))
        if not ok_dis:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid discharged_at: {row['discharged_at']}"))
        if not ok_sts:
            errors.append(("RULE_INVALID_STATUS", f"Invalid discharge_status: {row['discharge_status']}"))
        if not ok_upd or not upd_fmt:
            errors.append(("RULE_INVALID_DATETIME", f"Invalid updated_at: {row['updated_at']}"))

        if not errors:
            adm_dt = parse_dt_object(adm_fmt)
            dis_dt = parse_dt_object(dis_fmt) if dis_fmt else None
            if adm_dt and dis_dt and dis_dt < adm_dt:
                errors.append(("RULE_INVALID_CHRONOLOGY", f"Incident Card 19: discharged_at ({dis_fmt}) precedes admitted_at ({adm_fmt})"))
            elif adm_dt and dis_dt and (dis_dt - adm_dt).days > max_stay_days:
                errors.append(("RULE_INVALID_STAY_DURATION", f"Stay duration {(dis_dt - adm_dt).days} days exceeds threshold {max_stay_days}"))

        if errors:
            quarantine.append(_quarantine_entry("admissions_discharge", rnum, aid, "QUARANTINED", "; ".join(m for _, m in errors), "|".join(r for r, _ in errors), batch_id, proc_ts, raw_dict))
            continue

        seen_pks.add(aid)
        warns: list[str] = []
        if not dis_fmt and sts == "ADMITTED":
            warns.append("PENDING_DISCHARGE")
        if cutoff_dt and upd_fmt:
            upd_dt = parse_dt_object(upd_fmt)
            if upd_dt and upd_dt > cutoff_dt:
                warns.append("LATE_ARRIVAL")
        for w in warns:
            warnings_count[w] = warnings_count.get(w, 0) + 1

        modified = mod_aid or mod_pid or mod_vid or mod_ward or mod_adm or mod_dis or mod_sts or mod_upd
        cleaned.append(
            {
                "admission_id": aid,
                "patient_id": pid,
                "visit_id": vid,
                "ward_id": ward,
                "admitted_at": adm_fmt,
                "discharged_at": dis_fmt,
                "discharge_status": sts,
                "updated_at": upd_fmt,
                "dq_warnings": "|".join(warns),
                "record_classification": "CORRECTED" if modified else "ACCEPTED",
                "batch_id": batch_id,
            }
        )

    return pd.DataFrame(cleaned), quarantine, warnings_count


def _summarize_dataset(
    dataset: str,
    raw_count: int,
    cleaned_df: pd.DataFrame,
    quarantine_rows: list[dict[str, Any]],
    warnings_count: dict[str, int],
    batch_id: str,
    proc_ts: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    accepted = int((cleaned_df["record_classification"] == "ACCEPTED").sum()) if not cleaned_df.empty else 0
    corrected = int((cleaned_df["record_classification"] == "CORRECTED").sum()) if not cleaned_df.empty else 0
    quarantined = sum(1 for q in quarantine_rows if q["record_classification"] == "QUARANTINED")
    unresolved = sum(1 for q in quarantine_rows if q["record_classification"] == "UNRESOLVED")
    rejected = sum(1 for q in quarantine_rows if q["record_classification"] == "REJECTED")
    dup_rejected = sum(1 for q in quarantine_rows if "EXACT_DUP" in q["validation_rule"] or "DUP_BK" in q["validation_rule"])
    late_arriving = int(warnings_count.get("LATE_ARRIVAL", 0))
    reconciled = (accepted + corrected + quarantined + unresolved + rejected) == raw_count

    cleaning_row = {
        "dataset": dataset,
        "batch_id": batch_id,
        "total_input_rows": raw_count,
        "accepted_rows": accepted,
        "corrected_rows": corrected,
        "cleaned_output_rows": accepted + corrected,
        "quarantined_rows": quarantined,
        "unresolved_rows": unresolved,
        "rejected_rows": rejected,
        "total_excluded_rows": quarantined + unresolved + rejected,
        "reconciles_100pct": reconciled,
        "processing_timestamp": proc_ts,
    }
    scorecard_row = {
        "dataset": dataset,
        "batch_id": batch_id,
        "classification_mode": "MUTUALLY_EXCLUSIVE_COUNTS",
        "total_records": raw_count,
        "accepted": accepted,
        "corrected": corrected,
        "quarantined": quarantined,
        "unresolved": unresolved,
        "rejected": rejected,
        "reconcile_check": "PASS" if reconciled else "FAIL",
        "overlap_flag_duplicate_rows": dup_rejected,
        "overlap_flag_late_arriving": late_arriving,
        "overlap_flag_total_warnings": sum(warnings_count.values()),
        "overlap_warning_breakdown": json.dumps(warnings_count, sort_keys=True),
    }
    return cleaning_row, scorecard_row


def clean_all_datasets(
    config: dict[str, Any] | None = None,
    base_dir: Path | None = None,
    identity_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Clean, validate, classify, and split all 10 datasets into cleaned and quarantine outputs."""
    cfg = config or load_config()
    dirs = ensure_directories(cfg, base_dir=base_dir)
    logger = setup_logger("member1.cleaning", dirs["logs_dir"])
    batch_id = str(cfg["project"]["batch_id"])
    proc_ts = utc_now_str()

    raw_dir = dirs["raw_dir"]
    cleaned_dir = dirs["cleaned_dir"]
    quarantine_dir = dirs["quarantine_dir"]
    reports_dir = dirs["reports_dir"]

    # Always obtain fresh deterministic identity resolution if not provided
    if identity_result is None:
        identity_result = resolve_patient_identities(cfg, base_dir=base_dir, write_outputs=True)

    logger.info("Starting cleaning and validation pipeline (batch_id=%s).", batch_id)

    raw_dfs = {name: read_raw_csv(raw_dir / f"{name}.csv") for name in DATASET_ORDER}

    dept_c, dept_q, dept_w, valid_depts, inactive_depts = _clean_department_master(raw_dfs["department_master"], batch_id, proc_ts)
    pat_c, pat_q, pat_w, valid_pats = _clean_patient_master(raw_dfs["patient_master"], cfg, identity_result, batch_id, proc_ts)
    apt_c, apt_q, apt_w, valid_apts = _clean_appointments(raw_dfs["appointments"], cfg, valid_pats, valid_depts, inactive_depts, batch_id, proc_ts)
    vis_c, vis_q, vis_w, valid_visits = _clean_visits(raw_dfs["visits"], cfg, valid_pats, valid_depts, inactive_depts, valid_apts, batch_id, proc_ts)
    lab_c, lab_q, lab_w = _clean_lab_orders(raw_dfs["lab_orders"], cfg, valid_visits, batch_id, proc_ts)
    rx_c, rx_q, rx_w, rx_lookup = _clean_prescriptions(raw_dfs["prescriptions"], cfg, valid_visits, batch_id, proc_ts)
    disp_c, disp_q, disp_w = _clean_pharmacy_dispensing(raw_dfs["pharmacy_dispensing"], cfg, rx_lookup, batch_id, proc_ts)
    bill_c, bill_q, bill_w, valid_bills = _clean_bills(raw_dfs["bills"], cfg, valid_visits, batch_id, proc_ts)
    pay_c, pay_q, pay_w = _clean_payments(raw_dfs["payments"], cfg, valid_bills, batch_id, proc_ts)
    adm_c, adm_q, adm_w = _clean_admissions_discharge(raw_dfs["admissions_discharge"], cfg, valid_pats, valid_visits, batch_id, proc_ts)

    cleaned_map: dict[str, pd.DataFrame] = {
        "department_master": dept_c,
        "patient_master": pat_c,
        "appointments": apt_c,
        "visits": vis_c,
        "lab_orders": lab_c,
        "prescriptions": rx_c,
        "pharmacy_dispensing": disp_c,
        "bills": bill_c,
        "payments": pay_c,
        "admissions_discharge": adm_c,
    }
    quarantine_map: dict[str, list[dict[str, Any]]] = {
        "department_master": dept_q,
        "patient_master": pat_q,
        "appointments": apt_q,
        "visits": vis_q,
        "lab_orders": lab_q,
        "prescriptions": rx_q,
        "pharmacy_dispensing": disp_q,
        "bills": bill_q,
        "payments": pay_q,
        "admissions_discharge": adm_q,
    }
    warnings_map: dict[str, dict[str, int]] = {
        "department_master": dept_w,
        "patient_master": pat_w,
        "appointments": apt_w,
        "visits": vis_w,
        "lab_orders": lab_w,
        "prescriptions": rx_w,
        "pharmacy_dispensing": disp_w,
        "bills": bill_w,
        "payments": pay_w,
        "admissions_discharge": adm_w,
    }

    summary_rows: list[dict[str, Any]] = []
    scorecard_rows: list[dict[str, Any]] = []
    all_quarantine_rows: list[dict[str, Any]] = []

    quarantine_cols = [
        "source_dataset",
        "raw_row_num",
        "original_source_id",
        "record_classification",
        "rejection_reason",
        "validation_rule",
        "batch_id",
        "processing_timestamp",
        "raw_payload_json",
    ]

    for name in DATASET_ORDER:
        c_df = cleaned_map[name]
        q_rows = quarantine_map[name]
        w_map = warnings_map[name]

        # Deterministic overwrite (never appends duplicates across reruns)
        c_df.to_csv(cleaned_dir / f"{name}.csv", index=False, encoding="utf-8")
        q_df = pd.DataFrame(q_rows, columns=quarantine_cols)
        q_df.to_csv(quarantine_dir / f"{name}_quarantine.csv", index=False, encoding="utf-8")
        all_quarantine_rows.extend(q_rows)

        c_row, s_row = _summarize_dataset(name, len(raw_dfs[name]), c_df, q_rows, w_map, batch_id, proc_ts)
        summary_rows.append(c_row)
        scorecard_rows.append(s_row)

        logger.info(
            "Cleaned %-22s | in=%5d | acc=%5d | corr=%4d | quar=%3d | unres=%2d | rej=%3d | match=%s",
            name, c_row["total_input_rows"], c_row["accepted_rows"], c_row["corrected_rows"],
            c_row["quarantined_rows"], c_row["unresolved_rows"], c_row["rejected_rows"],
            "OK" if c_row["reconciles_100pct"] else "FAIL",
        )

    # Grand total row
    summary_df = pd.DataFrame(summary_rows)
    total_row = {
        "dataset": "ALL_DATASETS_TOTAL",
        "batch_id": batch_id,
        "total_input_rows": int(summary_df["total_input_rows"].sum()),
        "accepted_rows": int(summary_df["accepted_rows"].sum()),
        "corrected_rows": int(summary_df["corrected_rows"].sum()),
        "cleaned_output_rows": int(summary_df["cleaned_output_rows"].sum()),
        "quarantined_rows": int(summary_df["quarantined_rows"].sum()),
        "unresolved_rows": int(summary_df["unresolved_rows"].sum()),
        "rejected_rows": int(summary_df["rejected_rows"].sum()),
        "total_excluded_rows": int(summary_df["total_excluded_rows"].sum()),
        "reconciles_100pct": bool(summary_df["reconciles_100pct"].all()),
        "processing_timestamp": proc_ts,
    }
    summary_df = pd.concat([summary_df, pd.DataFrame([total_row])], ignore_index=True)

    scorecard_df = pd.DataFrame(scorecard_rows)
    score_total = {
        "dataset": "ALL_DATASETS_TOTAL",
        "batch_id": batch_id,
        "classification_mode": "MUTUALLY_EXCLUSIVE_COUNTS",
        "total_records": int(scorecard_df["total_records"].sum()),
        "accepted": int(scorecard_df["accepted"].sum()),
        "corrected": int(scorecard_df["corrected"].sum()),
        "quarantined": int(scorecard_df["quarantined"].sum()),
        "unresolved": int(scorecard_df["unresolved"].sum()),
        "rejected": int(scorecard_df["rejected"].sum()),
        "reconcile_check": "PASS" if total_row["reconciles_100pct"] else "FAIL",
        "overlap_flag_duplicate_rows": int(scorecard_df["overlap_flag_duplicate_rows"].sum()),
        "overlap_flag_late_arriving": int(scorecard_df["overlap_flag_late_arriving"].sum()),
        "overlap_flag_total_warnings": int(scorecard_df["overlap_flag_total_warnings"].sum()),
        "overlap_warning_breakdown": "See per-dataset rows (overlapping flags may co-occur with ACCEPTED/CORRECTED/QUARANTINED)",
    }
    scorecard_df = pd.concat([scorecard_df, pd.DataFrame([score_total])], ignore_index=True)

    all_q_df = pd.DataFrame(all_quarantine_rows, columns=quarantine_cols)
    all_q_df.to_csv(quarantine_dir / "all_quarantined_records.csv", index=False, encoding="utf-8")
    summary_df.to_csv(reports_dir / "cleaning_summary.csv", index=False, encoding="utf-8")
    scorecard_df.to_csv(reports_dir / "validation_scorecard.csv", index=False, encoding="utf-8")

    if not total_row["reconciles_100pct"]:
        raise RuntimeError("Batch reconciliation failed: classified outputs do not equal input rows!")

    logger.info("Cleaning complete and reconciled 100%% (total input=%d).", total_row["total_input_rows"])
    return {
        "cleaned_datasets": cleaned_map,
        "quarantine_records": all_q_df,
        "cleaning_summary": summary_df,
        "validation_scorecard": scorecard_df,
        "identity_result": identity_result,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean, validate, and quarantine all 10 CarePoint datasets.")
    parser.add_argument("--config", type=str, default=None, help="Optional path to YAML config file.")
    args = parser.parse_args()
    cfg = load_config(args.config)
    result = clean_all_datasets(cfg)
    print("\n=== CLEANING & QUARANTINE SUMMARY ===")
    cols = [
        "dataset", "total_input_rows", "accepted_rows", "corrected_rows",
        "quarantined_rows", "unresolved_rows", "rejected_rows", "reconciles_100pct",
    ]
    print(result["cleaning_summary"][cols].to_string(index=False))


if __name__ == "__main__":
    main()
