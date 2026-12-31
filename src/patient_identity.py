"""Canonical patient identity resolution and cross-reference module (Member 1).

Implements deterministic synthetic-attribute matching rules, never merges on name alone,
blocks cross-system patient_id collisions (Incident Card 13), and preserves uncertain
matches as UNRESOLVED identity exceptions for manual stewardship.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd

from src.config_loader import (
    GENDER_SYNONYMS,
    ensure_directories,
    is_blank,
    load_config,
    parse_and_format_datetime,
    read_raw_csv,
    setup_logger,
    standardize_code_with_map,
    standardize_identifier,
    utc_now_str,
)


def _normalize_patient_rows(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Create a normalized working view of raw patient_master without mutating source data."""
    records: list[dict[str, Any]] = []
    for idx, row in raw_df.iterrows():
        src_sys, _ = standardize_identifier(row.get("source_system", ""))
        pid, _ = standardize_identifier(row.get("patient_id", ""))
        name_tok, _ = standardize_identifier(row.get("name_token", ""))
        dob_fmt, dob_ok, _ = parse_and_format_datetime(row.get("dob", ""), date_only=True)
        gender_fmt, gender_ok, _ = standardize_code_with_map(row.get("gender_code", ""), GENDER_SYNONYMS, allow_blank=True)
        phone_tok, _ = standardize_identifier(row.get("phone_token", ""))
        city = str(row.get("city", "")).strip().title()
        reg_fmt, _, _ = parse_and_format_datetime(row.get("registration_date", ""), date_only=True)
        upd_fmt, _, _ = parse_and_format_datetime(row.get("updated_at", ""), date_only=False)

        records.append(
            {
                "raw_row_num": idx + 2,  # 1-based CSV line incl. header
                "source_system": src_sys,
                "source_patient_id": pid,
                "name_token": name_tok,
                "dob": dob_fmt if dob_ok else "",
                "dob_valid": dob_ok,
                "gender_code": gender_fmt if gender_ok else "",
                "gender_valid": gender_ok,
                "phone_token": phone_tok,
                "city": city,
                "registration_date": reg_fmt,
                "updated_at": upd_fmt,
            }
        )
    return pd.DataFrame(records)


