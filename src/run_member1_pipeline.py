"""End-to-end executable entry point for Member 1 (Data Profiling & Patient Identity).

Executes all 10 required workflow stages deterministically and verifies raw data integrity
via SHA-256 hashes before and after profiling, identity resolution, and cleaning.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from src.cleaning import clean_all_datasets
from src.config_loader import DATASET_ORDER, ensure_directories, load_config, setup_logger, utc_now_str
from src.data_generator import generate_all_datasets, validate_generated_files
from src.patient_identity import resolve_patient_identities
from src.profiling import profile_all_sources


def _hash_raw_files(raw_dir: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for name in DATASET_ORDER:
        path = raw_dir / f"{name}.csv"
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        hashes[f"{name}.csv"] = h.hexdigest()
    return hashes


def run_pipeline(
    config_path: str | None = None,
    skip_generate: bool = False,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Run the complete Member 1 workflow cleanly and idempotently."""
    cfg = load_config(config_path)
    dirs = ensure_directories(cfg, base_dir=base_dir)
    logger = setup_logger("member1.pipeline", dirs["logs_dir"])
    batch_id = str(cfg["project"]["batch_id"])
    start_ts = utc_now_str()

    logger.info("=" * 72)
    logger.info("CarePoint Day 10 - Member 1 Pipeline START | batch_id=%s", batch_id)
    logger.info("=" * 72)

    try:
        # 1. Generate synthetic datasets (unless --skip-generate)
        if not skip_generate:
            logger.info("[Step 1/10] Generating 10 synthetic healthcare source datasets...")
            raw_counts = generate_all_datasets(cfg, base_dir=base_dir)
        else:
            logger.info("[Step 1/10] Skipping generation (--skip-generate); reusing existing raw CSVs.")
            raw_counts = validate_generated_files(dirs["raw_dir"], cfg)

        # 2. Verify source datasets + capture raw SHA-256 baseline
        logger.info("[Step 2/10] Verifying all 10 source CSV files and recording SHA-256 hashes...")
        raw_counts = validate_generated_files(dirs["raw_dir"], cfg)
        hashes_before = _hash_raw_files(dirs["raw_dir"])

        # 3. Profile all sources
        logger.info("[Step 3/10] Profiling all 10 raw source datasets (read-only)...")
        profile_outputs = profile_all_sources(cfg, base_dir=base_dir)

        # 4. Summarize detected data-quality problems
        logger.info("[Step 4/10] Summarizing detected source data-quality anomalies...")
        prof_sum = profile_outputs["source_profile_summary"]
        detected_issues = {
            "total_raw_rows": int(prof_sum["row_count"].sum()),
            "total_null_cells": int(prof_sum["total_null_cells"].sum()),
            "duplicate_business_key_rows": int(prof_sum["duplicate_business_key_rows"].sum()),
            "invalid_date_timestamp_count": int(prof_sum["invalid_date_timestamp_count"].sum()),
            "invalid_status_count": int(prof_sum["invalid_status_count"].sum()),
            "potential_fk_violations": int(prof_sum["potential_fk_violations"].sum()),
            "suspicious_financial_or_qty_rows": int(prof_sum["suspicious_financial_or_qty_rows"].sum()),
        }

        # 5-6-7. Resolve patient identities & produce cross-reference table
        logger.info("[Step 5/10] Resolving canonical patient identities & collision guards...")
        identity_result = resolve_patient_identities(cfg, base_dir=base_dir, write_outputs=True)
        logger.info("[Step 6/10] Cross-reference mapping generated (%d rows).", len(identity_result["patient_cross_reference"]))

        # 7-8. Clean, classify, validate, and emit cleaned & quarantined outputs
        logger.info("[Step 7/10] Cleaning, standardizing, validating, and quarantining all 10 datasets...")
        cleaning_result = clean_all_datasets(cfg, base_dir=base_dir, identity_result=identity_result)

        # 9. Verify raw files remain 100% unchanged + verify expected report artifacts exist
        logger.info("[Step 8/10] Verifying raw file integrity via SHA-256 comparison...")
        hashes_after = _hash_raw_files(dirs["raw_dir"])
        if hashes_before != hashes_after:
            raise RuntimeError("RAW DATA INTEGRITY VIOLATION: One or more raw CSV files changed during processing!")

        expected_reports = [
            "source_profile.csv",
            "source_profile_summary.csv",
            "duplicate_report.csv",
            "null_analysis.csv",
            "invalid_reference_report.csv",
            "identity_match_report.csv",
            "identity_exceptions.csv",
            "identity_resolution_summary.csv",
            "patient_cross_reference.csv",
            "cleaning_summary.csv",
            "validation_scorecard.csv",
            "source_to_target_mapping.csv",
            "data_dictionary.csv",
        ]
        missing_reports = [r for r in expected_reports if not (dirs["reports_dir"] / r).exists()]
        if missing_reports:
            raise FileNotFoundError(f"Expected reports missing: {missing_reports}")

        logger.info("[Step 9/10] Verified all %d CSV reports and raw file immutability.", len(expected_reports))

        end_ts = utc_now_str()
        clean_total = cleaning_result["cleaning_summary"].iloc[-1].to_dict()
        id_sum = dict(zip(
            identity_result["identity_resolution_summary"]["metric"],
            identity_result["identity_resolution_summary"]["count"],
        ))

        run_manifest = {
            "batch_id": batch_id,
            "random_seed": int(cfg["project"]["random_seed"]),
            "started_at_utc": start_ts,
            "finished_at_utc": end_ts,
            "status": "SUCCESS",
            "raw_counts": raw_counts,
            "raw_files_unchanged_sha256": True,
            "detected_source_issues": detected_issues,
            "cleaning_totals": clean_total,
            "identity_summary": id_sum,
            "reports_generated": expected_reports,
        }
        manifest_path = dirs["logs_dir"] / "latest_run_manifest.json"
        manifest_path.write_text(json.dumps(run_manifest, indent=2, default=str), encoding="utf-8")

        logger.info("[Step 10/10] Pipeline completed successfully. Manifest written to %s", manifest_path)
        return run_manifest

    except Exception as exc:
        logger.exception("Member 1 pipeline FAILED: %s", exc)
        raise


