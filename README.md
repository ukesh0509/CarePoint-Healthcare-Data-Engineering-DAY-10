# CAREPOINT - Healthcare Operations & Patient Journey Intelligence Platform

CAREPOINT is a local healthcare analytics project that integrates synthetic hospital operational data into a MySQL warehouse and presents validated analytics through SQL reports and a Streamlit dashboard.

## Project overview

The project supports healthcare operations analysis across patient appointments, visits, laboratory orders, prescriptions, pharmacy dispensing, bills, payments, and admissions. The supplied datasets are synthetic and contain no real patient information.

## Problem statement

Hospital operational data is commonly distributed across separate appointment, clinical, laboratory, pharmacy, billing, payment, and admission records. CAREPOINT demonstrates how these records can be connected to support patient journey analysis, operational monitoring, financial reconciliation, and management reporting.

## Objectives

- Integrate operational records into a patient journey dataset.
- Identify unmatched appointments, bills, laboratory results, dispensing records, payments, and admissions.
- Calculate waiting time, consultation duration, laboratory turnaround, and inpatient stay.
- Reconcile prescribed quantities, bill amounts, and successful payments.
- Provide 12 management analytics queries.
- Provide an interactive local dashboard and reproducible CSV reports.
- Document and test the complete implementation.

## Proposed solution

CSV datasets are loaded into a local MySQL warehouse. SQL aggregates child records before joining them to avoid duplicate financial counting. Python generates reproducible reports, and Streamlit presents validated MySQL results through KPI cards, charts, tables, filters, and downloads.

## Key features

- Integrated patient journey with unmatched-record indicators.
- Pharmacy reconciliation by prescribed and dispensed quantity.
- Payment reconciliation using successful payments only.
- 12 business intelligence queries.
- Department and date filtering.
- Appointment, laboratory, pharmacy, financial, and admission analytics.
- Patient journey search and CSV download.
- Department operational scorecard.
- Data-quality issue reporting.
- Local MySQL configuration through `.env`.

## Technology stack

- Python 3
- Pandas
- NumPy
- MySQL
- SQLAlchemy
- mysql-connector-python
- Streamlit
- Plotly
- python-dotenv
- Pytest

## System architecture

```text
CSV datasets
    -> Python/Pandas loading (load_data.py)
    -> MySQL carepoint_db warehouse
    -> SQL analytics and reconciliation
    -> Python CSV report generation
    -> Streamlit dashboard
```

See [System Architecture](docs/system_architecture.md) for the complete component and data-flow description.

## Project structure

```text
H10/
├── Data/
├── dashboard/
│   ├── app.py
│   ├── database.py
│   ├── queries.py
│   ├── charts.py
│   └── requirements.txt
├── docs/
│   ├── dashboard_screenshots/dashboard.png
│   └── ...
├── reports/
├── sql/
├── tests/
├── .env.example
├── .gitignore
├── load_data.py
├── export_phase3_reports.py
├── export_phase4_reports.py
└── README.md
```

## Database overview

The warehouse contains 11 tables:

- `patient_master`
- `department_master`
- `doctor_master`
- `appointments`
- `visits`
- `lab_orders`
- `prescriptions`
- `pharmacy_dispensing`
- `bills`
- `payments`
- `admissions_discharge`

See [Database Documentation](docs/database_documentation.md) for keys, relationships, and important columns.

## Data processing and ETL workflow

1. Inspect and validate source CSV files.
2. Create `carepoint_db` warehouse tables from `sql/schema.sql`.
3. Load the 11 CSV datasets using `load_data.py`.
4. Validate primary keys and foreign-key relationships.
5. Execute Phase 3 reconciliation SQL.
6. Execute Phase 4 business analytics SQL.
7. Export reports with the Phase 3 and Phase 4 export scripts.
8. Query the warehouse from Streamlit.

## Patient journey analytics

The patient journey uses appointments as the base record so appointments without visits remain visible. Child laboratory, prescription, dispensing, bill, payment, and admission records are aggregated before joining. The implementation calculates waiting time, consultation duration, laboratory turnaround, and inpatient stay with MySQL `TIMESTAMPDIFF`.

## Pharmacy and payment reconciliation

Pharmacy reconciliation compares prescribed and dispensed quantities and identifies fully, partially, excessively, or not dispensed records, as well as medicine mismatches and unmatched dispensing.

Payment reconciliation aggregates successful payments by `bill_id` before joining to bills. Failed payments do not contribute to collections. Bills are classified as Unpaid, Partially Paid, Fully Paid, or Overpaid.

