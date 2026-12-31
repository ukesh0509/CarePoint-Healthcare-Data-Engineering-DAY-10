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
