"""Automated tests for src/patient_identity.py (Member 1)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config_loader import load_config, read_raw_csv
from src.patient_identity import resolve_patient_identities


def test_patient_cross_reference_required_columns_and_cpk_format() -> None:
    xref = read_raw_csv(Path("data/cleaned/patient_cross_reference.csv"))
    required = {
        "source_system",
        "source_patient_id",
        "canonical_patient_key",
        "match_status",
        "match_rule",
        "confidence_level",
        "exception_reason",
    }
    assert required.issubset(set(xref.columns))

    assigned = xref[xref["canonical_patient_key"] != ""]
    assert (assigned["canonical_patient_key"].str.match(r"^CPK\d{6}$")).all()

    unassigned = xref[xref["canonical_patient_key"] == ""]
    assert unassigned["match_status"].isin(["UNRESOLVED", "CONFLICT_UNRESOLVED"]).all()
    assert (unassigned["exception_reason"] != "").all()


def test_exact_4attr_match_merges_and_name_only_never_merges(tmp_path: Path) -> None:
    synthetic = pd.DataFrame(
        [
            # Exact cross-system match (different IDs & systems, same 4 attrs) -> MUST share CPK
            {"patient_id": "PAT000001", "source_system": "OPD_SYS", "name_token": "NAME_EXACT1", "dob": "1990-05-10", "gender_code": "M", "phone_token": "PHONE_TOKEN_0001", "city": "Chennai", "registration_date": "2026-01-10", "updated_at": "2026-01-10 10:00:00"},
            {"patient_id": "PAT000099", "source_system": "IPD_SYS", "name_token": "NAME_EXACT1", "dob": "1990-05-10", "gender_code": "M", "phone_token": "PHONE_TOKEN_0001", "city": "Chennai", "registration_date": "2026-02-10", "updated_at": "2026-02-10 10:00:00"},
            # Name-only collision -> MUST get DISTINCT CPKs!
            {"patient_id": "PAT000002", "source_system": "OPD_SYS", "name_token": "NAME_SHARED", "dob": "1985-03-14", "gender_code": "F", "phone_token": "PHONE_TOKEN_0002", "city": "Mumbai", "registration_date": "2026-01-12", "updated_at": "2026-01-12 09:00:00"},
            {"patient_id": "PAT000003", "source_system": "EMERG_SYS", "name_token": "NAME_SHARED", "dob": "1972-11-29", "gender_code": "M", "phone_token": "PHONE_TOKEN_0003", "city": "Delhi", "registration_date": "2026-01-14", "updated_at": "2026-01-14 09:00:00"},
        ]
    )
    cfg = load_config()
    cfg_t = {**cfg, "paths": {**cfg["paths"], "cleaned_dir": str(tmp_path / "c"), "reports_dir": str(tmp_path / "r"), "logs_dir": str(tmp_path / "l")}}
    res = resolve_patient_identities(cfg_t, raw_df_override=synthetic, write_outputs=False)
    mp = res["source_key_to_cpk"]

    assert mp[("OPD_SYS", "PAT000001")] == mp[("IPD_SYS", "PAT000099")]
    assert mp[("OPD_SYS", "PAT000002")] != mp[("EMERG_SYS", "PAT000003")]


def test_identity_collision_protection_and_uncertain_preserved(tmp_path: Path) -> None:
    synthetic = pd.DataFrame(
        [
            # Incident Card 13: Same patient_id across two systems, DIFFERENT people!
            {"patient_id": "PAT900001", "source_system": "OPD_SYS", "name_token": "NAME_COL_A", "dob": "1978-04-12", "gender_code": "M", "phone_token": "PHONE_TOKEN_COLA", "city": "Chennai", "registration_date": "2026-03-01", "updated_at": "2026-03-01 10:00:00"},
            {"patient_id": "PAT900001", "source_system": "EMERG_SYS", "name_token": "NAME_COL_B", "dob": "1999-12-01", "gender_code": "F", "phone_token": "PHONE_TOKEN_COLB", "city": "Pune", "registration_date": "2026-06-01", "updated_at": "2026-06-01 20:00:00"},
            # Uncertain partial match: same name_token + dob, missing phone_token on 2nd record
            {"patient_id": "PAT000010", "source_system": "OPD_SYS", "name_token": "NAME_UNC1", "dob": "1992-07-15", "gender_code": "F", "phone_token": "PHONE_TOKEN_0010", "city": "Kochi", "registration_date": "2026-02-01", "updated_at": "2026-02-01 09:00:00"},
            {"patient_id": "PAT000011", "source_system": "BILL_SYS", "name_token": "NAME_UNC1", "dob": "1992-07-15", "gender_code": "F", "phone_token": "", "city": "Kochi", "registration_date": "2026-04-01", "updated_at": "2026-04-01 11:00:00"},
            # Null patient_id
            {"patient_id": "", "source_system": "OPD_SYS", "name_token": "NAME_NULL1", "dob": "1980-01-01", "gender_code": "M", "phone_token": "PHONE_TOKEN_NULL", "city": "Delhi", "registration_date": "2026-05-01", "updated_at": "2026-05-01 08:00:00"},
        ]
    )
    cfg = load_config()
    cfg_t = {**cfg, "paths": {**cfg["paths"], "cleaned_dir": str(tmp_path / "c"), "reports_dir": str(tmp_path / "r"), "logs_dir": str(tmp_path / "l")}}
    res = resolve_patient_identities(cfg_t, raw_df_override=synthetic, write_outputs=False)

    assert ("OPD_SYS", "PAT900001") in res["collision_source_keys"]
    assert ("EMERG_SYS", "PAT900001") in res["collision_source_keys"]
    assert ("OPD_SYS", "PAT900001") not in res["source_key_to_cpk"]
    assert ("EMERG_SYS", "PAT900001") not in res["source_key_to_cpk"]

    # Anchor with complete 4 attrs stays valid; uncertain secondary held unresolved
    assert ("OPD_SYS", "PAT000010") in res["source_key_to_cpk"]
    assert ("BILL_SYS", "PAT000011") in res["uncertain_keys"]
    assert ("BILL_SYS", "PAT000011") not in res["source_key_to_cpk"]

    exc = res["identity_exceptions"]
    assert "IDENTITY_COLLISION" in set(exc["exception_type"])
    assert "UNCERTAIN_PARTIAL_MATCH" in set(exc["exception_type"])
    assert "NULL_SOURCE_PATIENT_ID" in set(exc["exception_type"])


def test_real_dataset_identity_outputs_populated_and_safe() -> None:
    match_rep = read_raw_csv(Path("reports/identity_match_report.csv"))
    exc_rep = read_raw_csv(Path("reports/identity_exceptions.csv"))
    summary = read_raw_csv(Path("reports/identity_resolution_summary.csv"))
    s_map = dict(zip(summary["metric"], summary["count"]))

    assert int(s_map["matched_cross_system_duplicates"]) >= 50
    assert int(s_map["name_only_pairs_kept_separate"]) >= 20
    assert int(s_map["uncertain_partial_matches_unresolved"]) >= 20
    assert int(s_map["cross_system_id_collisions_blocked"]) == 20  # 10 pairs x 2 systems
    assert "RULE_COLLISION_GUARD" in set(match_rep["match_rule"])
    assert "RULE_NAME_ONLY_NO_MERGE" in set(match_rep["match_rule"])
    assert "IDENTITY_COLLISION" in set(exc_rep["exception_type"])
    assert "UNCERTAIN_PARTIAL_MATCH" in set(exc_rep["exception_type"])