def resolve_patient_identities(
    config: dict[str, Any] | None = None,
    base_dir: Path | None = None,
    raw_df_override: pd.DataFrame | None = None,
    write_outputs: bool = True,
) -> dict[str, Any]:
    """Run deterministic canonical patient identity resolution on patient_master.csv.

    Returns dictionary containing DataFrames and lookup mappings used by cleaning.py.
    """
    cfg = config or load_config()
    dirs = ensure_directories(cfg, base_dir=base_dir)
    logger = setup_logger("member1.identity", dirs["logs_dir"])
    batch_id = str(cfg["project"]["batch_id"])
    proc_ts = utc_now_str()

    if raw_df_override is not None:
        raw_df = raw_df_override.copy()
    else:
        raw_path = dirs["raw_dir"] / "patient_master.csv"
        if not raw_path.exists():
            raise FileNotFoundError(f"Raw patient_master.csv not found: {raw_path}")
        raw_df = read_raw_csv(raw_path)

    logger.info("Starting patient identity resolution on %d raw patient records.", len(raw_df))
    norm_df = _normalize_patient_rows(raw_df)

    xref_rows: list[dict[str, Any]] = []
    match_report_rows: list[dict[str, Any]] = []
    exception_rows: list[dict[str, Any]] = []

    source_key_to_cpk: dict[tuple[str, str], str] = {}
    row_num_to_identity_status: dict[int, tuple[str, str, str]] = {}  # raw_row -> (status, rule, reason)
    collision_source_keys: set[tuple[str, str]] = set()
    unresolved_source_keys: set[tuple[str, str]] = set()
    accepted_patient_ids: set[str] = set()

    # Step 1: Separate null source_patient_id rows
    null_id_df = norm_df[norm_df["source_patient_id"] == ""]
    for _, r in null_id_df.iterrows():
        reason = "Null or blank source_patient_id cannot be resolved to a canonical patient key."
        exception_rows.append(
            {
                "source_system": r["source_system"],
                "source_patient_id": "",
                "raw_row_num": int(r["raw_row_num"]),
                "exception_type": "NULL_SOURCE_PATIENT_ID",
                "match_rule": "RULE_NULL_SOURCE_ID",
                "candidate_source_keys": "",
                "name_token": r["name_token"],
                "dob": r["dob"],
                "gender_code": r["gender_code"],
                "phone_token": r["phone_token"],
                "exception_reason": reason,
                "batch_id": batch_id,
                "processing_timestamp": proc_ts,
            }
        )
        row_num_to_identity_status[int(r["raw_row_num"])] = ("UNRESOLVED", "RULE_NULL_SOURCE_ID", reason)

    valid_id_df = norm_df[norm_df["source_patient_id"] != ""].copy()

    # Step 2: Group by (source_system, source_patient_id) to detect exact duplicates vs same-source conflicts
    entity_records: dict[tuple[str, str], dict[str, Any]] = {}
    same_source_conflicts: set[tuple[str, str]] = set()
    exact_dup_count = 0

    for key, grp in valid_id_df.groupby(["source_system", "source_patient_id"], sort=True):
        core_sigs = {
            (r["name_token"], r["dob"], r["gender_code"])
            for _, r in grp.iterrows()
        }
        if len(core_sigs) > 1:
            same_source_conflicts.add(key)
            unresolved_source_keys.add(key)
            reason = (
                f"Same source key {key[0]}|{key[1]} contains {len(core_sigs)} conflicting "
                f"identity attribute sets (name_token/dob/gender_code); unsafe merge blocked."
            )
            first_row = grp.iloc[0]
            xref_rows.append(
                {
                    "source_system": key[0],
                    "source_patient_id": key[1],
                    "canonical_patient_key": "",
                    "match_status": "CONFLICT_UNRESOLVED",
                    "match_rule": "RULE_SAME_SOURCE_ID_CONFLICT",
                    "confidence_level": "CONFLICT",
                    "exception_reason": reason,
                    "name_token": first_row["name_token"],
                    "dob": first_row["dob"],
                    "gender_code": first_row["gender_code"],
                    "phone_token": first_row["phone_token"],
                    "batch_id": batch_id,
                    "processing_timestamp": proc_ts,
                }
            )
            for _, r in grp.iterrows():
                exception_rows.append(
                    {
                        "source_system": key[0],
                        "source_patient_id": key[1],
                        "raw_row_num": int(r["raw_row_num"]),
                        "exception_type": "SAME_SOURCE_ID_CONFLICT",
                        "match_rule": "RULE_SAME_SOURCE_ID_CONFLICT",
                        "candidate_source_keys": f"{key[0]}|{key[1]}",
                        "name_token": r["name_token"],
                        "dob": r["dob"],
                        "gender_code": r["gender_code"],
                        "phone_token": r["phone_token"],
                        "exception_reason": reason,
                        "batch_id": batch_id,
                        "processing_timestamp": proc_ts,
                    }
                )
                row_num_to_identity_status[int(r["raw_row_num"])] = (
                    "CONFLICT_UNRESOLVED", "RULE_SAME_SOURCE_ID_CONFLICT", reason
                )
            match_report_rows.append(
                {
                    "source_system_a": key[0],
                    "source_patient_id_a": key[1],
                    "source_system_b": key[0],
                    "source_patient_id_b": key[1],
                    "canonical_patient_key": "",
                    "match_rule": "RULE_SAME_SOURCE_ID_CONFLICT",
                    "confidence_level": "CONFLICT",
                    "decision": "BLOCKED_CONFLICT_UNRESOLVED",
                    "detail": reason,
                }
            )
        else:
            # All rows share same core identity; select deterministic primary row
            ordered = grp.sort_values(["raw_row_num"])
            rep = ordered.iloc[0].to_dict()
            entity_records[key] = rep
            if len(ordered) > 1:
                for _, dup_r in ordered.iloc[1:].iterrows():
                    exact_dup_count += 1
                    match_report_rows.append(
                        {
                            "source_system_a": key[0],
                            "source_patient_id_a": key[1],
                            "source_system_b": key[0],
                            "source_patient_id_b": key[1],
                            "canonical_patient_key": "",
                            "match_rule": "RULE_EXACT_SOURCE_ID",
                            "confidence_level": "EXACT",
                            "decision": "EXACT_DUPLICATE_CONSOLIDATED",
                            "detail": f"Duplicate raw row {int(dup_r['raw_row_num'])} matches primary row {int(rep['raw_row_num'])}.",
                        }
                    )

    # Step 3: Cross-system patient_id COLLISION GUARD (Incident Card 13)
    by_pid: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for key in sorted(entity_records.keys()):
        by_pid[key[1]].append(key)

    collision_pids: set[str] = set()
    for pid, keys in sorted(by_pid.items()):
        if len(keys) > 1:
            sigs = {
                (
                    entity_records[k]["name_token"],
                    entity_records[k]["dob"],
                    entity_records[k]["gender_code"],
                    entity_records[k]["phone_token"],
                )
                for k in keys
            }
            if len(sigs) > 1:
                collision_pids.add(pid)
                peer_desc = ";".join(f"{k[0]}|{k[1]}" for k in keys)
                reason = (
                    f"Incident Card 13: Patient ID {pid} reused across multiple source systems "
                    f"({peer_desc}) with conflicting identity attributes; unsafe merge prevented."
                )
                for k in keys:
                    collision_source_keys.add(k)
                    unresolved_source_keys.add(k)
                    r = entity_records[k]
                    xref_rows.append(
                        {
                            "source_system": k[0],
                            "source_patient_id": k[1],
                            "canonical_patient_key": "",
                            "match_status": "CONFLICT_UNRESOLVED",
                            "match_rule": "RULE_COLLISION_GUARD",
                            "confidence_level": "CONFLICT",
                            "exception_reason": reason,
                            "name_token": r["name_token"],
                            "dob": r["dob"],
                            "gender_code": r["gender_code"],
                            "phone_token": r["phone_token"],
                            "batch_id": batch_id,
                            "processing_timestamp": proc_ts,
                        }
                    )
                    exception_rows.append(
                        {
                            "source_system": k[0],
                            "source_patient_id": k[1],
                            "raw_row_num": int(r["raw_row_num"]),
                            "exception_type": "IDENTITY_COLLISION",
                            "match_rule": "RULE_COLLISION_GUARD",
                            "candidate_source_keys": peer_desc,
                            "name_token": r["name_token"],
                            "dob": r["dob"],
                            "gender_code": r["gender_code"],
                            "phone_token": r["phone_token"],
                            "exception_reason": reason,
                            "batch_id": batch_id,
                            "processing_timestamp": proc_ts,
                        }
                    )
                    row_num_to_identity_status[int(r["raw_row_num"])] = (
                        "CONFLICT_UNRESOLVED", "RULE_COLLISION_GUARD", reason
                    )
                for i in range(len(keys)):
                    for j in range(i + 1, len(keys)):
                        match_report_rows.append(
                            {
                                "source_system_a": keys[i][0],
                                "source_patient_id_a": keys[i][1],
                                "source_system_b": keys[j][0],
                                "source_patient_id_b": keys[j][1],
                                "canonical_patient_key": "",
                                "match_rule": "RULE_COLLISION_GUARD",
                                "confidence_level": "CONFLICT",
                                "decision": "BLOCKED_IDENTITY_COLLISION",
                                "detail": reason,
                            }
                        )

    # Active candidate entities (exclude same-source conflicts and cross-system ID collisions)
    active_keys = [k for k in sorted(entity_records.keys()) if k not in collision_source_keys]

    # Step 4: Group exact 4-attribute deterministic matches (name_token, dob, gender_code, phone_token)
    by_exact_4: dict[tuple[str, str, str, str], list[tuple[str, str]]] = defaultdict(list)
    for k in active_keys:
        r = entity_records[k]
        if r["name_token"] and r["dob"] and r["gender_code"] and r["phone_token"]:
            sig4 = (r["name_token"], r["dob"], r["gender_code"], r["phone_token"])
            by_exact_4[sig4].append(k)

    # Step 5: Identify uncertain partial matches on (name_token, dob) where 4-attr match fails
    by_name_dob: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for k in active_keys:
        r = entity_records[k]
        if r["name_token"] and r["dob"]:
            by_name_dob[(r["name_token"], r["dob"])].append(k)

    uncertain_keys: set[tuple[str, str]] = set()
    uncertain_peer_map: dict[tuple[str, str], str] = {}

    def _completeness_rank(k: tuple[str, str]) -> tuple[int, str, str]:
        r = entity_records[k]
        complete = 0 if (r["phone_token"] and r["gender_code"]) else 1
        return (complete, k[1], k[0])

    for nd_sig, keys in sorted(by_name_dob.items()):
        if len(keys) < 2:
            continue
        # Distinct 4-attribute signatures inside this (name_token, dob) bucket?
        distinct_4 = {
            (
                entity_records[k]["name_token"],
                entity_records[k]["dob"],
                entity_records[k]["gender_code"],
                entity_records[k]["phone_token"],
            )
            for k in keys
        }
        if len(distinct_4) > 1:
            ranked = sorted(keys, key=_completeness_rank)
            anchor = ranked[0]
            anchor_r = entity_records[anchor]
            anchor_complete = bool(anchor_r["phone_token"] and anchor_r["gender_code"])
            # Keep single complete established anchor valid; hold ambiguous/conflicting secondary rows unresolved.
            # If even anchor is incomplete, hold ALL in bucket unresolved for stewardship.
            candidates_to_hold = ranked[1:] if anchor_complete else ranked
            for k in candidates_to_hold:
                uncertain_keys.add(k)
                unresolved_source_keys.add(k)
                uncertain_peer_map[k] = f"{anchor[0]}|{anchor[1]}"
                r = entity_records[k]
                diff_attrs: list[str] = []
                if r["phone_token"] != anchor_r["phone_token"]:
                    diff_attrs.append("phone_token_missing_or_different")
                if r["gender_code"] != anchor_r["gender_code"]:
                    diff_attrs.append("gender_code_missing_or_different")
                reason = (
                    f"Partial match on (name_token={nd_sig[0]}, dob={nd_sig[1]}) with "
                    f"{anchor[0]}|{anchor[1]} but {', '.join(diff_attrs)}; kept UNRESOLVED."
                )
                xref_rows.append(
                    {
                        "source_system": k[0],
                        "source_patient_id": k[1],
                        "canonical_patient_key": "",
                        "match_status": "UNRESOLVED",
                        "match_rule": "RULE_UNCERTAIN_PARTIAL",
                        "confidence_level": "LOW_REVIEW_REQUIRED",
                        "exception_reason": reason,
                        "name_token": r["name_token"],
                        "dob": r["dob"],
                        "gender_code": r["gender_code"],
                        "phone_token": r["phone_token"],
                        "batch_id": batch_id,
                        "processing_timestamp": proc_ts,
                    }
                )
                exception_rows.append(
                    {
                        "source_system": k[0],
                        "source_patient_id": k[1],
                        "raw_row_num": int(r["raw_row_num"]),
                        "exception_type": "UNCERTAIN_PARTIAL_MATCH",
                        "match_rule": "RULE_UNCERTAIN_PARTIAL",
                        "candidate_source_keys": f"{anchor[0]}|{anchor[1]}",
                        "name_token": r["name_token"],
                        "dob": r["dob"],
                        "gender_code": r["gender_code"],
                        "phone_token": r["phone_token"],
                        "exception_reason": reason,
                        "batch_id": batch_id,
                        "processing_timestamp": proc_ts,
                    }
                )
                row_num_to_identity_status[int(r["raw_row_num"])] = (
                    "UNRESOLVED", "RULE_UNCERTAIN_PARTIAL", reason
                )
                match_report_rows.append(
                    {
                        "source_system_a": anchor[0],
                        "source_patient_id_a": anchor[1],
                        "source_system_b": k[0],
                        "source_patient_id_b": k[1],
                        "canonical_patient_key": "",
                        "match_rule": "RULE_UNCERTAIN_PARTIAL",
                        "confidence_level": "LOW_REVIEW_REQUIRED",
                        "decision": "HELD_UNRESOLVED_EXCEPTION",
                        "detail": reason,
                    }
                )

    # Step 6: Assign deterministic canonical_patient_key (CPK######) to accepted entities
    accepted_keys = [k for k in active_keys if k not in uncertain_keys]
    cpk_counter = 1
    exact_sig_to_cpk: dict[tuple[str, str, str, str], tuple[str, tuple[str, str]]] = {}
    matched_duplicate_count = 0
    unique_entity_count = 0

    for k in sorted(accepted_keys, key=lambda item: (item[1], item[0])):
        r = entity_records[k]
        has_4 = bool(r["name_token"] and r["dob"] and r["gender_code"] and r["phone_token"])
        if has_4:
            sig4 = (r["name_token"], r["dob"], r["gender_code"], r["phone_token"])
            if sig4 in exact_sig_to_cpk:
                cpk, primary_k = exact_sig_to_cpk[sig4]
                source_key_to_cpk[k] = cpk
                accepted_patient_ids.add(k[1])
                matched_duplicate_count += 1
                xref_rows.append(
                    {
                        "source_system": k[0],
                        "source_patient_id": k[1],
                        "canonical_patient_key": cpk,
                        "match_status": "MATCHED_DUPLICATE",
                        "match_rule": "RULE_EXACT_4ATTR",
                        "confidence_level": "HIGH",
                        "exception_reason": "",
                        "name_token": r["name_token"],
                        "dob": r["dob"],
                        "gender_code": r["gender_code"],
                        "phone_token": r["phone_token"],
                        "batch_id": batch_id,
                        "processing_timestamp": proc_ts,
                    }
                )
                row_num_to_identity_status[int(r["raw_row_num"])] = ("MATCHED_DUPLICATE", "RULE_EXACT_4ATTR", "")
                match_report_rows.append(
                    {
                        "source_system_a": primary_k[0],
                        "source_patient_id_a": primary_k[1],
                        "source_system_b": k[0],
                        "source_patient_id_b": k[1],
                        "canonical_patient_key": cpk,
                        "match_rule": "RULE_EXACT_4ATTR",
                        "confidence_level": "HIGH",
                        "decision": "MERGED_TO_CANONICAL_KEY",
                        "detail": "Matched all 4 synthetic attributes (name_token, dob, gender_code, phone_token).",
                    }
                )
                continue
            cpk = f"CPK{cpk_counter:06d}"
            cpk_counter += 1
            exact_sig_to_cpk[sig4] = (cpk, k)
        else:
            cpk = f"CPK{cpk_counter:06d}"
            cpk_counter += 1

        source_key_to_cpk[k] = cpk
        accepted_patient_ids.add(k[1])
        unique_entity_count += 1
        xref_rows.append(
            {
                "source_system": k[0],
                "source_patient_id": k[1],
                "canonical_patient_key": cpk,
                "match_status": "PRIMARY_UNIQUE",
                "match_rule": "RULE_UNIQUE_ENTITY",
                "confidence_level": "HIGH" if has_4 else "MEDIUM_SINGLE_SOURCE",
                "exception_reason": "",
                "name_token": r["name_token"],
                "dob": r["dob"],
                "gender_code": r["gender_code"],
                "phone_token": r["phone_token"],
                "batch_id": batch_id,
                "processing_timestamp": proc_ts,
            }
        )
        row_num_to_identity_status[int(r["raw_row_num"])] = (
            "PRIMARY_UNIQUE", "RULE_UNIQUE_ENTITY", ""
        )

    # Step 7: Name-only collision guard reporting (prove NEVER merged on name_token alone!)
    by_name: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for k in accepted_keys:
        nt = entity_records[k]["name_token"]
        if nt:
            by_name[nt].append(k)

    name_only_no_merge_pairs = 0
    for nt, keys in sorted(by_name.items()):
        if len(keys) < 2:
            continue
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                ka, kb = keys[i], keys[j]
                cpka = source_key_to_cpk.get(ka, "")
                cpkb = source_key_to_cpk.get(kb, "")
                if cpka and cpkb and cpka != cpkb:
                    name_only_no_merge_pairs += 1
                    ra, rb = entity_records[ka], entity_records[kb]
                    match_report_rows.append(
                        {
                            "source_system_a": ka[0],
                            "source_patient_id_a": ka[1],
                            "source_system_b": kb[0],
                            "source_patient_id_b": kb[1],
                            "canonical_patient_key": f"{cpka} != {cpkb}",
                            "match_rule": "RULE_NAME_ONLY_NO_MERGE",
                            "confidence_level": "NO_MATCH",
                            "decision": "NOT_MERGED_SEPARATE_ENTITIES",
                            "detail": (
                                f"Same name_token={nt} only; dob ({ra['dob']} vs {rb['dob']}) and "
                                f"phone_token ({ra['phone_token']} vs {rb['phone_token']}) differ."
                            ),
                        }
                    )

    xref_df = pd.DataFrame(xref_rows).sort_values(["source_system", "source_patient_id"]).reset_index(drop=True)
    match_report_df = pd.DataFrame(match_report_rows)
    exceptions_df = pd.DataFrame(exception_rows)

    summary_rows = [
        {"metric": "raw_patient_rows_read", "count": len(raw_df), "notes": "Total rows read from data/raw/patient_master.csv"},
        {"metric": "null_source_patient_id_rows", "count": len(null_id_df), "notes": "Excluded from canonical key assignment"},
        {"metric": "exact_duplicate_rows_consolidated", "count": exact_dup_count, "notes": "Same (source_system, patient_id) exact duplicates"},
        {"metric": "distinct_canonical_patient_keys", "count": cpk_counter - 1, "notes": "Unique CPK###### keys assigned"},
        {"metric": "primary_unique_xref_records", "count": unique_entity_count, "notes": "One primary record per canonical patient key"},
        {"metric": "matched_cross_system_duplicates", "count": matched_duplicate_count, "notes": "Merged deterministically via RULE_EXACT_4ATTR"},
        {"metric": "name_only_pairs_kept_separate", "count": name_only_no_merge_pairs, "notes": "Same name_token only; NEVER merged (Rule 1)"},
        {"metric": "uncertain_partial_matches_unresolved", "count": len(uncertain_keys), "notes": "Same name_token+dob, missing/conflicting phone/gender"},
        {"metric": "cross_system_id_collisions_blocked", "count": len(collision_source_keys), "notes": f"{len(collision_pids)} colliding patient_ids (Incident Card 13)"},
        {"metric": "same_source_id_conflicts_blocked", "count": len(same_source_conflicts), "notes": "Conflicting attributes under same (source_system, patient_id)"},
        {"metric": "total_identity_exception_rows", "count": len(exceptions_df), "notes": "All unresolved/conflicting/null records for review"},
        {"metric": "batch_id", "count": batch_id, "notes": f"Processed at {proc_ts} UTC"},
    ]
    summary_df = pd.DataFrame(summary_rows)

    if write_outputs:
        xref_df.to_csv(dirs["cleaned_dir"] / "patient_cross_reference.csv", index=False, encoding="utf-8")
        xref_df.to_csv(dirs["reports_dir"] / "patient_cross_reference.csv", index=False, encoding="utf-8")
        match_report_df.to_csv(dirs["reports_dir"] / "identity_match_report.csv", index=False, encoding="utf-8")
        exceptions_df.to_csv(dirs["reports_dir"] / "identity_exceptions.csv", index=False, encoding="utf-8")
        summary_df.to_csv(dirs["reports_dir"] / "identity_resolution_summary.csv", index=False, encoding="utf-8")
        logger.info(
            "Patient identity complete | canonical_keys=%d | matched_dups=%d | name_only_sep=%d | "
            "uncertain=%d | collisions=%d | exceptions=%d",
            cpk_counter - 1, matched_duplicate_count, name_only_no_merge_pairs,
            len(uncertain_keys), len(collision_source_keys), len(exceptions_df),
        )

    return {
        "patient_cross_reference": xref_df,
        "identity_match_report": match_report_df,
        "identity_exceptions": exceptions_df,
        "identity_resolution_summary": summary_df,
        "source_key_to_cpk": source_key_to_cpk,
        "collision_source_keys": collision_source_keys,
        "unresolved_source_keys": unresolved_source_keys,
        "accepted_patient_ids": accepted_patient_ids,
        "row_num_to_identity_status": row_num_to_identity_status,
        "collision_pids": collision_pids,
        "same_source_conflicts": same_source_conflicts,
        "uncertain_keys": uncertain_keys,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Resolve canonical patient identities from raw patient_master.csv.")
    parser.add_argument("--config", type=str, default=None, help="Optional path to YAML config file.")
    args = parser.parse_args()
    cfg = load_config(args.config)
    result = resolve_patient_identities(cfg, write_outputs=True)
    print("\n=== PATIENT IDENTITY RESOLUTION SUMMARY ===")
    print(result["identity_resolution_summary"].to_string(index=False))


if __name__ == "__main__":
    main()
