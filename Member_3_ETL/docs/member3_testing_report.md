# Day 10 — Member 3 final testing and validation
Contributor: Nimmanapalli Ukesh Reddy | 31 December 2026
Environment: Windows, Python 3.13.5, Pandas 3.0.1, MySQL 8.0.46, mysql-connector-python 26.10.0.

## Actual execution results
- 47,790 raw = 45,497 cleaned business + 2,293 excluded records.
- 5,335 identity cross-reference rows, including 68 unresolved audit-only rows; 5,222 patient registrations represent 5,162 distinct canonical patients.
- 50,832 source staging rows; 60 derived doctors; 50,892 warehouse business and cross-reference rows, excluding staging and audit tables.
- 10/10 staging unit tests and 9/9 warehouse adapter tests passed.

| Scenario | Read | Inserted* | Updated | Duplicate | Stale | Status |
|---|---:|---:|---:|---:|---:|---|
| Central baseline | 50,832 | 50,832 | 0 | 0 | 0 | PASS |
| Central replay | 50,832 | 0 | 0 | 50,832 | 0 | PASS |
| Isolated controlled CHECK failure | 50,832 | 0 | 0 | 0 | 0 | Expected FAILED, rollback PASS |
| Isolated corrected full load | 50,832 | 50,832 | 0 | 0 | 0 | PASS |
| Lab and billing incremental | 2 | 0 | 2 | 0 | 0 | PASS |
| Incremental replay | 2 | 0 | 0 | 2 | 0 | PASS |
| Payment replay | 5,194 | 0 | 0 | 5,194 | 0 | PASS |
| Old snapshot replay | 10,280 | 0 | 0 | 10,278 | 2 | PASS |

*Source rows inserted; Doctor is separately derived during full publish.

## Results and scope
The actual central database is CarePoint_Healthcare_DB. The isolated MySQL demo database CarePoint_Member3_Warehouse_Demo uses the same schema. The real Bill CHECK constraint blocked the invalid synthetic batch and all business rows rolled back; a corrected full load succeeded. Two controlled versioned updates, for a late lab result and a revised bill, were written only to the demo. Replays added no business rows. Older snapshot versions did not overwrite the two newer versions. The central database retained the exact source baseline. Source files and Member 2 SQL were unchanged.

Central successful-payment amount INR 14,168,268.97 and bill net total INR 15,208,668.03 are source-aligned operational amounts, not certified revenue. Payment reconciliation and trusted publication remain Member 4/5 responsibilities.

Evidence: reports/staging_execution/ and reports/warehouse_execution/ contain actual saved execution and unit-test outputs. Generated evidence graphics, if created, are labelled report-derived rather than screenshots.