## Twelve business intelligence queries

The SQL file implements analytics for:

1. Daily appointments by department and status.
2. Appointment-to-visit conversion.
3. Average waiting time.
4. Average consultation duration.
5. Laboratory turnaround.
6. Pending laboratory results beyond threshold.
7. Prescribed versus dispensed quantities.
8. Daily billing and net revenue.
9. Bill payment reconciliation.
10. Admission and discharge analytics.
11. Patient revisit count.
12. Department operational scorecard.

## Dashboard

The dashboard includes KPI cards, department/date filters, operational charts, financial analytics, patient journey search/download, pharmacy reconciliation, payment reconciliation, department scorecard, and data-quality reporting.

![CAREPOINT dashboard](docs/dashboard_screenshots/dashboard.png)

## Installation prerequisites

- Python 3
- MySQL server
- PowerShell
- pip

## Database configuration

Copy `.env.example` to `.env` and set local values:

```text
DB_HOST=localhost
DB_PORT=3306
DB_NAME=carepoint_db
DB_USER=root
DB_PASSWORD=<local-password>
LAB_PENDING_THRESHOLD_HOURS=24
```

The 24-hour laboratory threshold is a configurable project-level monitoring assumption, not a universal clinical turnaround standard.

## Installation

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r dashboard/requirements.txt
```

## Database setup and loading

```powershell
mysql -u root -p
```

Create `carepoint_db` or use an approved database, then run:

```powershell
Get-Content sql/schema.sql | mysql -u root -p carepoint_db
python load_data.py
```

## Report generation

```powershell
python export_phase3_reports.py
python export_phase4_reports.py
```

## Dashboard launch

```powershell
streamlit run dashboard/app.py --server.port=8501
```

Open `http://localhost:8501`.

## Testing

```powershell
pytest -q
```

## Actual project results

- 500 patients
- 995 appointments
- 789 visits
- 796 laboratory orders
- 767 prescriptions
- 767 dispensing records
- 789 bills
- 789 payments
- 71 admissions
- 206 appointments without visits
- 2,411,880.00 total net revenue
- 2,411,880.00 successful collections

No duplicate transaction references or orphan payments were observed in the corrected dataset.

## Limitations

- The project uses a synthetic analytics dataset.
- ETL run-control tables are not present, so ETL freshness cannot be reported from database metadata.
- The 24-hour laboratory threshold is a project monitoring assumption.
- The current clean pack contains 206 appointments without visits.
- The dashboard is configured for local use and does not provide role-based access.

## Future enhancements

- ETL run-control and automated data-quality monitoring.
- Configurable clinical and operational thresholds.
- Additional forecasting and resource-utilization analytics.
- Role-based dashboard access.
- Production-grade deployment and audit logging.

## Documentation

- [System Architecture](docs/system_architecture.md)
- [Database Documentation](docs/database_documentation.md)
- [End-to-End Execution Guide](docs/end_to_end_execution_guide.md)
- [Testing and Validation](docs/testing_and_validation.md)
- [Project Limitations and Future Scope](docs/project_limitations_and_future_scope.md)
- [Dashboard Documentation](docs/dashboard_documentation.md)
# CarePoint-Healthcare-Data-Engineering-DAY-10
Healthcare Operations and Patient Journey Intelligence Platform using Python, Pandas, SQL and MySQL

---

## Member 1 — Data Profiling & Patient Identity Engineer (`day10/siddiq`)

Implemented by **Siddiq** on branch `day10/siddiq`. All datasets are **100% synthetic and PII-free** (`NAME_*`, `PHONE_TOKEN_*`, `PAT######`).

### Architecture & Modules

| Path | Responsibility |
|---|---|
| `config/member1_config.yaml` | Deterministic seed (`20261210`), batch ID, dataset targets, DQ thresholds, and vocabularies |
| `src/config_loader.py` | Shared config, metadata, standardisation helpers, and logging |
| `src/data_generator.py` | Generates all 10 synthetic healthcare source CSVs (`47,790` raw rows) into `data/raw/` |
| `src/profiling.py` | Read-only profiling, anomaly discovery, source-to-target mapping & data dictionary (`reports/`) |
| `src/patient_identity.py` | Deterministic canonical patient resolution (`CPK######`), name-only guard & Incident Card 13 collision blocking |
| `src/cleaning.py` | 5-bucket mutually exclusive classification (`ACCEPTED`, `CORRECTED`, `QUARANTINED`, `UNRESOLVED`, `REJECTED`) |
| `src/run_member1_pipeline.py` | Repeatable 10-step orchestrator with SHA-256 raw immutability verification |
| `tests/` | 20 automated pytest unit & integration tests (`pytest.ini` configured) |
| `docs/member1/` | Implementation report PDF, testing report PDF, evidence index PDF, architecture diagrams & genuine screenshots |

