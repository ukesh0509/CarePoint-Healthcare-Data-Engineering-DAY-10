-- ============================================================================
-- CarePoint Healthcare Operations & Patient Journey Intelligence Platform
-- Member 2: MySQL Data Warehouse Engineer (Charan)
-- File: sql/create_tables.sql
-- Purpose: Create the 11 core business warehouse tables, Patient_Cross_Reference,
--          and ETL_Run_Control in CarePoint_Healthcare_DB.
-- Notes:
--   * Surrogate primary keys (*_sk) are used on all business tables.
--   * Natural/source identifiers and source_system are preserved for lineage.
--   * Foreign keys, unique constraints, and secondary indexes are applied in
--     sql/create_constraints.sql and sql/create_indexes.sql.
-- ============================================================================

USE CarePoint_Healthcare_DB;

-- 1. Department (Grain: 1 row per hospital department)
CREATE TABLE IF NOT EXISTS Department (
    department_sk          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    department_id          VARCHAR(20)     NOT NULL,
    department_name        VARCHAR(120)    NOT NULL,
    department_type        VARCHAR(30)     NOT NULL,
    active_flag            CHAR(1)         NOT NULL DEFAULT 'Y',
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL DEFAULT 'ACCEPTED',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (department_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Doctor (Grain: 1 row per synthetic doctor identifier)
CREATE TABLE IF NOT EXISTS Doctor (
    doctor_sk              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    doctor_id              VARCHAR(20)     NOT NULL,
    doctor_name_token      VARCHAR(40)     NOT NULL,
    primary_department_id  VARCHAR(20)     NULL,
    specialization         VARCHAR(60)     NULL,
    active_flag            CHAR(1)         NOT NULL DEFAULT 'Y',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (doctor_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Patient (Grain: 1 row per cleaned source patient registration)
CREATE TABLE IF NOT EXISTS Patient (
    patient_sk             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    patient_id             VARCHAR(20)     NOT NULL,
    source_system          VARCHAR(20)     NOT NULL,
    canonical_patient_key  VARCHAR(20)     NOT NULL,
    name_token             VARCHAR(40)     NOT NULL,
    dob                    DATE            NULL,
    gender_code            CHAR(1)         NULL,
    phone_token            VARCHAR(40)     NULL,
    city                   VARCHAR(60)     NULL,
    registration_date      DATE            NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL DEFAULT 'ACCEPTED',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (patient_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Supporting Identity Cross-Reference (Grain: 1 row per source_system + source_patient_id)
CREATE TABLE IF NOT EXISTS Patient_Cross_Reference (
    xref_sk                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    source_system          VARCHAR(20)     NOT NULL,
    source_patient_id      VARCHAR(20)     NOT NULL,
    canonical_patient_key  VARCHAR(20)     NULL,
    match_status           VARCHAR(30)     NOT NULL,
    match_rule             VARCHAR(60)     NOT NULL,
    confidence_level       VARCHAR(30)     NOT NULL,
    exception_reason       VARCHAR(255)    NULL,
    name_token             VARCHAR(40)     NULL,
    dob                    DATE            NULL,
    gender_code            CHAR(1)         NULL,
    phone_token            VARCHAR(40)     NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    processing_timestamp   DATETIME        NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (xref_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Appointment (Grain: 1 row per scheduled appointment booking)
CREATE TABLE IF NOT EXISTS Appointment (
    appointment_sk         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    appointment_id         VARCHAR(20)     NOT NULL,
    patient_id             VARCHAR(20)     NOT NULL,
    department_id          VARCHAR(20)     NOT NULL,
    doctor_id              VARCHAR(20)     NOT NULL,
    appointment_datetime   DATETIME        NOT NULL,
    status                 VARCHAR(20)     NOT NULL,
    source_system          VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL DEFAULT 'ACCEPTED',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (appointment_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Visit (Grain: 1 row per clinical patient visit/encounter)
CREATE TABLE IF NOT EXISTS Visit (
    visit_sk               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    visit_id               VARCHAR(20)     NOT NULL,
    appointment_id         VARCHAR(20)     NULL,
    patient_id             VARCHAR(20)     NOT NULL,
    department_id          VARCHAR(20)     NOT NULL,
    checkin_time           DATETIME        NOT NULL,
    consultation_start     DATETIME        NULL,
    consultation_end       DATETIME        NULL,
    visit_status           VARCHAR(20)     NOT NULL,
    source_system          VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL DEFAULT 'ACCEPTED',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (visit_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Lab_Order (Grain: 1 row per diagnostic laboratory test order)
CREATE TABLE IF NOT EXISTS Lab_Order (
    lab_order_sk           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    lab_order_id           VARCHAR(20)     NOT NULL,
    visit_id               VARCHAR(20)     NOT NULL,
    test_code              VARCHAR(20)     NOT NULL,
    ordered_at             DATETIME        NOT NULL,
    sample_collected_at    DATETIME        NULL,
    result_ready_at        DATETIME        NULL,
    lab_status             VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL DEFAULT 'ACCEPTED',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (lab_order_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Prescription (Grain: 1 row per prescribed medication line item)
CREATE TABLE IF NOT EXISTS Prescription (
    prescription_sk        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    prescription_id        VARCHAR(20)     NOT NULL,
    visit_id               VARCHAR(20)     NOT NULL,
    medicine_code          VARCHAR(20)     NOT NULL,
    prescribed_quantity    INT             NOT NULL,
    prescribed_at          DATETIME        NOT NULL,
    prescription_status    VARCHAR(25)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL DEFAULT 'ACCEPTED',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (prescription_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Pharmacy_Dispensing (Grain: 1 row per pharmacy dispensing transaction)
CREATE TABLE IF NOT EXISTS Pharmacy_Dispensing (
    dispense_sk            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    dispense_id            VARCHAR(20)     NOT NULL,
    prescription_id        VARCHAR(20)     NOT NULL,
    medicine_code          VARCHAR(20)     NOT NULL,
    dispensed_quantity     INT             NOT NULL,
    dispensed_at           DATETIME        NOT NULL,
    dispense_status        VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL DEFAULT 'ACCEPTED',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (dispense_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Admission (Grain: 1 row per inpatient admission/discharge episode)
CREATE TABLE IF NOT EXISTS Admission (
    admission_sk           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    admission_id           VARCHAR(20)     NOT NULL,
    patient_id             VARCHAR(20)     NOT NULL,
    visit_id               VARCHAR(20)     NOT NULL,
    ward_id                VARCHAR(20)     NOT NULL,
    admitted_at            DATETIME        NOT NULL,
    discharged_at          DATETIME        NULL,
    discharge_status       VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL DEFAULT 'ACCEPTED',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (admission_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Bill (Grain: 1 row per visit billing header)
CREATE TABLE IF NOT EXISTS Bill (
    bill_sk                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    bill_id                VARCHAR(20)     NOT NULL,
    visit_id               VARCHAR(20)     NOT NULL,
    bill_date              DATE            NOT NULL,
    consultation_charge    DECIMAL(12,2)   NOT NULL DEFAULT 0.00,
    lab_charge             DECIMAL(12,2)   NOT NULL DEFAULT 0.00,
    pharmacy_charge        DECIMAL(12,2)   NOT NULL DEFAULT 0.00,
    discount               DECIMAL(12,2)   NOT NULL DEFAULT 0.00,
    net_amount             DECIMAL(12,2)   NOT NULL DEFAULT 0.00,
    bill_status            VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL DEFAULT 'ACCEPTED',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (bill_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Payment (Grain: 1 row per payment transaction attempt/settlement)
CREATE TABLE IF NOT EXISTS Payment (
    payment_sk             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    payment_id             VARCHAR(20)     NOT NULL,
    bill_id                VARCHAR(20)     NOT NULL,
    payment_datetime       DATETIME        NOT NULL,
    amount                 DECIMAL(12,2)   NOT NULL,
    payment_mode           VARCHAR(20)     NOT NULL,
    payment_status         VARCHAR(20)     NOT NULL,
    transaction_reference  VARCHAR(30)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL DEFAULT 'ACCEPTED',
    batch_id               VARCHAR(64)     NOT NULL,
    created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (payment_sk)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ETL Run-Control Table (Coordinated with Member 3 - Mission D)
CREATE TABLE IF NOT EXISTS ETL_Run_Control (
    run_id                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    batch_id               VARCHAR(64)     NOT NULL,
    source_name            VARCHAR(64)     NOT NULL,
    load_mode              VARCHAR(20)     NOT NULL DEFAULT 'FULL',
    start_time             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    end_time               DATETIME        NULL,
    status                 VARCHAR(20)     NOT NULL DEFAULT 'RUNNING',
    rows_read              INT UNSIGNED    NOT NULL DEFAULT 0,
    inserted               INT UNSIGNED    NOT NULL DEFAULT 0,
    updated                INT UNSIGNED    NOT NULL DEFAULT 0,
    rejected               INT UNSIGNED    NOT NULL DEFAULT 0,
    watermark_value        DATETIME        NULL,
    error_summary          TEXT            NULL,
    PRIMARY KEY (run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
