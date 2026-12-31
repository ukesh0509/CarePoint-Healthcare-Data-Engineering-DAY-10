# Business Analytics Documentation

## Scope

Phase 4 implements 12 MySQL business intelligence queries in `sql/business_analytics.sql` and management views in `sql/management_views.sql`. The implementation uses the actual `carepoint_db` schema inspected from `information_schema.COLUMNS`.

No source CSV or existing warehouse table was modified.

## Configuration

Pending laboratory monitoring uses:

```sql
SET @LAB_PENDING_THRESHOLD_HOURS = 24;
```

Twenty-four hours is an initial project-level monitoring assumption, not a universal clinical turnaround standard. Change the variable in `sql/business_analytics.sql` or provide a later application-level configuration.

## Query definitions

1. **Daily appointment volume**: counts appointments by date, department, and appointment status.
2. **Appointment-to-visit conversion**: counts appointments and linked visits by department and calculates conversion percentage.
3. **Average waiting time**: averages `consultation_start - checkin_time` in minutes for complete timestamp pairs.
4. **Average consultation duration**: averages `consultation_end - consultation_start` in minutes.
5. **Laboratory turnaround**: averages `result_ready_at - sample_collected_at` by test code and department.
6. **Pending laboratory results**: returns missing-result orders whose `ordered_at` is more than 24 hours before the current database time.
7. **Prescribed versus dispensed**: aggregates dispensing by prescription before comparing quantities by medicine code.
8. **Daily billing**: aggregates charges, discounts, and net revenue by bill date and department.
9. **Bill payment reconciliation**: aggregates successful payments by bill before categorizing unpaid, partially paid, fully paid, and overpaid bills.
10. **Admission analytics**: counts admissions, averages stay in minutes, and counts pending discharges by department.
11. **Patient revisit count**: uses canonical `patient_id`; revisit count is appointment count minus one for patients with multiple appointments.
12. **Department scorecard**: combines department appointment, visit, waiting, consultation, laboratory, revenue, discount, and successful collection metrics using pre-aggregated CTEs.

## NULL and duplicate handling

- Duration calculations require both timestamps.
- Pending laboratory detection requires `ordered_at`.
- Payment collections include only `payment_status = 'Success'`.
- Child aggregates prevent bill and payment multiplication.
- `COALESCE` is used for counts and collection totals.
- The scorecard uses CTEs instead of joining all child tables together.

## Export

Run:

```powershell
$env:DB_HOST="localhost"
$env:DB_PORT="3306"
$env:DB_NAME="carepoint_db"
$env:DB_USER="root"
$env:DB_PASSWORD="<local-password>"
python export_phase4_reports.py
```

Exports:

- `reports/business_kpis.csv`
- `reports/department_scorecard.csv`

## Actual execution results

The 12 queries returned:

| Query | Rows |
|---|---:|
| 1 Daily appointment volume | 831 |
| 2 Appointment-to-visit conversion | 5 |
| 3 Average waiting time | 5 |
| 4 Average consultation duration | 5 |
| 5 Laboratory turnaround | 25 |
| 6 Pending laboratory results | 0 |
| 7 Prescribed versus dispensed | 5 |
| 8 Daily billing | 635 |
| 9 Payment reconciliation | 1 |
| 10 Admission analytics | 5 |
| 11 Patient revisit count | 333 |
| 12 Department scorecard | 7 |

The exported KPI and department scorecard reports contain 4 and 7 rows respectively.

## Observations and limitations

- The current clean pack has no laboratory orders beyond the 24-hour pending threshold.
- Query 9 has one status row because the current synthetic dataset contains only fully paid bills.
- Query 11 identifies 333 patients with more than one appointment using canonical `patient_id`.
- Current data includes 5 departments in the analytics, while `department_master` contains 7 departments; departments with no relevant activity can have NULL or zero metrics.
- The 24-hour threshold is a monitoring assumption and should be reviewed against operational policy.
