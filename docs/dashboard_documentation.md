# CAREPOINT Dashboard Documentation

## Overview

The Streamlit dashboard presents validated CarePoint MySQL analytics for hospital operations, patient journey, pharmacy, financial reconciliation, admissions, and data quality.

## Configuration

Copy `.env.example` to `.env` and set local MySQL values:

```text
DB_HOST=localhost
DB_PORT=3306
DB_NAME=carepoint_db
DB_USER=root
DB_PASSWORD=<local-password>
LAB_PENDING_THRESHOLD_HOURS=24
```

Credentials are loaded from `.env` and are not committed to source.

## Installation

```powershell
pip install -r dashboard/requirements.txt
```

## Launch

```powershell
streamlit run dashboard/app.py --server.port=8501
```

Open `http://localhost:8501`.

## Features

- Nine database-derived KPI cards
- Department and date filters
- Appointment trend and department comparison
- Laboratory and pharmacy reconciliation charts
- Financial and payment status charts
- Admission distribution
- Patient journey table with search and CSV download
- Payment reconciliation table
- Department operational scorecard
- Data-quality issue counts
- Empty-data and database-failure handling

## Data sources

The dashboard uses `carepoint_db` tables and queries validated in Phases 3 and 4. SQL child records are aggregated before joining where required. Payment collections include only `payment_status = 'Success'`.

## Limitations

- ETL run-control and freshness tables are not present, so dashboard freshness is shown as database-query freshness rather than ETL freshness.
- The 24-hour laboratory threshold is an initial monitoring assumption.
- The dashboard assumes local MySQL access and does not expose patient names or contact details.
- One-to-many reconciliation is summarized in the dashboard; detailed SQL reports remain in `reports/`.

## Validation

The dashboard was launched at `http://localhost:8501`, health endpoint returned `ok`, and the main page loaded KPI cards, charts, operational tables, patient journey, and data-quality sections against `carepoint_db`.

The validated overview screenshot is [dashboard.png](dashboard_screenshots/dashboard.png).
