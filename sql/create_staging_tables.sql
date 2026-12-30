-- ============================================================================
-- CarePoint Healthcare Operations & Patient Journey Intelligence Platform
-- Member 2: MySQL Data Warehouse Engineer (Charan)
-- File: sql/create_staging_tables.sql
-- Purpose: Create staging tables (stg_*) for landing cleaned batch CSVs
--          prior to transaction-safe validation and warehouse publish.
-- ============================================================================

USE CarePoint_Healthcare_DB;

CREATE TABLE IF NOT EXISTS stg_department_master (
    department_id          VARCHAR(20)     NOT NULL,
    department_name        VARCHAR(120)    NOT NULL,
    department_type        VARCHAR(30)     NOT NULL,
    active_flag            CHAR(1)         NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_patient_master (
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
    record_classification  VARCHAR(20)     NOT NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_patient_cross_reference (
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
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_appointments (
    appointment_id         VARCHAR(20)     NOT NULL,
    patient_id             VARCHAR(20)     NOT NULL,
    department_id          VARCHAR(20)     NOT NULL,
    doctor_id              VARCHAR(20)     NOT NULL,
    appointment_datetime   DATETIME        NOT NULL,
    status                 VARCHAR(20)     NOT NULL,
    source_system          VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_visits (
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
    record_classification  VARCHAR(20)     NOT NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_lab_orders (
    lab_order_id           VARCHAR(20)     NOT NULL,
    visit_id               VARCHAR(20)     NOT NULL,
    test_code              VARCHAR(20)     NOT NULL,
    ordered_at             DATETIME        NOT NULL,
    sample_collected_at    DATETIME        NULL,
    result_ready_at        DATETIME        NULL,
    lab_status             VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_prescriptions (
    prescription_id        VARCHAR(20)     NOT NULL,
    visit_id               VARCHAR(20)     NOT NULL,
    medicine_code          VARCHAR(20)     NOT NULL,
    prescribed_quantity    INT             NOT NULL,
    prescribed_at          DATETIME        NOT NULL,
    prescription_status    VARCHAR(25)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_pharmacy_dispensing (
    dispense_id            VARCHAR(20)     NOT NULL,
    prescription_id        VARCHAR(20)     NOT NULL,
    medicine_code          VARCHAR(20)     NOT NULL,
    dispensed_quantity     INT             NOT NULL,
    dispensed_at           DATETIME        NOT NULL,
    dispense_status        VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_admissions_discharge (
    admission_id           VARCHAR(20)     NOT NULL,
    patient_id             VARCHAR(20)     NOT NULL,
    visit_id               VARCHAR(20)     NOT NULL,
    ward_id                VARCHAR(20)     NOT NULL,
    admitted_at            DATETIME        NOT NULL,
    discharged_at          DATETIME        NULL,
    discharge_status       VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_bills (
    bill_id                VARCHAR(20)     NOT NULL,
    visit_id               VARCHAR(20)     NOT NULL,
    bill_date              DATE            NOT NULL,
    consultation_charge    DECIMAL(12,2)   NOT NULL,
    lab_charge             DECIMAL(12,2)   NOT NULL,
    pharmacy_charge        DECIMAL(12,2)   NOT NULL,
    discount               DECIMAL(12,2)   NOT NULL,
    net_amount             DECIMAL(12,2)   NOT NULL,
    bill_status            VARCHAR(20)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_payments (
    payment_id             VARCHAR(20)     NOT NULL,
    bill_id                VARCHAR(20)     NOT NULL,
    payment_datetime       DATETIME        NOT NULL,
    amount                 DECIMAL(12,2)   NOT NULL,
    payment_mode           VARCHAR(20)     NOT NULL,
    payment_status         VARCHAR(20)     NOT NULL,
    transaction_reference  VARCHAR(30)     NOT NULL,
    updated_at             DATETIME        NOT NULL,
    dq_warnings            VARCHAR(255)    NULL,
    record_classification  VARCHAR(20)     NOT NULL,
    batch_id               VARCHAR(64)     NOT NULL,
    staged_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
