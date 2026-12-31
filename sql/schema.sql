CREATE TABLE IF NOT EXISTS patient_master (
    patient_id VARCHAR(20) PRIMARY KEY,
    name_token VARCHAR(100),
    dob DATE,
    gender_code VARCHAR(20),
    phone_token VARCHAR(100),
    city VARCHAR(100),
    registration_date DATE,
    updated_at DATETIME
);

CREATE TABLE IF NOT EXISTS department_master (
    department_id INT PRIMARY KEY,
    department_name VARCHAR(100),
    department_type VARCHAR(100),
    active_flag TINYINT
);

CREATE TABLE IF NOT EXISTS doctor_master (
    doctor_id INT PRIMARY KEY,
    doctor_code VARCHAR(20),
    department_id INT,
    CONSTRAINT fk_doctor_department FOREIGN KEY (department_id)
        REFERENCES department_master(department_id)
);

CREATE TABLE IF NOT EXISTS appointments (
    appointment_id VARCHAR(20) PRIMARY KEY,
    patient_id VARCHAR(20),
    department_id INT,
    doctor_id INT,
    appointment_datetime DATETIME,
    status VARCHAR(30),
    CONSTRAINT fk_appointment_patient FOREIGN KEY (patient_id)
        REFERENCES patient_master(patient_id),
    CONSTRAINT fk_appointment_department FOREIGN KEY (department_id)
        REFERENCES department_master(department_id),
    CONSTRAINT fk_appointment_doctor FOREIGN KEY (doctor_id)
        REFERENCES doctor_master(doctor_id)
);

CREATE TABLE IF NOT EXISTS visits (
    visit_id VARCHAR(20) PRIMARY KEY,
    appointment_id VARCHAR(20),
    patient_id VARCHAR(20),
    department_id INT,
    checkin_time DATETIME,
    consultation_start DATETIME,
    consultation_end DATETIME,
    visit_status VARCHAR(30),
    CONSTRAINT fk_visit_appointment FOREIGN KEY (appointment_id)
        REFERENCES appointments(appointment_id),
    CONSTRAINT fk_visit_patient FOREIGN KEY (patient_id)
        REFERENCES patient_master(patient_id),
    CONSTRAINT fk_visit_department FOREIGN KEY (department_id)
        REFERENCES department_master(department_id)
);

CREATE TABLE IF NOT EXISTS lab_orders (
    lab_order_id VARCHAR(20) PRIMARY KEY,
    visit_id VARCHAR(20),
    test_code VARCHAR(30),
    ordered_at DATETIME,
    sample_collected_at DATETIME,
    result_ready_at DATETIME,
    lab_status VARCHAR(30),
    CONSTRAINT fk_lab_visit FOREIGN KEY (visit_id)
        REFERENCES visits(visit_id)
);

CREATE TABLE IF NOT EXISTS prescriptions (
    prescription_id VARCHAR(20) PRIMARY KEY,
    visit_id VARCHAR(20),
    medicine_code VARCHAR(30),
    prescribed_quantity INT,
    prescribed_at DATETIME,
    prescription_status VARCHAR(30),
    CONSTRAINT fk_prescription_visit FOREIGN KEY (visit_id)
        REFERENCES visits(visit_id)
);

CREATE TABLE IF NOT EXISTS pharmacy_dispensing (
    dispense_id VARCHAR(20) PRIMARY KEY,
    prescription_id VARCHAR(20),
    medicine_code VARCHAR(30),
    dispensed_quantity INT,
    dispensed_at DATETIME,
    dispense_status VARCHAR(30),
    CONSTRAINT fk_dispensing_prescription FOREIGN KEY (prescription_id)
        REFERENCES prescriptions(prescription_id)
);

CREATE TABLE IF NOT EXISTS bills (
    bill_id VARCHAR(20) PRIMARY KEY,
    visit_id VARCHAR(20),
    bill_date DATE,
    consultation_charge DECIMAL(12,2),
    lab_charge DECIMAL(12,2),
    pharmacy_charge DECIMAL(12,2),
    discount DECIMAL(12,2),
    net_amount DECIMAL(12,2),
    bill_status VARCHAR(30),
    CONSTRAINT fk_bill_visit FOREIGN KEY (visit_id)
        REFERENCES visits(visit_id)
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id VARCHAR(20) PRIMARY KEY,
    bill_id VARCHAR(20),
    payment_datetime DATETIME,
    amount DECIMAL(12,2),
    payment_mode VARCHAR(30),
    payment_status VARCHAR(30),
    transaction_reference VARCHAR(40) UNIQUE,
    CONSTRAINT fk_payment_bill FOREIGN KEY (bill_id)
        REFERENCES bills(bill_id)
);

CREATE TABLE IF NOT EXISTS admissions_discharge (
    admission_id VARCHAR(20) PRIMARY KEY,
    patient_id VARCHAR(20),
    visit_id VARCHAR(20),
    ward_id VARCHAR(20),
    admitted_at DATETIME,
    discharged_at DATETIME,
    discharge_status VARCHAR(30),
    CONSTRAINT fk_admission_patient FOREIGN KEY (patient_id)
        REFERENCES patient_master(patient_id),
    CONSTRAINT fk_admission_visit FOREIGN KEY (visit_id)
        REFERENCES visits(visit_id)
);
