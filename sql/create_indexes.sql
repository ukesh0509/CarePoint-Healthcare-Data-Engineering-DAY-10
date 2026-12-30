-- ============================================================================
-- CarePoint Healthcare Operations & Patient Journey Intelligence Platform
-- Member 2: MySQL Data Warehouse Engineer (Charan)
-- File: sql/create_indexes.sql
-- Purpose: Create secondary B-Tree & composite indexes for analytical queries,
--          patient journey joins, reconciliation, and incremental watermarks.
-- ============================================================================

USE CarePoint_Healthcare_DB;

-- Department
CREATE INDEX idx_department_type_active ON Department (department_type, active_flag);

-- Doctor
CREATE INDEX idx_doctor_primary_dept ON Doctor (primary_department_id);

-- Patient & Cross-Reference (Canonical identity & incremental watermark)
CREATE INDEX idx_patient_canonical_key ON Patient (canonical_patient_key);
CREATE INDEX idx_patient_reg_city ON Patient (registration_date, city);
CREATE INDEX idx_patient_updated_at ON Patient (updated_at);
CREATE INDEX idx_pxref_canonical_key ON Patient_Cross_Reference (canonical_patient_key);
CREATE INDEX idx_pxref_match_status ON Patient_Cross_Reference (match_status);

-- Appointment (Daily volume, conversion, doctor schedule, watermark)
CREATE INDEX idx_appt_dept_status_dt ON Appointment (department_id, status, appointment_datetime);
CREATE INDEX idx_appt_patient_dt ON Appointment (patient_id, appointment_datetime);
CREATE INDEX idx_appt_doctor_dt ON Appointment (doctor_id, appointment_datetime);
CREATE INDEX idx_appt_updated_at ON Appointment (updated_at);

-- Visit (Waiting time, consultation duration, department scorecards, watermark)
CREATE INDEX idx_visit_dept_checkin_status ON Visit (department_id, checkin_time, visit_status);
CREATE INDEX idx_visit_patient_checkin ON Visit (patient_id, checkin_time);
CREATE INDEX idx_visit_appointment_id ON Visit (appointment_id);
CREATE INDEX idx_visit_updated_at ON Visit (updated_at);

-- Lab_Order (Turnaround time, pending SLA threshold, watermark)
CREATE INDEX idx_lab_status_ordered ON Lab_Order (lab_status, ordered_at);
CREATE INDEX idx_lab_test_ordered ON Lab_Order (test_code, ordered_at);
CREATE INDEX idx_lab_visit_id ON Lab_Order (visit_id);
CREATE INDEX idx_lab_updated_at ON Lab_Order (updated_at);

-- Prescription & Pharmacy_Dispensing (Prescribed vs dispensed reconciliation)
CREATE INDEX idx_rx_visit_id ON Prescription (visit_id);
CREATE INDEX idx_rx_medicine_dt ON Prescription (medicine_code, prescribed_at);
CREATE INDEX idx_rx_updated_at ON Prescription (updated_at);

CREATE INDEX idx_dispense_rx_id ON Pharmacy_Dispensing (prescription_id);
CREATE INDEX idx_dispense_status_dt ON Pharmacy_Dispensing (dispense_status, dispensed_at);
CREATE INDEX idx_dispense_updated_at ON Pharmacy_Dispensing (updated_at);

-- Admission (Inpatient count, ALOS, pending discharge)
CREATE INDEX idx_admission_status_admitted ON Admission (discharge_status, admitted_at);
CREATE INDEX idx_admission_patient_id ON Admission (patient_id);
CREATE INDEX idx_admission_visit_id ON Admission (visit_id);
CREATE INDEX idx_admission_updated_at ON Admission (updated_at);

-- Bill & Payment (Daily revenue, bill-to-payment reconciliation)
CREATE INDEX idx_bill_date_status ON Bill (bill_date, bill_status);
CREATE INDEX idx_bill_visit_id ON Bill (visit_id);
CREATE INDEX idx_bill_updated_at ON Bill (updated_at);

CREATE INDEX idx_payment_bill_status ON Payment (bill_id, payment_status);
CREATE INDEX idx_payment_dt_status ON Payment (payment_datetime, payment_status);
CREATE INDEX idx_payment_updated_at ON Payment (updated_at);

-- ETL_Run_Control
CREATE INDEX idx_etl_source_status ON ETL_Run_Control (source_name, status, start_time);
