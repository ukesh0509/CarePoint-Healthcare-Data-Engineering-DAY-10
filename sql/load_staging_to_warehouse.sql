-- ============================================================================
-- CarePoint Healthcare Operations & Patient Journey Intelligence Platform
-- Member 2: MySQL Data Warehouse Engineer (Charan)
-- File: sql/load_staging_to_warehouse.sql
-- Purpose: Transaction-safe, idempotent staging-to-warehouse publish procedure
--          coordinated with ETL_Run_Control (Member 3 handoff).
-- ============================================================================

USE CarePoint_Healthcare_DB;

DROP PROCEDURE IF EXISTS sp_publish_batch_to_warehouse;

DELIMITER $$

CREATE PROCEDURE sp_publish_batch_to_warehouse(IN p_batch_id VARCHAR(64))
BEGIN
    DECLARE v_error_msg TEXT DEFAULT NULL;

    -- Roll back entire warehouse publish if any table/constraint fails
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;

        INSERT INTO ETL_Run_Control (
            batch_id, source_name, load_mode, start_time, end_time,
            status, rows_read, inserted, updated, rejected, error_summary
        )
        VALUES (
            p_batch_id, 'WAREHOUSE_PUBLISH', 'FULL', NOW(), NOW(),
            'FAILED', 0, 0, 0, 0, v_error_msg
        )
        ON DUPLICATE KEY UPDATE
            end_time      = NOW(),
            status        = 'FAILED',
            error_summary = v_error_msg;

        RESIGNAL;
    END;

    START TRANSACTION;

    -- 1. Department
    INSERT INTO Department (
        department_id, department_name, department_type, active_flag,
        dq_warnings, record_classification, batch_id
    )
    SELECT
        s.department_id, s.department_name, s.department_type, s.active_flag,
        NULLIF(s.dq_warnings, ''), s.record_classification, s.batch_id
    FROM stg_department_master s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        department_name       = VALUES(department_name),
        department_type       = VALUES(department_type),
        active_flag           = VALUES(active_flag),
        dq_warnings           = VALUES(dq_warnings),
        record_classification = VALUES(record_classification),
        batch_id              = VALUES(batch_id);

    -- 2. Doctor (derived dimension from staged appointments)
    INSERT INTO Doctor (
        doctor_id, doctor_name_token, primary_department_id, specialization, active_flag, batch_id
    )
    SELECT
        d.doctor_id,
        CONCAT('DR_', d.doctor_id) AS doctor_name_token,
        SUBSTRING_INDEX(
            GROUP_CONCAT(d.department_id ORDER BY d.dept_cnt DESC, d.department_id ASC),
            ',', 1
        ) AS primary_department_id,
        'MULTI_SPECIALTY' AS specialization,
        'Y' AS active_flag,
        p_batch_id AS batch_id
    FROM (
        SELECT doctor_id, department_id, COUNT(*) AS dept_cnt
        FROM stg_appointments
        WHERE batch_id = p_batch_id
        GROUP BY doctor_id, department_id
    ) d
    GROUP BY d.doctor_id
    ON DUPLICATE KEY UPDATE
        primary_department_id = VALUES(primary_department_id),
        batch_id              = VALUES(batch_id);

    -- 3. Patient
    INSERT INTO Patient (
        patient_id, source_system, canonical_patient_key, name_token, dob,
        gender_code, phone_token, city, registration_date, updated_at,
        dq_warnings, record_classification, batch_id
    )
    SELECT
        s.patient_id, s.source_system, s.canonical_patient_key, s.name_token, s.dob,
        NULLIF(s.gender_code, ''), NULLIF(s.phone_token, ''), NULLIF(s.city, ''),
        s.registration_date, s.updated_at,
        NULLIF(s.dq_warnings, ''), s.record_classification, s.batch_id
    FROM stg_patient_master s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        canonical_patient_key = VALUES(canonical_patient_key),
        name_token            = VALUES(name_token),
        dob                   = VALUES(dob),
        gender_code           = VALUES(gender_code),
        phone_token           = VALUES(phone_token),
        city                  = VALUES(city),
        updated_at            = VALUES(updated_at),
        dq_warnings           = VALUES(dq_warnings),
        record_classification = VALUES(record_classification),
        batch_id              = VALUES(batch_id);

    -- 3b. Patient_Cross_Reference
    INSERT INTO Patient_Cross_Reference (
        source_system, source_patient_id, canonical_patient_key, match_status,
        match_rule, confidence_level, exception_reason, name_token, dob,
        gender_code, phone_token, batch_id, processing_timestamp
    )
    SELECT
        s.source_system, s.source_patient_id, NULLIF(s.canonical_patient_key, ''),
        s.match_status, s.match_rule, s.confidence_level, NULLIF(s.exception_reason, ''),
        NULLIF(s.name_token, ''), s.dob, NULLIF(s.gender_code, ''), NULLIF(s.phone_token, ''),
        s.batch_id, s.processing_timestamp
    FROM stg_patient_cross_reference s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        canonical_patient_key = VALUES(canonical_patient_key),
        match_status          = VALUES(match_status),
        match_rule            = VALUES(match_rule),
        confidence_level      = VALUES(confidence_level),
        exception_reason      = VALUES(exception_reason),
        batch_id              = VALUES(batch_id),
        processing_timestamp  = VALUES(processing_timestamp);

    -- 4. Appointment
    INSERT INTO Appointment (
        appointment_id, patient_id, department_id, doctor_id,
        appointment_datetime, status, source_system, updated_at,
        dq_warnings, record_classification, batch_id
    )
    SELECT
        s.appointment_id, s.patient_id, s.department_id, s.doctor_id,
        s.appointment_datetime, s.status, s.source_system, s.updated_at,
        NULLIF(s.dq_warnings, ''), s.record_classification, s.batch_id
    FROM stg_appointments s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        patient_id            = VALUES(patient_id),
        department_id         = VALUES(department_id),
        doctor_id             = VALUES(doctor_id),
        appointment_datetime  = VALUES(appointment_datetime),
        status                = VALUES(status),
        updated_at            = VALUES(updated_at),
        dq_warnings           = VALUES(dq_warnings),
        record_classification = VALUES(record_classification),
        batch_id              = VALUES(batch_id);

    -- 5. Visit
    INSERT INTO Visit (
        visit_id, appointment_id, patient_id, department_id,
        checkin_time, consultation_start, consultation_end, visit_status,
        source_system, updated_at, dq_warnings, record_classification, batch_id
    )
    SELECT
        s.visit_id, NULLIF(s.appointment_id, ''), s.patient_id, s.department_id,
        s.checkin_time, s.consultation_start, s.consultation_end, s.visit_status,
        s.source_system, s.updated_at, NULLIF(s.dq_warnings, ''),
        s.record_classification, s.batch_id
    FROM stg_visits s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        appointment_id        = VALUES(appointment_id),
        patient_id            = VALUES(patient_id),
        department_id         = VALUES(department_id),
        checkin_time          = VALUES(checkin_time),
        consultation_start    = VALUES(consultation_start),
        consultation_end      = VALUES(consultation_end),
        visit_status          = VALUES(visit_status),
        updated_at            = VALUES(updated_at),
        dq_warnings           = VALUES(dq_warnings),
        record_classification = VALUES(record_classification),
        batch_id              = VALUES(batch_id);

    -- 6. Lab_Order
    INSERT INTO Lab_Order (
        lab_order_id, visit_id, test_code, ordered_at,
        sample_collected_at, result_ready_at, lab_status, updated_at,
        dq_warnings, record_classification, batch_id
    )
    SELECT
        s.lab_order_id, s.visit_id, s.test_code, s.ordered_at,
        s.sample_collected_at, s.result_ready_at, s.lab_status, s.updated_at,
        NULLIF(s.dq_warnings, ''), s.record_classification, s.batch_id
    FROM stg_lab_orders s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        sample_collected_at   = VALUES(sample_collected_at),
        result_ready_at       = VALUES(result_ready_at),
        lab_status            = VALUES(lab_status),
        updated_at            = VALUES(updated_at),
        dq_warnings           = VALUES(dq_warnings),
        record_classification = VALUES(record_classification),
        batch_id              = VALUES(batch_id);

    -- 7. Prescription
    INSERT INTO Prescription (
        prescription_id, visit_id, medicine_code, prescribed_quantity,
        prescribed_at, prescription_status, updated_at,
        dq_warnings, record_classification, batch_id
    )
    SELECT
        s.prescription_id, s.visit_id, s.medicine_code, s.prescribed_quantity,
        s.prescribed_at, s.prescription_status, s.updated_at,
        NULLIF(s.dq_warnings, ''), s.record_classification, s.batch_id
    FROM stg_prescriptions s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        prescribed_quantity   = VALUES(prescribed_quantity),
        prescription_status   = VALUES(prescription_status),
        updated_at            = VALUES(updated_at),
        dq_warnings           = VALUES(dq_warnings),
        record_classification = VALUES(record_classification),
        batch_id              = VALUES(batch_id);

    -- 8. Pharmacy_Dispensing
    INSERT INTO Pharmacy_Dispensing (
        dispense_id, prescription_id, medicine_code, dispensed_quantity,
        dispensed_at, dispense_status, updated_at,
        dq_warnings, record_classification, batch_id
    )
    SELECT
        s.dispense_id, s.prescription_id, s.medicine_code, s.dispensed_quantity,
        s.dispensed_at, s.dispense_status, s.updated_at,
        NULLIF(s.dq_warnings, ''), s.record_classification, s.batch_id
    FROM stg_pharmacy_dispensing s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        dispensed_quantity    = VALUES(dispensed_quantity),
        dispense_status       = VALUES(dispense_status),
        updated_at            = VALUES(updated_at),
        dq_warnings           = VALUES(dq_warnings),
        record_classification = VALUES(record_classification),
        batch_id              = VALUES(batch_id);

    -- 9. Admission
    INSERT INTO Admission (
        admission_id, patient_id, visit_id, ward_id,
        admitted_at, discharged_at, discharge_status, updated_at,
        dq_warnings, record_classification, batch_id
    )
    SELECT
        s.admission_id, s.patient_id, s.visit_id, s.ward_id,
        s.admitted_at, s.discharged_at, s.discharge_status, s.updated_at,
        NULLIF(s.dq_warnings, ''), s.record_classification, s.batch_id
    FROM stg_admissions_discharge s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        discharged_at         = VALUES(discharged_at),
        discharge_status      = VALUES(discharge_status),
        updated_at            = VALUES(updated_at),
        dq_warnings           = VALUES(dq_warnings),
        record_classification = VALUES(record_classification),
        batch_id              = VALUES(batch_id);

    -- 10. Bill
    INSERT INTO Bill (
        bill_id, visit_id, bill_date, consultation_charge, lab_charge,
        pharmacy_charge, discount, net_amount, bill_status, updated_at,
        dq_warnings, record_classification, batch_id
    )
    SELECT
        s.bill_id, s.visit_id, s.bill_date, s.consultation_charge, s.lab_charge,
        s.pharmacy_charge, s.discount, s.net_amount, s.bill_status, s.updated_at,
        NULLIF(s.dq_warnings, ''), s.record_classification, s.batch_id
    FROM stg_bills s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        consultation_charge   = VALUES(consultation_charge),
        lab_charge            = VALUES(lab_charge),
        pharmacy_charge       = VALUES(pharmacy_charge),
        discount              = VALUES(discount),
        net_amount            = VALUES(net_amount),
        bill_status           = VALUES(bill_status),
        updated_at            = VALUES(updated_at),
        dq_warnings           = VALUES(dq_warnings),
        record_classification = VALUES(record_classification),
        batch_id              = VALUES(batch_id);

    -- 11. Payment
    INSERT INTO Payment (
        payment_id, bill_id, payment_datetime, amount, payment_mode,
        payment_status, transaction_reference, updated_at,
        dq_warnings, record_classification, batch_id
    )
    SELECT
        s.payment_id, s.bill_id, s.payment_datetime, s.amount, s.payment_mode,
        s.payment_status, s.transaction_reference, s.updated_at,
        NULLIF(s.dq_warnings, ''), s.record_classification, s.batch_id
    FROM stg_payments s
    WHERE s.batch_id = p_batch_id
    ON DUPLICATE KEY UPDATE
        amount                = VALUES(amount),
        payment_mode          = VALUES(payment_mode),
        payment_status        = VALUES(payment_status),
        updated_at            = VALUES(updated_at),
        dq_warnings           = VALUES(dq_warnings),
        record_classification = VALUES(record_classification),
        batch_id              = VALUES(batch_id);

    -- Log successful atomic publish
    INSERT INTO ETL_Run_Control (
        batch_id, source_name, load_mode, start_time, end_time,
        status, rows_read, inserted, updated, rejected, error_summary
    )
    VALUES (
        p_batch_id, 'WAREHOUSE_PUBLISH', 'FULL', NOW(), NOW(),
        'SUCCESS', 0, 0, 0, 0, NULL
    )
    ON DUPLICATE KEY UPDATE
        end_time      = NOW(),
        status        = 'SUCCESS',
        error_summary = NULL;

    COMMIT;
END$$

DELIMITER ;
