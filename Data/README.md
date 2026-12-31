# CarePoint Clean Synthetic Healthcare Dataset

This dataset is synthetic and contains no real patient information. It is designed for the Member 4 analytics and dashboard tasks.

## Contents
- `patient_master.csv`: 500 rows
- `department_master.csv`: 7 rows
- `doctor_master.csv`: 8 rows
- `appointments.csv`: 995 rows
- `visits.csv`: 789 rows
- `lab_orders.csv`: 796 rows
- `prescriptions.csv`: 767 rows
- `pharmacy_dispensing.csv`: 767 rows
- `bills.csv`: 789 rows
- `payments.csv`: 789 rows
- `admissions_discharge.csv`: 71 rows

## Data characteristics
- Patient IDs and all foreign-key references are consistent.
- Dates use ISO formats (`YYYY-MM-DD` or `YYYY-MM-DD HH:MM:SS`).
- Status values are standardised.
- Visits link to completed appointments.
- Lab orders link to visits.
- Prescriptions link to visits and dispensing records.
- Bills link to visits; successful payments reconcile exactly to bill net amounts.
- Admissions link to patients and visits; discharge follows admission.
- This is a clean analytics-ready dataset, not a raw incident-testing dataset.

## Important
The project brief asks the team to create and clean source files containing deliberate data-quality issues. These files are already cleaned for dashboard development. Keep the original/raw datasets and the cleaning/quarantine evidence from Members 1–3 separately. Do not present this clean pack as proof of the cleaning process.

## Suggested use for Member 4
Use these files to populate or test the integrated MySQL warehouse, then write the 12 SQL analytics queries and connect the queries to Streamlit.

## Main relationships
- `patient_master.patient_id` -> `appointments.patient_id`, `visits.patient_id`, `admissions_discharge.patient_id`
- `department_master.department_id` -> `appointments.department_id`, `visits.department_id`, `doctor_master.department_id`
- `appointments.appointment_id` -> `visits.appointment_id`
- `visits.visit_id` -> `lab_orders.visit_id`, `prescriptions.visit_id`, `bills.visit_id`, `admissions_discharge.visit_id`
- `prescriptions.prescription_id` -> `pharmacy_dispensing.prescription_id`
- `bills.bill_id` -> `payments.bill_id`
