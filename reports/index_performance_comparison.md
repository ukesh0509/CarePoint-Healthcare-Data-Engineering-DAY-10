# Index Performance Comparison Report

**Environment:** Python 3.13 + SQLite B-Tree simulation over Member 1 cleaned datasets (`45,497` rows) mirroring `sql/create_indexes.sql`.

| Query ID | Description | Before (ms) | After (ms) | Speedup | Plan Before | Plan After |
|---|---|---:|---:|---:|---|---|
| `Q1_Daily_Appt_Volume` | Daily appointment volume by department & status | 4.474 | 2.768 | **1.62x** | `SCAN a | SEARCH d USING AUTOMATIC PARTIAL COVERING INDEX (department_id=?) | USE TEMP B-TREE FOR GROUP BY` | `SEARCH d USING INDEX uq_department_id (department_id=?) | SEARCH a USING COVERING INDEX idx_appt_dept_status_dt (department_id=? AND status=?) | USE TEMP B-TREE FOR GROUP BY` |
| `Q2_Patient_Revisit_CPK` | Patient revisit count using canonical_patient_key | 18.416 | 0.020 | **920.8x** | `SCAN p | SEARCH v USING AUTOMATIC COVERING INDEX (patient_id=?)` | `SEARCH p USING INDEX idx_patient_canonical_key (canonical_patient_key=?) | SEARCH v USING INDEX idx_visit_patient_checkin (patient_id=?)` |
| `Q3_Pending_Lab_Orders` | Pending lab orders filtered by status and ordered_at | 15.879 | 0.733 | **21.66x** | `SCAN l | SEARCH v USING AUTOMATIC COVERING INDEX (visit_id=?)` | `SEARCH l USING INDEX idx_lab_status_ordered (lab_status=? AND ordered_at>?) | SEARCH v USING INDEX uq_visit_id (visit_id=?)` |
| `Q4_Rx_vs_Dispensing` | Prescribed vs dispensed quantity reconciliation | 22.075 | 0.987 | **22.37x** | `SCAN p | SEARCH pd USING AUTOMATIC COVERING INDEX (prescription_id=?) LEFT-JOIN | USE TEMP B-TREE FOR GROUP BY` | `SEARCH p USING INDEX idx_rx_medicine_dt (medicine_code=?) | SEARCH pd USING INDEX idx_dispense_rx_id (prescription_id=?) LEFT-JOIN | USE TEMP B-TREE FOR GROUP BY` |
| `Q5_Bill_Payment_Reconciliation` | Bill-to-payment reconciliation for unpaid/partial bills | 12.031 | 0.830 | **14.5x** | `SCAN b | SEARCH py USING AUTOMATIC PARTIAL COVERING INDEX (payment_status=? AND bill_id=?) LEFT-JOIN | USE TEMP B-TREE FOR GROUP BY` | `SEARCH b USING INDEX idx_bill_date_status (bill_date>? AND bill_date<?) | SEARCH py USING INDEX idx_payment_bill_status (bill_id=? AND payment_status=?) LEFT-JOIN | USE TEMP B-TREE FOR GROUP BY` |
| `Q6_Incremental_Watermark_Visits` | Incremental watermark extraction on Visit.updated_at | 3.139 | 1.911 | **1.64x** | `SCAN Visit | USE TEMP B-TREE FOR ORDER BY` | `SEARCH Visit USING INDEX idx_visit_updated_at (updated_at>?)` |