def print_final_summary(manifest: dict[str, Any]) -> None:
    ct = manifest["cleaning_totals"]
    ids = manifest["identity_summary"]
    di = manifest["detected_source_issues"]

    print("\n" + "=" * 78)
    print("CAREPOINT DAY 10 - MEMBER 1 FINAL PROCESSING SUMMARY")
    print("=" * 78)
    print(f"Batch ID                    : {manifest['batch_id']}")
    print(f"Random Seed                 : {manifest['random_seed']}")
    print(f"Status                      : {manifest['status']}")
    print(f"Raw SHA-256 Unchanged       : {manifest['raw_files_unchanged_sha256']}")
    print("-" * 78)
    print("RAW DATASET ROW COUNTS:")
    for name in DATASET_ORDER:
        print(f"  {name + '.csv':<28s}: {manifest['raw_counts'][name]:>6,}")
    print(f"  {'TOTAL RAW ROWS':<28s}: {di['total_raw_rows']:>6,}")
    print("-" * 78)
    print("MUTUALLY EXCLUSIVE RECORD CLASSIFICATIONS (RECONCILED 100%):")
    print(f"  Accepted Records            : {int(ct['accepted_rows']):>6,}")
    print(f"  Corrected Records           : {int(ct['corrected_rows']):>6,}")
    print(f"  Cleaned Output Total        : {int(ct['cleaned_output_rows']):>6,}")
    print(f"  Quarantined Records         : {int(ct['quarantined_rows']):>6,}")
    print(f"  Unresolved Identity Records : {int(ct['unresolved_rows']):>6,}")
    print(f"  Rejected Records            : {int(ct['rejected_rows']):>6,}")
    print(f"  Reconciles With Input       : {ct['reconciles_100pct']}")
    print("-" * 78)
    print("PATIENT IDENTITY RESOLUTION:")
    print(f"  Distinct Canonical Keys     : {ids['distinct_canonical_patient_keys']}")
    print(f"  Cross-System Exact Matches  : {ids['matched_cross_system_duplicates']}")
    print(f"  Name-Only Kept Separate     : {ids['name_only_pairs_kept_separate']}")
    print(f"  Uncertain Partial Matches   : {ids['uncertain_partial_matches_unresolved']}")
    print(f"  ID Collisions Blocked       : {ids['cross_system_id_collisions_blocked']}")
    print(f"  Total Identity Exceptions   : {ids['total_identity_exception_rows']}")
    print("-" * 78)
    print(f"Reports Generated           : {len(manifest['reports_generated'])} CSV files in reports/")
    print("=" * 78)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run complete CarePoint Day 10 Member 1 pipeline.")
    parser.add_argument("--config", type=str, default=None, help="Optional path to YAML config file.")
    parser.add_argument("--skip-generate", action="store_true", help="Reuse existing raw CSVs without regenerating.")
    args = parser.parse_args()
    try:
        manifest = run_pipeline(config_path=args.config, skip_generate=args.skip_generate)
        print_final_summary(manifest)
    except Exception as exc:
        print(f"ERROR: Member 1 pipeline failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
