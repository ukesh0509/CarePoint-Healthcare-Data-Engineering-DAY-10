# CAREPOINT System Architecture

## Architecture overview

The CAREPOINT platform is a local data analytics application that transforms synthetic CSV operational datasets into MySQL analytics and a Streamlit management dashboard.

```mermaid
flowchart LR
    A[CSV datasets in Data/] --> B[Python Pandas load_data.py]
    B --> C[MySQL carepoint_db warehouse]
    C --> D[SQL patient journey and reconciliation]
    C --> E[SQL business analytics]
    D --> F[Python CSV exports]
    E --> F
    F --> G[Streamlit dashboard]
    C --> G
```

## System components

### 1. Source datasets

The `Data/` folder contains 11 operational CSV files and supporting README/data dictionary files. The original source files are read-only inputs.

### 2. Data loading

`load_data.py` reads CSV files with Pandas and inserts rows into MySQL. `sql/schema.sql` defines 11 warehouse tables and foreign-key relationships.

### 3. MySQL warehouse

`carepoint_db` stores operational records. The warehouse is the authoritative source for SQL analytics and dashboard queries.

### 4. SQL analytics

- `patient_journey.sql` integrates the patient journey and calculates durations.
- `pharmacy_reconciliation.sql` reconciles prescriptions and dispensing.
- `payment_reconciliation.sql` reconciles bills and successful payments.
- `data_quality.sql` reports relationship and reconciliation issues.
- `business_analytics.sql` contains 12 management queries.
- `management_views.sql` creates reusable management views.

### 5. Python reporting

`export_phase3_reports.py` and `export_phase4_reports.py` execute validated SQL and export CSV reports. Reports are reproducible from the warehouse.

### 6. Streamlit dashboard

The dashboard uses:

- `database.py` for environment-based SQLAlchemy connections.
- `queries.py` for reusable parameterized MySQL queries.
- `charts.py` for Plotly charts.
- `app.py` for filters, KPI cards, tables, downloads, and sections.

## Data flow

1. CSV source files are validated for keys and relationships.
2. Pandas converts source rows into Python values.
3. `load_data.py` inserts rows into the MySQL warehouse.
4. SQL CTEs aggregate child records before joining.
5. Analytics and reconciliation SQL returns validated results.
6. Python exports CSV reports.
7. Streamlit reads the MySQL warehouse for live dashboard values.

## Processing responsibilities

| Component | Responsibility |
|---|---|
| CSV/Pandas | Source ingestion and initial data validation |
| MySQL | Persistent warehouse, constraints, and SQL analytics |
| SQL | Joins, aggregations, reconciliation, KPI calculations |
| Python reporting | Executing SQL and creating CSV outputs |
| Streamlit | Interactive presentation and downloads |
| Plotly | Interactive charts |

## Technology choices

- **Pandas** provides CSV ingestion and report DataFrames.
- **MySQL** provides the local relational warehouse.
- **SQLAlchemy** provides a safe, environment-configured database connection.
- **Streamlit** provides a local interactive dashboard.
- **Plotly** provides interactive chart rendering.
- **Pytest** provides automated validation.

## Security and configuration

Database settings are read from environment variables or `.env`. Real credentials are excluded from Git. Dashboard and reporting code does not hardcode passwords.

## Current limitation

ETL run-control tables are not present. The dashboard therefore reports database-query freshness and does not invent ETL freshness or rejected-record counts.
