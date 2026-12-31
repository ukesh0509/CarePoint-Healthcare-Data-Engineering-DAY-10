# Patient Journey and Reconciliation Documentation

## Scope

This document describes Phase 3 for the CarePoint Member 4 work. Phase 3 uses the verified tables in `carepoint_db` and the real MySQL column names inspected from `information_schema.COLUMNS`.

No original CSV file or existing team table was modified.

## Integrated patient journey

`sql/patient_journey.sql` uses `appointments` as the base table so appointments without visits remain visible. It joins patient and department information, then left joins:

- `visits`
- laboratory aggregate
- prescription aggregate
- dispensing aggregate
- bill aggregate
- successful payment aggregate
- admission aggregate

Child tables are aggregated before joining to prevent duplicate billing or payment amounts. The appointment base returns 995 rows.

## Calculated durations

The SQL uses MySQL `TIMESTAMPDIFF(MINUTE, start, end)`:

- Waiting time: `consultation_start - checkin_time`
- Consultation duration: `consultation_end - consultation_start`
- Laboratory turnaround: `result_ready_at - sample_collected_at`
- Inpatient length of stay: `discharged_at - admitted_at`

The patient journey exposes waiting time and consultation duration, laboratory turnaround as an aggregate average, and average inpatient stay in minutes for visits with admission records.

NULL timestamps are retained as NULL calculations. Negative durations are not silently changed.

## Reconciliation logic

### Pharmacy

`sql/pharmacy_reconciliation.sql` aggregates dispensing by `prescription_id` before joining to prescriptions.

Statuses:

- `Fully Dispensed`: dispensed quantity equals prescribed quantity
- `Partially Dispensed`: dispensed quantity is less than prescribed quantity
- `Excess Dispensed`: dispensed quantity exceeds prescribed quantity
- `Not Dispensed`: no dispensing record exists
- `Medicine Mismatch`: dispensing medicine codes do not match the prescribed medicine code
- `Unmatched`: dispensing exists without a valid prescription

The first four categories and mismatch checks are supported by the current data. Foreign keys prevent orphan dispensing records, so the unmatched category is present for future data-quality cases but currently produces zero rows.

### Payments

`sql/payment_reconciliation.sql` aggregates only `payment_status = 'Success'` payments by `bill_id` before joining to bills. Failed transactions are counted separately and do not contribute to collections.

Bill statuses:

- `Unpaid`: successful payment amount is zero
- `Partially Paid`: successful amount is less than bill net amount
- `Fully Paid`: successful amount equals bill net amount
- `Overpaid`: successful amount exceeds bill net amount

Orphan payments are returned in a separate union row with `Orphan Payment` status. Invalid amounts and invalid/missing references are counted per bill. Duplicate transaction references are not expected because the database enforces uniqueness.

## Data quality

`sql/data_quality.sql` reports:

- appointments without visits
- visits without bills
- missing laboratory results
- prescriptions without dispensing
- admissions without discharge
- failed or other payments
- invalid payment amounts
- invalid payment references
- orphan payments
- duplicate transaction references

The current clean pack reports no missing relationships or financial issues except 206 appointments without visits.

## Export process

Run from the project root:

```powershell
$env:DB_HOST='localhost'
$env:DB_PORT='3306'
$env:DB_NAME='carepoint_db'
$env:DB_USER='root'
$env:DB_PASSWORD='<local-password>'
python export_phase3_reports.py
```

The script executes the four SQL files and writes:

- `reports/patient_journey.csv`
- `reports/pharmacy_reconciliation_report.csv`
- `reports/payment_reconciliation_report.csv`
- `reports/data_quality_report.csv`

## Validation and row counts

Execution produced:

| Output | Rows |
|---|---:|
| `patient_journey.csv` | 995 |
| `pharmacy_reconciliation_report.csv` | 767 |
| `payment_reconciliation_report.csv` | 789 |
| `data_quality_report.csv` | 10 |

Current findings:

- Appointments without visits: 206
- Visits without bills: 0
- Missing laboratory results: 0
- Prescriptions without dispensing: 0
- Admissions without discharge: 0
- Failed or other payments: 0
- Invalid payment amounts: 0
- Invalid payment references: 0
- Orphan payments: 0
- Duplicate transaction references: 0

## Tests

Run:

```powershell
pytest tests/test_reconciliation.py
```

Tests validate report row counts, appointment preservation, duration calculations, reconciliation status values, successful-payment-only reconciliation, and key data-quality metrics.

## Assumptions and limitations

- A `Success` payment contributes to collections; other statuses do not.
- The current dataset uses one bill per visit.
- The database foreign keys prevent orphan records, so unmatched categories remain logic safeguards rather than observed rows.
- The pharmacy mismatch check supports exact medicine-code comparison.
- Laboratory missing-result detection uses `result_ready_at IS NULL`.
- Admission discharge completeness uses a missing `discharged_at` or a status other than `Discharged`.
- No missing timestamp or quantity is inferred or invented.
