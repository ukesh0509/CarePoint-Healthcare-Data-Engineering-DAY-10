# MySQL Schema Validation

## Connection

- Server: `localhost:3306`
- Database: `carepoint_db`
- Authentication: successful
- Database creation: approved and completed
- Existing team tables: none

The database did not exist before this phase, so it was created with `utf8mb4_unicode_ci`. No existing team tables were modified.

## Schema inspection

`information_schema.TABLES` was queried for `carepoint_db`. The result contains zero tables. Therefore, MySQL table names and column types cannot yet be inspected from an existing team schema.

## CSV-to-MySQL relationship validation

The corrected CSV files were revalidated before implementation:

| Dataset | Rows | Unique primary key |
|---|---:|---:|
| `patient_master.csv` | 500 | 500 `patient_id` |
| `department_master.csv` | 7 | 7 `department_id` |
| `doctor_master.csv` | 8 | 8 `doctor_id` |
| `appointments.csv` | 995 | 995 `appointment_id` |
| `visits.csv` | 789 | 789 `visit_id` |
| `lab_orders.csv` | 796 | 796 `lab_order_id` |
| `prescriptions.csv` | 767 | 767 `prescription_id` |
| `pharmacy_dispensing.csv` | 767 | 767 `dispense_id` |
| `bills.csv` | 789 | 789 `bill_id` |
| `payments.csv` | 789 | 789 `payment_id` |
| `admissions_discharge.csv` | 71 | 71 `admission_id` |

Additional validations:

- `payments.csv` has 789 unique `transaction_reference` values.
- `payments.bill_id -> bills.bill_id`: 0 orphan rows.
- `bills.visit_id -> visits.visit_id`: 0 orphan rows.
- `appointments.patient_id -> patient_master.patient_id`: 0 orphan rows.
- `appointments.department_id -> department_master.department_id`: 0 orphan rows.
- `appointments.doctor_id -> doctor_master.doctor_id`: 0 orphan rows.
- `visits.appointment_id -> appointments.appointment_id`: 0 orphan rows.
- `lab_orders.visit_id -> visits.visit_id`: 0 orphan rows.
- `prescriptions.visit_id -> visits.visit_id`: 0 orphan rows.
- `pharmacy_dispensing.prescription_id -> prescriptions.prescription_id`: 0 orphan rows.

## Phase 2 result

Connection and CSV relationship validation succeeded. The approved `carepoint_db` database was created, warehouse tables were created, and all 11 CSV datasets were loaded.

No source CSV files or existing team database tables were modified.

## Loaded row verification

| Table | Loaded rows |
|---|---:|
| `patient_master` | 500 |
| `department_master` | 7 |
| `doctor_master` | 8 |
| `appointments` | 995 |
| `visits` | 789 |
| `lab_orders` | 796 |
| `prescriptions` | 767 |
| `pharmacy_dispensing` | 767 |
| `bills` | 789 |
| `payments` | 789 |
| `admissions_discharge` | 71 |

Referential-integrity checks after loading reported zero orphan payments and zero orphan bills.

The database schema contains 71 columns across 11 tables.

## Required next step

Phase 2 is complete. Phase 3 can now proceed with patient journey SQL implementation against the verified MySQL tables.
