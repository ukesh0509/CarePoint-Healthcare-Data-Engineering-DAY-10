-- ============================================================================
-- CarePoint Healthcare Operations & Patient Journey Intelligence Platform
-- Member 2: MySQL Data Warehouse Engineer (Charan)
-- File: sql/create_constraints.sql
-- Purpose: Apply UNIQUE constraints, FOREIGN KEY constraints, and CHECK
--          constraints across all 11 business tables and ETL_Run_Control.
-- ============================================================================

USE CarePoint_Healthcare_DB;

-- ----------------------------------------------------------------------------
-- 1. UNIQUE CONSTRAINTS (Business / Natural Keys)
-- ----------------------------------------------------------------------------
ALTER TABLE Department
    ADD CONSTRAINT uq_department_id UNIQUE (department_id);

ALTER TABLE Doctor
    ADD CONSTRAINT uq_doctor_id UNIQUE (doctor_id);

ALTER TABLE Patient
    ADD CONSTRAINT uq_patient_id UNIQUE (patient_id),
    ADD CONSTRAINT uq_patient_source_id UNIQUE (source_system, patient_id);

ALTER TABLE Patient_Cross_Reference
    ADD CONSTRAINT uq_pxref_source_patient UNIQUE (source_system, source_patient_id);

ALTER TABLE Appointment
    ADD CONSTRAINT uq_appointment_id UNIQUE (appointment_id);

ALTER TABLE Visit
    ADD CONSTRAINT uq_visit_id UNIQUE (visit_id);

ALTER TABLE Lab_Order
    ADD CONSTRAINT uq_lab_order_id UNIQUE (lab_order_id);

ALTER TABLE Prescription
    ADD CONSTRAINT uq_prescription_id UNIQUE (prescription_id);

ALTER TABLE Pharmacy_Dispensing
    ADD CONSTRAINT uq_dispense_id UNIQUE (dispense_id);

ALTER TABLE Admission
    ADD CONSTRAINT uq_admission_id UNIQUE (admission_id);

ALTER TABLE Bill
    ADD CONSTRAINT uq_bill_id UNIQUE (bill_id);

ALTER TABLE Payment
    ADD CONSTRAINT uq_payment_id UNIQUE (payment_id),
    ADD CONSTRAINT uq_payment_txn_ref UNIQUE (transaction_reference);

ALTER TABLE ETL_Run_Control
    ADD CONSTRAINT uq_etl_batch_source UNIQUE (batch_id, source_name);

-- ----------------------------------------------------------------------------
-- 2. FOREIGN KEY CONSTRAINTS (Referential Integrity)
-- ----------------------------------------------------------------------------
ALTER TABLE Doctor
    ADD CONSTRAINT fk_doctor_primary_dept
        FOREIGN KEY (primary_department_id) REFERENCES Department(department_id)
        ON UPDATE CASCADE ON DELETE SET NULL;

