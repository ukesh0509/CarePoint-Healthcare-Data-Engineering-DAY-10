"""Automated tests for src/profiling.py (Member 1)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from src.config_loader import DATASET_ORDER, load_config, read_raw_csv
from src.profiling import profile_all_sources


def _dir_hashes(raw_dir: Path) -> dict[str, str]:
    return {
        f"{name}.csv": hashlib.sha256((raw_dir / f"{name}.csv").read_bytes()).hexdigest()
        for name in DATASET_ORDER
    }


def test_profiling_reports_generated() -> None:
    reports_dir = Path("reports")
    expected = [
        "source_profile.csv",
        "source_profile_summary.csv",
        "duplicate_report.csv",
        "null_analysis.csv",
        "invalid_reference_report.csv",
        "source_to_target_mapping.csv",
        "data_dictionary.csv",
    ]
    for fname in expected:
        assert (reports_dir / fname).exists(), f"Missing report: {fname}"
        df = pd.read_csv(reports_dir / fname)
        assert len(df) > 0, f"Empty report: {fname}"


def test_profiling_calculations_match_raw_data() -> None:
    summary = pd.read_csv("reports/source_profile_summary.csv")
    null_rep = pd.read_csv("reports/null_analysis.csv")
    dup_rep = pd.read_csv("reports/duplicate_report.csv")

    assert set(summary["dataset_name"]) == set(DATASET_ORDER)

    for name in DATASET_ORDER:
        raw_df = read_raw_csv(Path("data/raw") / f"{name}.csv")
        row = summary[summary["dataset_name"] == name].iloc[0]
        assert int(row["row_count"]) == len(raw_df)
        assert int(row["column_count"]) == len(raw_df.columns)

        # Verify exact duplicate row count matches pandas directly
        dup_row = dup_rep[dup_rep["dataset"] == name].iloc[0]
        assert int(dup_row["exact_duplicate_rows"]) == int(raw_df.duplicated(keep="first").sum())

        # Verify null cell sum matches null_analysis.csv
        ds_nulls = null_rep[null_rep["dataset"] == name]
        assert int(ds_nulls["null_count"].sum()) == int(row["total_null_cells"])
        assert len(ds_nulls) == len(raw_df.columns)


def test_invalid_reference_detection_captures_key_issues() -> None:
    ref = pd.read_csv("reports/invalid_reference_report.csv")
    issue_types = set(ref["issue_type"])
    assert "INVALID_FOREIGN_KEY" in issue_types
    assert "NULL_FOREIGN_KEY" in issue_types
    assert "INACTIVE_DEPARTMENT_REF" in issue_types
    assert "UNKNOWN_MEDICINE_CODE" in issue_types
    assert "MEDICINE_CODE_MISMATCH" in issue_types


def test_source_to_target_and_data_dictionary_cover_all_datasets() -> None:
    s2t = pd.read_csv("reports/source_to_target_mapping.csv")
    dd = pd.read_csv("reports/data_dictionary.csv")
    assert set(s2t["source_file"]) == {f"{d}.csv" for d in DATASET_ORDER}
    assert set(dd["dataset"]) == set(DATASET_ORDER)
    assert s2t["business_grain"].notna().all()
    assert dd["business_grain"].notna().all()


def test_profiling_preserves_raw_files_unchanged(tmp_path: Path) -> None:
    raw_dir = Path("data/raw")
    before = _dir_hashes(raw_dir)
    cfg = load_config()
    # Run profiling reading repo raw files, writing reports to tmp_path
    cfg_copy = {**cfg, "paths": {**cfg["paths"], "raw_dir": str(raw_dir.resolve()), "reports_dir": str(tmp_path / "reports"), "logs_dir": str(tmp_path / "logs")}}
    profile_all_sources(cfg_copy)
    after = _dir_hashes(raw_dir)
    assert before == after
