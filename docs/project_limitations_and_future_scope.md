# Project Limitations and Future Scope

## Current limitations

### Synthetic data

The project uses synthetic operational datasets with no real patient information. It demonstrates analytics behavior but should not be treated as evidence of clinical or production performance.

### Unmatched appointments

The current dataset contains 206 appointments without visits. These records are preserved and reported rather than removed.

### Laboratory threshold

The pending laboratory threshold is currently 24 hours. This is a project-level monitoring assumption and not a universal clinical turnaround standard.

### ETL freshness

No ETL run-control tables are available. The dashboard cannot report actual ETL last-run time, rejected record counts, or unresolved record counts without inventing values.

### Operational scope

The dashboard is intended for local academic and demonstration use. It does not include role-based access, audit logging, or production-grade deployment.

### Data-quality cases

The clean synthetic pack contains no failed payments, invalid amounts, invalid references, duplicate transaction references, orphan payments, or missing dispensing records. Reconciliation logic supports these cases, but the current report contains no observed rows for several categories.

## Implemented features

- 11-table MySQL warehouse.
- CSV loading and relationship validation.
- Patient journey integration.
- Pharmacy and payment reconciliation.
- 12 business analytics queries.
- Streamlit KPI dashboard and interactive charts.
- CSV report export.
- Automated tests.
- Local environment configuration.

## Proposed future enhancements

- ETL run-control and rejected-record monitoring.
- Automated data-quality alerting.
- Configurable clinical and operational thresholds.
- Role-based dashboard access.
- Historical trend forecasting.
- Capacity and resource-utilization analytics.
- Additional laboratory and pharmacy quality indicators.
- Production deployment with secure secrets management.
- Audit logging and user activity monitoring.
- Integration with a controlled hospital source system.
