# CarePoint_Healthcare_DB — Database Data Dictionary

**Database Name:** `CarePoint_Healthcare_DB`  
**Engine / Charset:** MySQL 8.0+ (`InnoDB`, `utf8mb4`, `utf8mb4_unicode_ci`)  
**Owner:** Member 2 — MySQL Data Warehouse Engineer (`day10/charan`)  
**Upstream Handoff:** Member 1 cleaned CSVs (`data/cleaned/*.csv`)  
**Downstream Consumers:** Member 3 (Python ETL & incremental watermark loading), Member 4 (Patient journey SQL & Streamlit dashboard), Member 5 (DQ tests & incident recovery)

---

## 1. Architecture & Key Design Principles

1. **Surrogate Primary Keys + Natural Business Keys:** Every business table uses an auto-increment `BIGINT UNSIGNED` surrogate primary key (`*_sk`) for compact clustered B-Tree storage, while preserving source-system identifiers (`*_id`, `source_system`) with `UNIQUE` constraints for idempotent upserts (`INSERT ... ON DUPLICATE KEY UPDATE`).
2. **Canonical Patient Identity:** `Patient` stores `canonical_patient_key` (`CPK######`) alongside `(source_system, patient_id)`. `Patient_Cross_Reference` persists Member 1's full match audit trail (`PRIMARY_UNIQUE`, `MATCHED_DUPLICATE`, `CONFLICT_UNRESOLVED`, `UNRESOLVED`).
3. **Referential & Domain Integrity:** `sql/create_constraints.sql` enforces `FOREIGN KEY` relationships (`ON UPDATE CASCADE ON DELETE RESTRICT/SET NULL`) and MySQL 8.0 `CHECK` constraints for non-negative financials, positive quantities, valid status vocabularies, and chronological timestamp order.
4. **Staging-and-Publish Pattern:** `sql/create_staging_tables.sql` (`stg_*`) lands cleaned batch files without FK locks, and `sp_publish_batch_to_warehouse` in `sql/load_staging_to_warehouse.sql` publishes all 11 tables atomically inside a `START TRANSACTION ... COMMIT` block with automatic `ROLLBACK` and `ETL_Run_Control` logging on failure.

---

## 2. Table Summary & Business Grain

| # | Table | Surrogate PK | Natural / Unique Key(s) | Business Grain |
|---|---|---|---|---|
| 1 | `Department` | `department_sk` | `department_id` | 1 row per hospital department |
| 2 | `Doctor` | `doctor_sk` | `doctor_id` | 1 row per synthetic doctor identifier |
| 3 | `Patient` | `patient_sk` | `patient_id`, `(source_system, patient_id)` | 1 row per cleaned source patient registration |
| 4 | `Appointment` | `appointment_sk` | `appointment_id` | 1 row per scheduled appointment booking |
| 5 | `Visit` | `visit_sk` | `visit_id` | 1 row per clinical visit / encounter (scheduled or walk-in) |
| 6 | `Lab_Order` | `lab_order_sk` | `lab_order_id` | 1 row per diagnostic laboratory test order |
| 7 | `Prescription` | `prescription_sk` | `prescription_id` | 1 row per prescribed medication line item |
| 8 | `Pharmacy_Dispensing` | `dispense_sk` | `dispense_id` | 1 row per pharmacy dispensing transaction |
| 9 | `Admission` | `admission_sk` | `admission_id` | 1 row per inpatient admission/discharge episode |
| 10 | `Bill` | `bill_sk` | `bill_id` | 1 row per visit billing header |
| 11 | `Payment` | `payment_sk` | `payment_id`, `transaction_reference` | 1 row per payment attempt / settlement |
| — | `Patient_Cross_Reference` | `xref_sk` | `(source_system, source_patient_id)` | 1 row per source patient identity resolution record |
| — | `ETL_Run_Control` | `run_id` | `(batch_id, source_name)` | 1 row per ETL batch + source execution |

---

## 3. Column-Level Data Dictionary

### 3.1 `Department`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `department_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `department_id` | `VARCHAR(20)` | NO | UQ | | Unique hospital department code (`DEP001`..) |
| `department_name` | `VARCHAR(120)` | NO | | | Standardized department display name |
| `department_type` | `VARCHAR(30)` | NO | | | `OPD`, `IPD`, `EMERGENCY`, `DIAGNOSTICS`, `PHARMACY`, `BILLING` |
| `active_flag` | `CHAR(1)` | NO | | `'Y'`, `CHECK (active_flag IN ('Y','N'))` | Operational status flag |
| `dq_warnings` | `VARCHAR(255)` | YES | | | Non-blocking data quality warning tags |
| `record_classification` | `VARCHAR(20)` | NO | | `'ACCEPTED'` | `ACCEPTED` or `CORRECTED` |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |
| `updated_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP ON UPDATE` | Warehouse update timestamp |

