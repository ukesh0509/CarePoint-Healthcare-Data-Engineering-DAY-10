/* Integrated patient journey.
   The appointment table is the base to retain appointments without visits.
   Child aggregates are calculated before joining to avoid multiplying rows.
*/
WITH lab_summary AS (
    SELECT
        visit_id,
        COUNT(*) AS laboratory_order_count,
        SUM(CASE WHEN lab_status = 'Completed' THEN 1 ELSE 0 END) AS completed_lab_order_count,
        SUM(CASE WHEN lab_status <> 'Completed' OR lab_status IS NULL THEN 1 ELSE 0 END) AS pending_lab_order_count,
        SUM(CASE WHEN result_ready_at IS NULL THEN 1 ELSE 0 END) AS missing_lab_result_count,
        AVG(TIMESTAMPDIFF(MINUTE, sample_collected_at, result_ready_at)) AS average_lab_turnaround_minutes
    FROM lab_orders
    GROUP BY visit_id
),
prescription_summary AS (
    SELECT
        visit_id,
        COUNT(*) AS prescription_count,
        SUM(prescribed_quantity) AS prescribed_quantity,
        SUM(CASE WHEN prescribed_quantity IS NULL THEN 1 ELSE 0 END) AS missing_prescribed_quantity_count
    FROM prescriptions
    GROUP BY visit_id
),
dispensing_summary AS (
    SELECT
        p.visit_id,
        SUM(d.dispensed_quantity) AS dispensed_quantity,
        COUNT(d.dispense_id) AS dispensing_record_count
    FROM prescriptions p
    LEFT JOIN pharmacy_dispensing d ON d.prescription_id = p.prescription_id
    GROUP BY p.visit_id
),
bill_summary AS (
    SELECT
        visit_id,
        COUNT(*) AS bill_count,
        SUM(net_amount) AS bill_amount,
        SUM(discount) AS discount_amount
    FROM bills
    GROUP BY visit_id
),
payment_summary AS (
    SELECT
        bill_id,
        SUM(CASE WHEN payment_status = 'Success' THEN amount ELSE 0 END) AS successful_payment_amount,
        COUNT(*) AS payment_record_count,
        SUM(CASE WHEN payment_status = 'Success' THEN 1 ELSE 0 END) AS successful_payment_count,
        SUM(CASE WHEN payment_status <> 'Success' OR payment_status IS NULL THEN 1 ELSE 0 END) AS failed_or_other_payment_count
    FROM payments
    GROUP BY bill_id
),
admission_summary AS (
    SELECT
        visit_id,
        COUNT(*) AS admission_count,
        SUM(CASE WHEN discharged_at IS NULL THEN 1 ELSE 0 END) AS pending_discharge_count,
        SUM(CASE WHEN discharged_at IS NULL OR discharge_status <> 'Discharged' THEN 1 ELSE 0 END) AS admissions_without_discharge_count,
        AVG(TIMESTAMPDIFF(MINUTE, admitted_at, discharged_at)) AS average_inpatient_stay_minutes
    FROM admissions_discharge
    GROUP BY visit_id
)
SELECT
    p.patient_id,
    p.registration_date,
    a.appointment_id,
    d.department_name,
    a.doctor_id,
    a.appointment_datetime,
    a.status AS appointment_status,
    v.visit_id,
    v.checkin_time,
    v.consultation_start,
    v.consultation_end,
    CASE
        WHEN v.checkin_time IS NOT NULL AND v.consultation_start IS NOT NULL
        THEN TIMESTAMPDIFF(MINUTE, v.checkin_time, v.consultation_start)
    END AS waiting_time_minutes,
    CASE
        WHEN v.consultation_start IS NOT NULL AND v.consultation_end IS NOT NULL
        THEN TIMESTAMPDIFF(MINUTE, v.consultation_start, v.consultation_end)
    END AS consultation_duration_minutes,
    COALESCE(ls.laboratory_order_count, 0) AS laboratory_order_count,
    COALESCE(ls.completed_lab_order_count, 0) AS completed_lab_order_count,
    COALESCE(ls.pending_lab_order_count, 0) AS pending_lab_order_count,
    COALESCE(ls.missing_lab_result_count, 0) AS missing_lab_result_count,
    ls.average_lab_turnaround_minutes,
    COALESCE(ps.prescription_count, 0) AS prescription_count,
    COALESCE(ps.prescribed_quantity, 0) AS prescribed_quantity,
    COALESCE(ds.dispensed_quantity, 0) AS dispensed_quantity,
    COALESCE(bs.bill_count, 0) AS bill_count,
    COALESCE(bs.bill_amount, 0) AS bill_amount,
    COALESCE(bs.discount_amount, 0) AS discount_amount,
    COALESCE(pay.successful_payment_amount, 0) AS successful_payment_amount,
    COALESCE(bs.bill_amount, 0) - COALESCE(pay.successful_payment_amount, 0) AS outstanding_balance,
    COALESCE(ad.admission_count, 0) AS admission_count,
    COALESCE(ad.pending_discharge_count, 0) AS pending_discharge_count,
    ad.admissions_without_discharge_count,
    ad.average_inpatient_stay_minutes,
    CASE WHEN v.visit_id IS NULL THEN 'Appointment Without Visit' ELSE 'Visit Linked' END AS appointment_visit_status,
    CASE WHEN v.visit_id IS NOT NULL AND bs.visit_id IS NULL THEN 'Visit Without Bill' ELSE NULL END AS billing_status,
    CASE WHEN ls.visit_id IS NOT NULL AND ls.missing_lab_result_count > 0 THEN 'Missing Lab Result' ELSE NULL END AS laboratory_status,
    CASE
        WHEN ps.visit_id IS NOT NULL
             AND COALESCE(ds.dispensing_record_count, 0) = 0
        THEN 'Prescription Without Dispensing'
        ELSE NULL
    END AS pharmacy_status,
    CASE
        WHEN ad.visit_id IS NOT NULL
             AND COALESCE(ad.admissions_without_discharge_count, 0) > 0
        THEN 'Admission Without Discharge'
        ELSE NULL
    END AS admission_status
FROM appointments a
JOIN patient_master p ON p.patient_id = a.patient_id
JOIN department_master d ON d.department_id = a.department_id
LEFT JOIN visits v ON v.appointment_id = a.appointment_id
LEFT JOIN lab_summary ls ON ls.visit_id = v.visit_id
LEFT JOIN prescription_summary ps ON ps.visit_id = v.visit_id
LEFT JOIN dispensing_summary ds ON ds.visit_id = v.visit_id
LEFT JOIN bill_summary bs ON bs.visit_id = v.visit_id
LEFT JOIN payment_summary pay ON pay.bill_id = (
    SELECT MIN(b.bill_id)
    FROM bills b
    WHERE b.visit_id = v.visit_id
)
LEFT JOIN admission_summary ad ON ad.visit_id = v.visit_id
ORDER BY a.appointment_datetime, a.appointment_id;
