# Member 3 - Warehouse integration with Member 2

The adapter uses the unmodified Member 2 DDL, constraints, indexes, typed staging tables and sp_publish_batch_to_warehouse procedure. It initializes missing schema objects, skips existing named constraints/indexes, and refuses an existing different procedure or a partially populated/conflicting central warehouse. Source and SQL hashes are verified after execution.

## Run from repository root in Windows CMD
```cmd
python Member_3_ETL\tests\test_warehouse_adapter.py
set "CPOUT=%USERPROFILE%\Documents\CarePoint_Member3_Results"
python Member_3_ETL\warehouse_etl.py --output-root "%CPOUT%\warehouse_preflight" --preflight-only
python Member_3_ETL\warehouse_etl.py --output-root "%CPOUT%\warehouse"
```

Enter your MySQL password at the prompt. The adapter creates/uses:
- CarePoint_Healthcare_DB: shared baseline, full publish and safe replay only.
- CarePoint_Member3_Warehouse_Demo: isolated copy of Member 2's schema for controlled incident injections. An empty demo is required. No database drops or destructive resets.

## Expected counts
45,497 cleaned business records, 5,335 cross-reference records and 60 derived synthetic doctors = 50,892 business and cross-reference rows (excluding staging and audit tables). 5,222 patient registrations map to 5,162 canonical patient keys; 68 unresolved identity cross-reference rows remain audit-only. Successful payments are INR 14,168,268.97 (not certified revenue).

The publish procedure has unconditional upserts. The Python adapter filters exact duplicates, stale source versions and equal-version conflicts before placing eligible records into staging. Full baseline refuses existing different rows and partial populated data. Incremental changes supported for lab orders and bills; replay of identical payments is skipped. Payment transaction reference collision raises a validation error. Each batch uses a unique publish identifier and per-source audit counts in ETL_Run_Control. Source manifest hashes remain in evidence JSON. Central baseline and Member 2 SQL remain unchanged after the demo. Demo changes are not published to downstream management reporting.

The isolated CHECK failure forces an invalid bill through typed staging, then asserts all warehouse tables remain empty. A corrected full rerun loads the exact clean data. The incremental drill updates a late laboratory result and a revised bill, replays both, redelivers the payment file and replays a stale snapshot. SQL queries verify row counts and exact source business values, payment totals, billing revision and derived doctor mapping. No claim of trusted revenue publication; Member 4 and Member 5 perform downstream reconciliation and quality gating.

The reference contract, nine adapter tests and actual MySQL 8.0.46 warehouse execution passed on Windows on 31 December 2026. See the collected execution reports for exact counts and audit batches.