ALTER TABLE Appointment
    ADD CONSTRAINT fk_appointment_patient
        FOREIGN KEY (patient_id) REFERENCES Patient(patient_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    ADD CONSTRAINT fk_appointment_department
        FOREIGN KEY (department_id) REFERENCES Department(department_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    ADD CONSTRAINT fk_appointment_doctor
        FOREIGN KEY (doctor_id) REFERENCES Doctor(doctor_id)
        ON UPDATE CASCADE ON DELETE RESTRICT;

ALTER TABLE Visit
    ADD CONSTRAINT fk_visit_appointment
        FOREIGN KEY (appointment_id) REFERENCES Appointment(appointment_id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    ADD CONSTRAINT fk_visit_patient
        FOREIGN KEY (patient_id) REFERENCES Patient(patient_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    ADD CONSTRAINT fk_visit_department
        FOREIGN KEY (department_id) REFERENCES Department(department_id)
        ON UPDATE CASCADE ON DELETE RESTRICT;

ALTER TABLE Lab_Order
    ADD CONSTRAINT fk_lab_order_visit
        FOREIGN KEY (visit_id) REFERENCES Visit(visit_id)
        ON UPDATE CASCADE ON DELETE RESTRICT;

ALTER TABLE Prescription
    ADD CONSTRAINT fk_prescription_visit
        FOREIGN KEY (visit_id) REFERENCES Visit(visit_id)
        ON UPDATE CASCADE ON DELETE RESTRICT;

ALTER TABLE Pharmacy_Dispensing
    ADD CONSTRAINT fk_dispensing_prescription
        FOREIGN KEY (prescription_id) REFERENCES Prescription(prescription_id)
        ON UPDATE CASCADE ON DELETE RESTRICT;

ALTER TABLE Admission
    ADD CONSTRAINT fk_admission_patient
        FOREIGN KEY (patient_id) REFERENCES Patient(patient_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    ADD CONSTRAINT fk_admission_visit
        FOREIGN KEY (visit_id) REFERENCES Visit(visit_id)
        ON UPDATE CASCADE ON DELETE RESTRICT;

ALTER TABLE Bill
    ADD CONSTRAINT fk_bill_visit
        FOREIGN KEY (visit_id) REFERENCES Visit(visit_id)
        ON UPDATE CASCADE ON DELETE RESTRICT;

ALTER TABLE Payment
    ADD CONSTRAINT fk_payment_bill
        FOREIGN KEY (bill_id) REFERENCES Bill(bill_id)
        ON UPDATE CASCADE ON DELETE RESTRICT;

-- ----------------------------------------------------------------------------
-- 3. CHECK CONSTRAINTS (MySQL 8.0.16+ Domain & Chronology Rules)
-- ----------------------------------------------------------------------------
ALTER TABLE Department
    ADD CONSTRAINT chk_department_active CHECK (active_flag IN ('Y', 'N'));

ALTER TABLE Doctor
    ADD CONSTRAINT chk_doctor_active CHECK (active_flag IN ('Y', 'N'));

ALTER TABLE Patient
    ADD CONSTRAINT chk_patient_gender CHECK (gender_code IS NULL OR gender_code IN ('M', 'F', 'O', 'U'));

ALTER TABLE Appointment
    ADD CONSTRAINT chk_appointment_status CHECK (status IN ('SCHEDULED', 'COMPLETED', 'CANCELLED', 'NO_SHOW'));

ALTER TABLE Visit
    ADD CONSTRAINT chk_visit_status CHECK (visit_status IN ('OPEN', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')),
    ADD CONSTRAINT chk_visit_consult_start CHECK (consultation_start IS NULL OR consultation_start >= checkin_time),
    ADD CONSTRAINT chk_visit_consult_end CHECK (consultation_end IS NULL OR consultation_start IS NULL OR consultation_end >= consultation_start);

ALTER TABLE Lab_Order
    ADD CONSTRAINT chk_lab_status CHECK (lab_status IN ('PENDING', 'SAMPLE_COLLECTED', 'COMPLETED')),
    ADD CONSTRAINT chk_lab_sample_time CHECK (sample_collected_at IS NULL OR sample_collected_at >= ordered_at),
    ADD CONSTRAINT chk_lab_result_time CHECK (result_ready_at IS NULL OR sample_collected_at IS NULL OR result_ready_at >= sample_collected_at);

ALTER TABLE Prescription
    ADD CONSTRAINT chk_prescription_qty CHECK (prescribed_quantity > 0),
    ADD CONSTRAINT chk_prescription_status CHECK (prescription_status IN ('ACTIVE', 'PARTIALLY_DISPENSED', 'DISPENSED', 'CANCELLED'));

ALTER TABLE Pharmacy_Dispensing
    ADD CONSTRAINT chk_dispense_qty CHECK (dispensed_quantity > 0),
    ADD CONSTRAINT chk_dispense_status CHECK (dispense_status IN ('DISPENSED', 'PARTIAL'));

ALTER TABLE Admission
    ADD CONSTRAINT chk_admission_status CHECK (discharge_status IN ('ADMITTED', 'DISCHARGED', 'TRANSFERRED', 'AMA')),
    ADD CONSTRAINT chk_admission_dates CHECK (discharged_at IS NULL OR discharged_at >= admitted_at);

ALTER TABLE Bill
    ADD CONSTRAINT chk_bill_charges CHECK (
        consultation_charge >= 0
        AND lab_charge >= 0
        AND pharmacy_charge >= 0
        AND discount >= 0
        AND net_amount >= 0
    ),
    ADD CONSTRAINT chk_bill_status CHECK (bill_status IN ('ISSUED', 'PARTIALLY_PAID', 'PAID', 'REVISED', 'CANCELLED'));

ALTER TABLE Payment
    ADD CONSTRAINT chk_payment_amount CHECK (amount > 0),
    ADD CONSTRAINT chk_payment_mode CHECK (payment_mode IN ('CASH', 'CARD', 'UPI', 'NET_BANKING', 'INSURANCE')),
    ADD CONSTRAINT chk_payment_status CHECK (payment_status IN ('SUCCESS', 'FAILED'));

ALTER TABLE ETL_Run_Control
    ADD CONSTRAINT chk_etl_load_mode CHECK (load_mode IN ('FULL', 'INCREMENTAL')),
    ADD CONSTRAINT chk_etl_status CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED', 'BLOCKED'));
