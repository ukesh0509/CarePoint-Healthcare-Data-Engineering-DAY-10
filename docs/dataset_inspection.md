# CarePoint Dataset Inspection Report

## Inspection scope

This report covers the 11 operational CSV datasets in `Data/` plus the supplied `data_dictionary.csv`. The original files were read without modification.

Inspection date: 2026-12-31

## Executive findings

- All 11 operational datasets have 0 missing cells and 0 fully duplicated rows.
- Every foreign-key relationship in the supplied clean pack resolves to an existing parent record.
- No relationship is missing, but the supplied billing and payment files are not load-safe:
  - `bills.csv`: `bill_id` is `B000001` on all 789 rows.
  - `payments.csv`: `payment_id` is `PM000001` on all 789 rows.
  - `payments.csv`: `transaction_reference` is `TXN00000001` on all 789 rows.
- Because of the billing/payment identifier defects, primary-key uniqueness and the `bills.bill_id -> payments.bill_id` relationship cannot be represented safely. The database load and payment reconciliation must be blocked until corrected source data or an approved alternate natural key is provided.
- The README's statement that the data is clean is not fully accurate for the current billing/payment files.

## Dataset summary

| Dataset | Rows | Columns | Primary key | Primary-key uniqueness | Missing cells |
|---|---:|---:|---|---|---:|
| `patient_master.csv` | 500 | 8 | `patient_id` | 500/500 | 0 |
| `department_master.csv` | 7 | 4 | `department_id` | 7/7 | 0 |
| `doctor_master.csv` | 8 | 3 | `doctor_id` | 8/8 | 0 |
| `appointments.csv` | 995 | 6 | `appointment_id` | 995/995 | 0 |
| `visits.csv` | 789 | 8 | `visit_id` | 789/789 | 0 |
| `lab_orders.csv` | 796 | 7 | `lab_order_id` | 796/796 | 0 |
| `prescriptions.csv` | 767 | 6 | `prescription_id` | 767/767 | 0 |
| `pharmacy_dispensing.csv` | 767 | 6 | `dispense_id` | 767/767 | 0 |
| `bills.csv` | 789 | 9 | `bill_id` | 1/789 | 0 |
| `payments.csv` | 789 | 7 | `payment_id` | 1/789 | 0 |
| `admissions_discharge.csv` | 71 | 7 | `admission_id` | 71/71 | 0 |

## Column and type inventory

### `patient_master.csv`

Columns: `patient_id` (string), `name_token` (string), `dob` (string/date), `gender_code` (string), `phone_token` (string), `city` (string), `registration_date` (string/date), `updated_at` (string/timestamp).

Primary key: `patient_id`.

Foreign keys: none.

Missing values: none.

### `department_master.csv`

Columns: `department_id` (integer), `department_name` (string), `department_type` (string), `active_flag` (integer).

Primary key: `department_id`.

Foreign keys: none.

Missing values: none.

### `doctor_master.csv`

Columns: `doctor_id` (integer), `doctor_code` (string), `department_id` (integer).

Primary key: `doctor_id`.

Foreign key: `department_id -> department_master.department_id`.

Missing values: none.

### `appointments.csv`

Columns: `appointment_id` (string), `patient_id` (string), `department_id` (integer), `doctor_id` (integer), `appointment_datetime` (string/timestamp), `status` (string).

Primary key: `appointment_id`.

Foreign keys: `patient_id -> patient_master.patient_id`, `department_id -> department_master.department_id`, `doctor_id -> doctor_master.doctor_id`.

Missing values: none.

Status distribution: Completed 789, Cancelled 109, No-Show 97.

Date range: 2026-01-01 08:15:00 to 2026-12-26 15:45:00.

### `visits.csv`

Columns: `visit_id` (string), `appointment_id` (string), `patient_id` (string), `department_id` (integer), `checkin_time` (string/timestamp), `consultation_start` (string/timestamp), `consultation_end` (string/timestamp), `visit_status` (string).

Primary key: `visit_id`.

Foreign keys: `appointment_id -> appointments.appointment_id`, `patient_id -> patient_master.patient_id`, `department_id -> department_master.department_id`.

Missing values: none.

Status distribution: Completed 789.

Date range for `checkin_time`: 2026-01-01 08:29:00 to 2026-12-26 15:37:00.

### `lab_orders.csv`

Columns: `lab_order_id` (string), `visit_id` (string), `test_code` (string), `ordered_at` (string/timestamp), `sample_collected_at` (string/timestamp), `result_ready_at` (string/timestamp), `lab_status` (string).

Primary key: `lab_order_id`.

Foreign key: `visit_id -> visits.visit_id`.

Missing values: none.

Status distribution: Completed 796.

Date range for `ordered_at`: 2026-01-01 09:07:00 to 2026-12-26 16:21:00.

### `prescriptions.csv`

Columns: `prescription_id` (string), `visit_id` (string), `medicine_code` (string), `prescribed_quantity` (integer), `prescribed_at` (string/timestamp), `prescription_status` (string).

Primary key: `prescription_id`.

Foreign key: `visit_id -> visits.visit_id`.

Missing values: none.