### 3.2 `Doctor`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `doctor_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `doctor_id` | `VARCHAR(20)` | NO | UQ | | Synthetic doctor identifier (`DOC001`..) |
| `doctor_name_token` | `VARCHAR(40)` | NO | | | Non-PII synthetic doctor token |
| `primary_department_id` | `VARCHAR(20)` | YES | FK | `-> Department(department_id)` | Most frequent assigned department |
| `specialization` | `VARCHAR(60)` | YES | | | Synthetic specialization label |
| `active_flag` | `CHAR(1)` | NO | | `'Y'`, `CHECK (active_flag IN ('Y','N'))` | Operational status flag |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |
| `updated_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP ON UPDATE` | Warehouse update timestamp |

### 3.3 `Patient`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `patient_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `patient_id` | `VARCHAR(20)` | NO | UQ | | Standardized source patient ID (`PAT######`) |
| `source_system` | `VARCHAR(20)` | NO | UQ | Composite UQ `(source_system, patient_id)` | Originating system (`OPD_SYS`, `IPD_SYS`, `EMERG_SYS`, `BILL_SYS`) |
| `canonical_patient_key` | `VARCHAR(20)` | NO | IDX | | Unified canonical patient key (`CPK######`) |
| `name_token` | `VARCHAR(40)` | NO | | | Synthetic non-PII name token (`NAME_*`) |
| `dob` | `DATE` | YES | | | Synthetic date of birth (`YYYY-MM-DD`) |
| `gender_code` | `CHAR(1)` | YES | | `CHECK (gender_code IN ('M','F','O','U'))` | Standardized gender code |
| `phone_token` | `VARCHAR(40)` | YES | | | Synthetic non-PII phone token |
| `city` | `VARCHAR(60)` | YES | IDX | | Standardized city name |
| `registration_date` | `DATE` | NO | IDX | | Initial registration date |
| `updated_at` | `DATETIME` | NO | IDX | | Incremental ETL watermark timestamp |
| `dq_warnings` | `VARCHAR(255)` | YES | | | Data quality warning tags |
| `record_classification` | `VARCHAR(20)` | NO | | `'ACCEPTED'` | `ACCEPTED` or `CORRECTED` |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |

### 3.4 `Appointment`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `appointment_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `appointment_id` | `VARCHAR(20)` | NO | UQ | | Unique appointment ID (`APT######`) |
| `patient_id` | `VARCHAR(20)` | NO | FK | `-> Patient(patient_id)` | Referenced patient |
| `department_id` | `VARCHAR(20)` | NO | FK | `-> Department(department_id)` | Referenced department |
| `doctor_id` | `VARCHAR(20)` | NO | FK | `-> Doctor(doctor_id)` | Assigned doctor |
| `appointment_datetime` | `DATETIME` | NO | IDX | | Scheduled appointment timestamp |
| `status` | `VARCHAR(20)` | NO | IDX | `SCHEDULED`, `COMPLETED`, `CANCELLED`, `NO_SHOW` | Canonical appointment status |
| `source_system` | `VARCHAR(20)` | NO | | | Originating booking system |
| `updated_at` | `DATETIME` | NO | IDX | | Incremental ETL watermark timestamp |
| `dq_warnings` | `VARCHAR(255)` | YES | | | Data quality warning tags |
| `record_classification` | `VARCHAR(20)` | NO | | `'ACCEPTED'` | `ACCEPTED` or `CORRECTED` |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |

