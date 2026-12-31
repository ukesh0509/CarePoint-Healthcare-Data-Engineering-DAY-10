# Testing and Validation

## Validation scope

This document consolidates the executed validation evidence from Phases 1 through 5.

## Phase 1 dataset inspection

- 11 operational datasets were inspected.
- Source datasets had zero missing cells and zero fully duplicated rows.
- All supplied child foreign keys resolved to parent records.
- Row counts:
  - patients: 500
  - departments: 7
  - doctors: 8
  - appointments: 995
  - visits: 789
  - laboratory orders: 796
  - prescriptions: 767
  - dispensing records: 767
  - bills: 789
  - payments: 789
  - admissions: 71
- The original billing/payment identifiers were corrected before loading.
- Corrected files contained 789 unique bill IDs, 789 unique payment IDs, and 789 unique transaction references.

## Phase 2 MySQL validation

- MySQL connection was verified at `localhost:3306`.
- `carepoint_db` was created and verified.
- The warehouse contains 11 tables and 71 columns.
- Loaded row counts:
  - patients: 500
  - departments: 7
  - doctors: 8
  - appointments: 995
  - visits: 789
  - laboratory orders: 796
  - prescriptions: 767
  - dispensing records: 767
  - bills: 789
  - payments: 789
  - admissions: 71
- Post-load orphan payment count: 0.
- Post-load orphan bill count: 0.

## Phase 3 patient journey and reconciliation

Executed reports:

| Report | Rows |
|---|---:|
| Patient journey | 995 |
| Pharmacy reconciliation | 767 |
| Payment reconciliation | 789 |
| Data quality | 10 |

Actual observations:

- appointments without visits: 206
- visits without bills: 0
- missing laboratory results: 0
- prescriptions without dispensing: 0
- admissions without discharge: 0
- failed or other payments: 0
- invalid payment amounts: 0
- invalid payment references: 0
- orphan payments: 0
- duplicate transaction references: 0

The reconciliation test suite passed.

## Phase 4 business analytics

The 12 SQL queries returned:

| Query | Rows |
|---|---:|
| Daily appointment volume | 831 |
| Appointment-to-visit conversion | 5 |
| Average waiting time | 5 |
| Average consultation duration | 5 |
| Laboratory turnaround | 25 |
| Pending laboratory results | 0 |
| Prescribed versus dispensed | 5 |
| Daily billing | 635 |
| Payment reconciliation | 1 |
| Admission analytics | 5 |
| Patient revisit count | 333 |
| Department scorecard | 7 |

Exported reports:

- `business_kpis.csv`: 4 rows
- `department_scorecard.csv`: 7 rows

Actual KPI values:

- appointments: 995
- completed visits: 789
- billed net amount: 2,411,880.00
- successful collections: 2,411,880.00

The department scorecard revenue and collection totals both sum to 2,411,880.00.

## Phase 5 dashboard

Dashboard launch was executed at:

```text
http://localhost:8501
```

The Streamlit health endpoint returned `ok`. The main page was loaded against `carepoint_db` and rendered:

- KPI cards
- department/date filters
- appointment and department charts
- laboratory and pharmacy charts
- financial and payment charts
- department scorecard
- patient journey table
- reconciliation table
- data-quality section

Dashboard screenshots were saved in `docs/dashboard_screenshots/`.

## Complete test execution

Final complete test suite command:

```powershell
pytest -q
```

Final result:

```text
10 passed
```

Additional validation:

- Documentation link check: 13 Markdown files checked, 0 broken links.
- Required deliverable check: all required dashboard, SQL, and documentation files present.
- Credential scan: no real password detected in source or documentation files.

The test suite covered dashboard configuration, business KPI calculations and scorecard totals, reconciliation, relationship preservation, duration calculations, and data-quality metrics.

## Known observations

- 206 appointments do not have matching visits.
- No pending laboratory orders exceeded the initial 24-hour project monitoring threshold.
- The current clean dataset contains no partial, unpaid, overpaid, failed, orphan, or duplicate-payment cases.
- No ETL run-control tables are available.