Status distribution: Active 767.

Date range: 2026-01-02 15:52:00 to 2026-12-26 16:11:00.

### `pharmacy_dispensing.csv`

Columns: `dispense_id` (string), `prescription_id` (string), `medicine_code` (string), `dispensed_quantity` (integer), `dispensed_at` (string/timestamp), `dispense_status` (string).

Primary key: `dispense_id`.

Foreign key: `prescription_id -> prescriptions.prescription_id`.

Missing values: none.

Status distribution: Dispensed 767.

Date range: 2026-01-02 17:49:00 to 2026-12-26 17:47:00.

### `bills.csv`

Columns: `bill_id` (string), `visit_id` (string), `bill_date` (string/date), `consultation_charge` (decimal), `lab_charge` (decimal), `pharmacy_charge` (decimal), `discount` (decimal), `net_amount` (decimal), `bill_status` (string).

Primary key expected: `bill_id`.

Foreign key: `visit_id -> visits.visit_id`.

Missing values: none.

Blocking issue: all 789 rows contain `B000001`; therefore only 1 distinct bill ID exists.

Status distribution: Paid 789.

Date range: 2026-01-01 to 2026-12-26.

### `payments.csv`

Columns: `payment_id` (string), `bill_id` (string), `payment_datetime` (string/timestamp), `amount` (decimal), `payment_mode` (string), `payment_status` (string), `transaction_reference` (string).

Primary key expected: `payment_id`.

Foreign key: `bill_id -> bills.bill_id`.

Missing values: none.

Blocking issue: all 789 rows contain `PM000001`; all 789 transaction references contain `TXN00000001`.

Status distribution: Success 789.

Date range: 2026-01-01 10:07:00 to 2026-12-26 17:21:00.

### `admissions_discharge.csv`

Columns: `admission_id` (string), `patient_id` (string), `visit_id` (string), `ward_id` (string), `admitted_at` (string/timestamp), `discharged_at` (string/timestamp), `discharge_status` (string).

Primary key: `admission_id`.

Foreign keys: `patient_id -> patient_master.patient_id`, `visit_id -> visits.visit_id`.

Missing values: none.

Status distribution: Discharged 71.

Date range for `admitted_at`: 2026-01-13 12:55:00 to 2026-12-25 18:21:00.

## Foreign-key validation

All supplied child foreign keys resolve to an existing parent:

| Relationship | Orphan rows |
|---|---:|
| `appointments.patient_id -> patient_master.patient_id` | 0 |
| `appointments.department_id -> department_master.department_id` | 0 |
| `appointments.doctor_id -> doctor_master.doctor_id` | 0 |
| `doctor_master.department_id -> department_master.department_id` | 0 |
| `visits.appointment_id -> appointments.appointment_id` | 0 |
| `visits.patient_id -> patient_master.patient_id` | 0 |
| `visits.department_id -> department_master.department_id` | 0 |
| `lab_orders.visit_id -> visits.visit_id` | 0 |
| `prescriptions.visit_id -> visits.visit_id` | 0 |
| `pharmacy_dispensing.prescription_id -> prescriptions.prescription_id` | 0 |
| `bills.visit_id -> visits.visit_id` | 0 |
| `payments.bill_id -> bills.bill_id` | 0 |
| `admissions_discharge.patient_id -> patient_master.patient_id` | 0 |
| `admissions_discharge.visit_id -> visits.visit_id` | 0 |

## Dataset relationships

- `patient_master.patient_id` -> `appointments.patient_id`, `visits.patient_id`, `admissions_discharge.patient_id`
- `department_master.department_id` -> `appointments.department_id`, `visits.department_id`, `doctor_master.department_id`
- `doctor_master.doctor_id` -> `appointments.doctor_id`
- `appointments.appointment_id` -> `visits.appointment_id`
- `visits.visit_id` -> `lab_orders.visit_id`, `prescriptions.visit_id`, `bills.visit_id`, `admissions_discharge.visit_id`
- `prescriptions.prescription_id` -> `pharmacy_dispensing.prescription_id`
- `bills.bill_id` -> `payments.bill_id`

## Analytical observations

- 995 appointments and 789 visits indicate 206 appointments without visits.
- All 789 visits link to completed appointments.
- 796 laboratory orders, 767 prescriptions, 767 dispensing records, 789 bills, 789 successful payments, and 71 admissions are present.
- The sum of successful payment amounts is 2,411,880.00, matching the aggregate `bills.net_amount` total in the supplied file.
- Payment reconciliation cannot use `payment_id` or `transaction_reference` as unique identifiers in the current files because each has only one distinct value.

## Required action before Phase 2

The team must provide corrected `bills.csv` and `payments.csv` with unique `bill_id`, `payment_id`, and `transaction_reference` values, or explicitly approve an alternate one-to-one natural key and provide it as a documented data contract. No MySQL loading or reconciliation implementation should proceed against the current identifiers.

## Data dictionary

`data_dictionary.csv` contains one row per supplied column and identifies the pandas type and a generic operational description. It does not provide authoritative primary-key, foreign-key, or business-rule details; the relationships above were verified directly from the CSV values.