### Execution

```powershell
# Install dependencies (Python 3.12+)
pip install -r requirements.txt

# Run the complete Member 1 workflow
python -m src.run_member1_pipeline

# Run automated tests
pytest
```

### Key Results (`BATCH_2026_12_30_M1_001`)

- **Total Raw Rows Generated:** `47,790` across all 10 CSV datasets (every dataset exceeds its minimum both raw and cleaned)
- **Cleaned Output Rows:** `45,497` (`36,502` Accepted + `8,995` Corrected)
- **Excluded With Full Audit Trail:** `2,293` (`1,554` Quarantined + `86` Unresolved Identity + `653` Rejected) — **100% Reconciled**
- **Canonical Patient Keys:** `5,207` distinct `CPK######` keys (`60` exact cross-system matches merged, `27` name-only pairs kept separate, `30` uncertain partial matches held `UNRESOLVED`, `20` cross-system ID collision rows blocked, `101` total identity exception rows)
- **Automated Tests:** `20 passed` (`pytest`)
- **Downstream Handoff:** `data/cleaned/` (10 clean CSVs + `patient_cross_reference.csv`) and `reports/source_to_target_mapping.csv` / `reports/data_dictionary.csv` ready for Member 2 MySQL warehouse integration.

See [docs/member1/README_MEMBER1.md](docs/member1/README_MEMBER1.md) for the full deliverable index.


---

## Member 2 — MySQL Data Warehouse Engineer (`day10/charan`)

Implemented by **Charan** on branch `day10/charan`. Designs and delivers the central `CarePoint_Healthcare_DB` MySQL 8.0+ relational warehouse, staging layer, constraints, indexes, ER diagram, data dictionary, and query performance benchmark.

### Architecture & Deliverables

| Path | Responsibility |
|---|---|
| `sql/create_database.sql` | Creates `CarePoint_Healthcare_DB` (`utf8mb4`, `STRICT_TRANS_TABLES`) |
| `sql/create_tables.sql` | Creates all 11 core business tables (`Department`, `Doctor`, `Patient`, `Appointment`, `Visit`, `Lab_Order`, `Prescription`, `Pharmacy_Dispensing`, `Admission`, `Bill`, `Payment`) + `Patient_Cross_Reference` + `ETL_Run_Control` |
| `sql/create_constraints.sql` | Enforces natural-key `UNIQUE` constraints, `FOREIGN KEY` relationships, and MySQL 8.0 `CHECK` constraints |
| `sql/create_indexes.sql` | Creates composite B-Tree & watermark (`updated_at`) indexes for Mission G analytics and Member 3 incremental ETL |
| `sql/create_staging_tables.sql` | Creates `stg_*` staging tables for lock-free batch landing prior to atomic publish |
| `sql/load_staging_to_warehouse.sql` | `sp_publish_batch_to_warehouse` stored procedure with `START TRANSACTION`, `COMMIT`, `ROLLBACK` error handler, and idempotent `ON DUPLICATE KEY UPDATE` |
| `docs/erd.png` / `docs/erd.mmd` | High-resolution Entity Relationship Diagram and Mermaid source |
| `docs/data_dictionary.md` | Complete table-grain and column-level database data dictionary |
| `src/benchmark_indexes.py` | Query plan & execution benchmark before vs. after indexing (`reports/index_performance_comparison.md`) |
| `tests/test_member2_warehouse.py` | Automated `pytest` verification for DDL, constraints, FK integrity, idempotent upserts, rollback, and index speedups |

### Execution

```powershell
# 1. Provision MySQL 8.0+ warehouse (run in order)
mysql -u root -p < sql/create_database.sql
mysql -u root -p CarePoint_Healthcare_DB < sql/create_tables.sql
mysql -u root -p CarePoint_Healthcare_DB < sql/create_constraints.sql
mysql -u root -p CarePoint_Healthcare_DB < sql/create_indexes.sql
mysql -u root -p CarePoint_Healthcare_DB < sql/create_staging_tables.sql
mysql -u root -p CarePoint_Healthcare_DB < sql/load_staging_to_warehouse.sql

# 2. Run index performance benchmark & automated tests
python -m src.benchmark_indexes
pytest tests/test_member2_warehouse.py -v
```
