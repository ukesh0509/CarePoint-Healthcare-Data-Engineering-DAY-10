# Member 3 — CarePoint ETL & Incremental Processing
Contributor: Nimmanapalli Ukesh Reddy | Day 10 | Mission D - verified MySQL staging and warehouse integration

This package reads the exact shared Member 1 files from repository data/cleaned/ and verifies all 10 source counts against reports/cleaning_summary.csv. It stages the 10 cleaned business datasets and the identity cross-reference in an isolated MySQL database (CarePoint_Member3_Stage). It does not create a second business warehouse or modify Member 2's database. The warehouse adapter uses Member 2's actual SQL schema and publish procedure. The central warehouse load and isolated recovery drills passed on Windows on 31 December 2026. Whole-team analytics and trusted publication are separate tasks.

## Run (Windows CMD, from repository root)
```cmd
python Member_3_ETL\tests\test_member3.py
set "CPOUT=%USERPROFILE%\Documents\CarePoint_Member3_Results"
python Member_3_ETL\run_etl.py --output-root "%CPOUT%\preflight" --preflight-only
python Member_3_ETL\run_etl.py --output-root "%CPOUT%\staging"
```

Enter database password at the prompt; do not put passwords in commands or files. MySQL 8.0 and Pandas, mysql-connector-python required. Run the database demo only once into an empty stage database and fresh output directory. To do another full proof, specify a distinct staging database such as --database CarePoint_Member3_Stage_Run2 and a new output root; no deletion commands are included.

## Verified preflight and expected staging
- 47,790 raw records = 45,497 clean business records + 2,293 excluded records.
- 5,335 cross-reference rows, including 68 unresolved rows with blank canonical key. These are audit/staging data, not accepted patients.
- 5,222 cleaned patient registrations map to 5,162 unique canonical patient keys. Never count each registration as a separate canonical patient.
- Exact expected staged row count: 50,832 (45,497 + 5,335).
- 1,380 clean visits lack appointment IDs; nullable foreign key is intentional.
- 10 staging unit tests and 9 warehouse adapter tests passed; both actual MySQL execution stages passed on MySQL 8.0.46.

The demo loads clean files (not raw rejected records), injects a transaction failure after billing writes, rolls back, completes a full load, replays it, incrementally updates one lab result and one bill with later updated_at, replays these updates, redelivers the payment file, and tries an old snapshot. The original datasets never change. Demo fixtures are separate from the shared data. Successful-payment amounts are operational staging totals, not certified revenue. The billing correction is not a final reconciled business value.

## Final warehouse
Run Member_3_ETL/warehouse_etl.py from repository root, using a fresh external results folder and a fresh isolated demo database. See docs/warehouse_integration.md and docs/member3_testing_report.md. The central baseline contains 50,892 rows (45,497 clean business records + 60 doctors + 5,335 identity cross-references), with 5,162 distinct canonical patients. Successful-payment stream amount INR 14,168,268.97 and net bill amount INR 15,208,668.03 are un-reconciled operational amounts, not certified revenue. No synthetic correction was applied to the central baseline.