### 3.5 `Visit`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `visit_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `visit_id` | `VARCHAR(20)` | NO | UQ | | Unique clinical visit ID (`VIS######`) |
| `appointment_id` | `VARCHAR(20)` | YES | FK | `-> Appointment(appointment_id)` | Optional linked appointment (NULL for walk-ins) |
| `patient_id` | `VARCHAR(20)` | NO | FK | `-> Patient(patient_id)` | Referenced patient |
| `department_id` | `VARCHAR(20)` | NO | FK | `-> Department(department_id)` | Referenced department |
| `checkin_time` | `DATETIME` | NO | IDX | | Patient check-in timestamp |
| `consultation_start` | `DATETIME` | YES | | `>= checkin_time` | Consultation start timestamp |
| `consultation_end` | `DATETIME` | YES | | `>= consultation_start` | Consultation end timestamp |
| `visit_status` | `VARCHAR(20)` | NO | IDX | `OPEN`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED` | Canonical visit status |
| `source_system` | `VARCHAR(20)` | NO | | | Originating encounter system |
| `updated_at` | `DATETIME` | NO | IDX | | Incremental ETL watermark timestamp |
| `dq_warnings` | `VARCHAR(255)` | YES | | | Data quality warning tags |
| `record_classification` | `VARCHAR(20)` | NO | | `'ACCEPTED'` | `ACCEPTED` or `CORRECTED` |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |

### 3.6 `Lab_Order`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `lab_order_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `lab_order_id` | `VARCHAR(20)` | NO | UQ | | Unique lab order ID (`LAB######`) |
| `visit_id` | `VARCHAR(20)` | NO | FK | `-> Visit(visit_id)` | Referenced clinical visit |
| `test_code` | `VARCHAR(20)` | NO | IDX | | Diagnostic test code (`LAB_CBC`, `LAB_LIPID`, etc.) |
| `ordered_at` | `DATETIME` | NO | IDX | | Order creation timestamp |
| `sample_collected_at` | `DATETIME` | YES | | `>= ordered_at` | Sample collection timestamp |
| `result_ready_at` | `DATETIME` | YES | | `>= sample_collected_at` | Final result timestamp |
| `lab_status` | `VARCHAR(20)` | NO | IDX | `PENDING`, `SAMPLE_COLLECTED`, `COMPLETED` | Canonical lab status |
| `updated_at` | `DATETIME` | NO | IDX | | Incremental ETL watermark timestamp |
| `dq_warnings` | `VARCHAR(255)` | YES | | | Data quality warning tags |
| `record_classification` | `VARCHAR(20)` | NO | | `'ACCEPTED'` | `ACCEPTED` or `CORRECTED` |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |

### 3.7 `Prescription`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `prescription_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `prescription_id` | `VARCHAR(20)` | NO | UQ | | Unique prescription ID (`RX######`) |
| `visit_id` | `VARCHAR(20)` | NO | FK | `-> Visit(visit_id)` | Referenced clinical visit |
| `medicine_code` | `VARCHAR(20)` | NO | IDX | | Formulary synthetic medicine code |
| `prescribed_quantity` | `INT` | NO | | `CHECK (prescribed_quantity > 0)` | Prescribed unit quantity |
| `prescribed_at` | `DATETIME` | NO | IDX | | Prescription timestamp |
| `prescription_status` | `VARCHAR(25)` | NO | | `ACTIVE`, `PARTIALLY_DISPENSED`, `DISPENSED`, `CANCELLED` | Canonical prescription status |
| `updated_at` | `DATETIME` | NO | IDX | | Incremental ETL watermark timestamp |
| `dq_warnings` | `VARCHAR(255)` | YES | | | Data quality warning tags |
| `record_classification` | `VARCHAR(20)` | NO | | `'ACCEPTED'` | `ACCEPTED` or `CORRECTED` |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |

### 3.8 `Pharmacy_Dispensing`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `dispense_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `dispense_id` | `VARCHAR(20)` | NO | UQ | | Unique dispense transaction ID (`DSP######`) |
| `prescription_id` | `VARCHAR(20)` | NO | FK | `-> Prescription(prescription_id)` | Referenced prescription |
| `medicine_code` | `VARCHAR(20)` | NO | | | Dispensed medicine code |
| `dispensed_quantity` | `INT` | NO | | `CHECK (dispensed_quantity > 0)` | Dispensed unit quantity |
| `dispensed_at` | `DATETIME` | NO | IDX | | Dispensing timestamp |
| `dispense_status` | `VARCHAR(20)` | NO | IDX | `DISPENSED`, `PARTIAL` | Canonical dispense status |
| `updated_at` | `DATETIME` | NO | IDX | | Incremental ETL watermark timestamp |
| `dq_warnings` | `VARCHAR(255)` | YES | | | Data quality warning tags |
| `record_classification` | `VARCHAR(20)` | NO | | `'ACCEPTED'` | `ACCEPTED` or `CORRECTED` |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |

### 3.9 `Admission`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `admission_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `admission_id` | `VARCHAR(20)` | NO | UQ | | Unique inpatient admission ID (`ADM######`) |
| `patient_id` | `VARCHAR(20)` | NO | FK | `-> Patient(patient_id)` | Referenced patient |
| `visit_id` | `VARCHAR(20)` | NO | FK | `-> Visit(visit_id)` | Referenced clinical visit |
| `ward_id` | `VARCHAR(20)` | NO | | | Hospital ward identifier |
| `admitted_at` | `DATETIME` | NO | IDX | | Inpatient admission timestamp |
| `discharged_at` | `DATETIME` | YES | | `>= admitted_at` | Inpatient discharge timestamp |
| `discharge_status` | `VARCHAR(20)` | NO | IDX | `ADMITTED`, `DISCHARGED`, `TRANSFERRED`, `AMA` | Canonical discharge status |
| `updated_at` | `DATETIME` | NO | IDX | | Incremental ETL watermark timestamp |
| `dq_warnings` | `VARCHAR(255)` | YES | | | Data quality warning tags |
| `record_classification` | `VARCHAR(20)` | NO | | `'ACCEPTED'` | `ACCEPTED` or `CORRECTED` |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |

### 3.10 `Bill`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `bill_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `bill_id` | `VARCHAR(20)` | NO | UQ | | Unique billing header ID (`BILL######`) |
| `visit_id` | `VARCHAR(20)` | NO | FK | `-> Visit(visit_id)` | Referenced clinical visit |
| `bill_date` | `DATE` | NO | IDX | | Invoice date |
| `consultation_charge` | `DECIMAL(12,2)` | NO | | `>= 0` | Consultation fee |
| `lab_charge` | `DECIMAL(12,2)` | NO | | `>= 0` | Diagnostic laboratory charge |
| `pharmacy_charge` | `DECIMAL(12,2)` | NO | | `>= 0` | Pharmacy medication charge |
| `discount` | `DECIMAL(12,2)` | NO | | `>= 0` | Applied discount |
| `net_amount` | `DECIMAL(12,2)` | NO | | `>= 0` | Net payable amount |
| `bill_status` | `VARCHAR(20)` | NO | IDX | `ISSUED`, `PARTIALLY_PAID`, `PAID`, `REVISED`, `CANCELLED` | Canonical bill status |
| `updated_at` | `DATETIME` | NO | IDX | | Incremental ETL watermark timestamp |
| `dq_warnings` | `VARCHAR(255)` | YES | | | Data quality warning tags |
| `record_classification` | `VARCHAR(20)` | NO | | `'ACCEPTED'` | `ACCEPTED` or `CORRECTED` |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |

### 3.11 `Payment`
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `payment_sk` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Surrogate primary key |
| `payment_id` | `VARCHAR(20)` | NO | UQ | | Unique payment ID (`PAY######`) |
| `bill_id` | `VARCHAR(20)` | NO | FK | `-> Bill(bill_id)` | Referenced bill |
| `payment_datetime` | `DATETIME` | NO | IDX | | Payment transaction timestamp |
| `amount` | `DECIMAL(12,2)` | NO | | `CHECK (amount > 0)` | Payment amount |
| `payment_mode` | `VARCHAR(20)` | NO | | `CASH`, `CARD`, `UPI`, `NET_BANKING`, `INSURANCE` | Normalized payment mode |
| `payment_status` | `VARCHAR(20)` | NO | IDX | `SUCCESS`, `FAILED` | Canonical payment status |
| `transaction_reference` | `VARCHAR(30)` | NO | UQ | | Gateway transaction reference (`TXN########`) |
| `updated_at` | `DATETIME` | NO | IDX | | Incremental ETL watermark timestamp |
| `dq_warnings` | `VARCHAR(255)` | YES | | | Data quality warning tags |
| `record_classification` | `VARCHAR(20)` | NO | | `'ACCEPTED'` | `ACCEPTED` or `CORRECTED` |
| `batch_id` | `VARCHAR(64)` | NO | | | Originating ETL batch identifier |
| `created_at` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Warehouse insert timestamp |

### 3.12 `ETL_Run_Control` (Coordinated with Member 3)
| Column | Type | Nullable | Key | Default / Constraint | Description |
|---|---|---|---|---|---|
| `run_id` | `BIGINT UNSIGNED` | NO | PK | `AUTO_INCREMENT` | Unique ETL execution run ID |
| `batch_id` | `VARCHAR(64)` | NO | UQ | Composite UQ `(batch_id, source_name)` | Batch identifier |
| `source_name` | `VARCHAR(64)` | NO | UQ | | Source dataset or `WAREHOUSE_PUBLISH` |
| `load_mode` | `VARCHAR(20)` | NO | | `FULL` or `INCREMENTAL` | Load strategy |
| `start_time` | `DATETIME` | NO | | `CURRENT_TIMESTAMP` | Execution start timestamp |
| `end_time` | `DATETIME` | YES | | | Execution completion timestamp |
| `status` | `VARCHAR(20)` | NO | IDX | `RUNNING`, `SUCCESS`, `FAILED`, `BLOCKED` | Run outcome |
| `rows_read` | `INT UNSIGNED` | NO | | `0` | Rows extracted from source |
| `inserted` | `INT UNSIGNED` | NO | | `0` | Rows inserted into warehouse |
| `updated` | `INT UNSIGNED` | NO | | `0` | Rows updated via upsert |
| `rejected` | `INT UNSIGNED` | NO | | `0` | Rows rejected or quarantined |
| `watermark_value` | `DATETIME` | YES | | | High-watermark `updated_at` for incremental loads |
| `error_summary` | `TEXT` | YES | | | Failure diagnostic message |
