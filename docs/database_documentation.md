# CAREPOINT Database Documentation

## Database

Database name: `carepoint_db`

The schema contains 11 warehouse tables and was created from `sql/schema.sql`. Types and relationships below reflect the actual MySQL schema.

## Table summary

| Table | Purpose | Primary key |
|---|---|---|
| `patient_master` | Patient demographic/operational fields | `patient_id` |
| `department_master` | Hospital departments | `department_id` |
| `doctor_master` | Doctor reference data | `doctor_id` |
| `appointments` | Appointment bookings | `appointment_id` |
| `visits` | Patient visits and consultation timestamps | `visit_id` |
| `lab_orders` | Laboratory orders and results | `lab_order_id` |
| `prescriptions` | Prescribed medicines and quantities | `prescription_id` |
| `pharmacy_dispensing` | Actual dispensing records | `dispense_id` |
| `bills` | Bill charges and net amounts | `bill_id` |
| `payments` | Payment transactions | `payment_id` |
| `admissions_discharge` | Admission and discharge records | `admission_id` |

## Relationships

- `department_master.department_id -> doctor_master.department_id`
- `patient_master.patient_id -> appointments.patient_id`
- `department_master.department_id -> appointments.department_id`
- `doctor_master.doctor_id -> appointments.doctor_id`
- `appointments.appointment_id -> visits.appointment_id`
- `patient_master.patient_id -> visits.patient_id`
- `department_master.department_id -> visits.department_id`
- `visits.visit_id -> lab_orders.visit_id`
- `visits.visit_id -> prescriptions.visit_id`
- `prescriptions.prescription_id -> pharmacy_dispensing.prescription_id`
- `visits.visit_id -> bills.visit_id`
- `bills.bill_id -> payments.bill_id`
- `patient_master.patient_id -> admissions_discharge.patient_id`
- `visits.visit_id -> admissions_discharge.visit_id`

## Table details

### `patient_master`

Primary key: `patient_id`

Important columns: `name_token`, `dob`, `gender_code`, `phone_token`, `city`, `registration_date`, `updated_at`.

Patient names and contact fields are omitted from dashboard presentation.

### `department_master`

Primary key: `department_id`

Important columns: `department_name`, `department_type`, `active_flag`.

### `doctor_master`

Primary key: `doctor_id`

Foreign key: `department_id -> department_master.department_id`.

Important columns: `doctor_code`.

### `appointments`

Primary key: `appointment_id`

Foreign keys: `patient_id`, `department_id`, `doctor_id`.

Important columns: `appointment_datetime`, `status`.

### `visits`

Primary key: `visit_id`

Foreign keys: `appointment_id`, `patient_id`, `department_id`.

Important columns: `checkin_time`, `consultation_start`, `consultation_end`, `visit_status`.

### `lab_orders`

Primary key: `lab_order_id`

Foreign key: `visit_id -> visits.visit_id`.

Important columns: `test_code`, `ordered_at`, `sample_collected_at`, `result_ready_at`, `lab_status`.

### `prescriptions`

Primary key: `prescription_id`

Foreign key: `visit_id -> visits.visit_id`.

Important columns: `medicine_code`, `prescribed_quantity`, `prescribed_at`, `prescription_status`.

### `pharmacy_dispensing`

Primary key: `dispense_id`

Foreign key: `prescription_id -> prescriptions.prescription_id`.

Important columns: `medicine_code`, `dispensed_quantity`, `dispensed_at`, `dispense_status`.

### `bills`

Primary key: `bill_id`

Foreign key: `visit_id -> visits.visit_id`.

Important columns: `bill_date`, charge columns, `discount`, `net_amount`, `bill_status`.

### `payments`

Primary key: `payment_id`

Foreign key: `bill_id -> bills.bill_id`.

Important columns: `payment_datetime`, `amount`, `payment_mode`, `payment_status`, `transaction_reference`.

`transaction_reference` is unique.

### `admissions_discharge`

Primary key: `admission_id`

Foreign keys: `patient_id -> patient_master.patient_id`, `visit_id -> visits.visit_id`.

Important columns: `ward_id`, `admitted_at`, `discharged_at`, `discharge_status`.

## Integrity controls

Primary-key constraints prevent duplicate table identifiers. Foreign-key constraints enforce valid relationships. Transaction references are unique. Billing and payment reconciliation aggregates successful payments before joining to bills.
