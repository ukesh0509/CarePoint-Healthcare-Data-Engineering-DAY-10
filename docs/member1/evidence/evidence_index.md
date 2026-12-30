# Member 1 — Evidence Index (`day10/siddiq`)

All screenshots in `docs/member1/screenshots/` are **100% genuine, original Windows PowerShell (`conhost.exe`) captures** taken directly on the author's laptop via native Windows `PrintWindow` / DWM extended frame bounds during actual command execution. Zero mockups, HTML renders, image generators, or fabricated outputs were used.

## Screenshot Evidence Catalog

| ID | Screenshot File | Actual Command Executed | What It Proves |
|---|---|---|---|
| S01 | `01_project_structure_git_branch.png` | `git branch -vv; git remote -v; Get-ChildItem; python --version` | Working branch is `day10/siddiq`, remote points to team repo, project layout matches specification, Python 3.12.10 and required libraries installed |
| S02 | `02_data_generator_execution.png` | `python -m src.data_generator` | All 10 synthetic datasets generated deterministically (`seed=20261210`) with 47,790 total raw rows |
| S03 | `03_raw_datasets_folder.png` | `Get-ChildItem data\raw; Get-Content patient_master.csv / department_master.csv` | All 10 CSV files exist on disk with sizes and PII-free synthetic tokens (`PAT######`, `NAME_*`, `PHONE_TOKEN_*`) |
| S04 | `04_profiling_execution.png` | `python -m src.profiling` | Read-only profiling completes for all 10 raw sources and emits the summary metrics table |
| S05 | `05_profiling_reports_analysis.png` | Inspection of `duplicate_report.csv`, `null_analysis.csv`, `invalid_reference_report.csv` | Exact/BK/txn_ref duplicates, null percentages, invalid FKs, inactive departments, unknown medicines, and medicine mismatches quantified |
| S06 | `06_cleaning_execution.png` | `python -m src.cleaning` | 5-bucket mutually exclusive classification (`ACCEPTED`, `CORRECTED`, `QUARANTINED`, `UNRESOLVED`, `REJECTED`) reconciles 100% across all 10 datasets |
| S07 | `07_cleaned_and_quarantine_folders.png` | `Get-ChildItem data\cleaned; Get-ChildItem data\quarantine` | All 10 cleaned CSVs + `patient_cross_reference.csv` and all 10 per-source quarantine CSVs + `all_quarantined_records.csv` exist |
| S08 | `08_quarantine_records_sample.png` | Inspection of `data/quarantine/all_quarantined_records.csv` | Quarantined/rejected/unresolved rows retain `source_dataset`, `original_source_id`, `record_classification`, `validation_rule`, `batch_id`, and `rejection_reason` |
| S09 | `09_patient_identity_execution.png` | `python -m src.patient_identity` | Deterministic MDM resolution assigns 5,207 `CPK######` keys, merges 60 exact cross-system matches, blocks 20 collision rows, logs 101 exceptions |
| S10 | `10_patient_cross_ref_collision_exceptions.png` | Inspection of `identity_match_report.csv`, `patient_cross_reference.csv`, `identity_exceptions.csv` | Exact 4-attr merge shares CPK; name-only pairs get distinct CPKs; `PAT900001`/`PAT900002` collision (Incident Card 13) blocked; uncertain matches held `UNRESOLVED` |
| S11 | `11_pytest_execution.png` | `pytest` | Real automated test execution showing all 20 unit & integration tests passing |
| S12 | `12_full_pipeline_final_summary.png` | `python -m src.run_member1_pipeline --skip-generate` | Complete repeatable pipeline run, SHA-256 raw immutability `True`, reconciled totals, and final summary |
| S13 | `13_git_status_commits_push.png` | `git status; git branch -vv; git log -n 8 --oneline --decorate; git ls-remote origin day10/siddiq` | Clean working tree, logical Member 1 commits, and verified remote push exclusively to `origin/day10/siddiq` |

## Companion Textual Evidence (`docs/member1/evidence/`)

- `01_dataset_generation_evidence.txt`
- `02_source_profiling_evidence.txt`
- `03_data_cleaning_evidence.txt`
- `04_patient_identity_evidence.txt`
- `05_quarantine_evidence.txt`
- `06_testing_evidence.txt`
- `07_final_pipeline_evidence.json` (copy of `logs/latest_run_manifest.json`)
