-- 1. Daily appointment volume by department and appointment status.
SELECT
    DATE(a.appointment_datetime) AS appointment_date,
    d.department_name,
    a.status AS appointment_status,
    COUNT(*) AS appointment_count
FROM appointments a
JOIN department_master d ON d.department_id = a.department_id
GROUP BY DATE(a.appointment_datetime), d.department_name, a.status
ORDER BY appointment_date, d.department_name, appointment_status;

-- 2. Appointment-to-visit conversion rate by department.
SELECT
    d.department_name,
    COUNT(a.appointment_id) AS total_appointments,
    COUNT(v.visit_id) AS completed_visits,
    ROUND(100 * COUNT(v.visit_id) / NULLIF(COUNT(a.appointment_id), 0), 2) AS conversion_rate_percent
FROM appointments a
JOIN department_master d ON d.department_id = a.department_id
LEFT JOIN visits v ON v.appointment_id = a.appointment_id
GROUP BY d.department_name
ORDER BY d.department_name;

-- 3. Average patient waiting time by department.
SELECT
    d.department_name,
    ROUND(AVG(TIMESTAMPDIFF(MINUTE, v.checkin_time, v.consultation_start)), 2) AS average_waiting_time_minutes
FROM visits v
JOIN department_master d ON d.department_id = v.department_id
WHERE v.checkin_time IS NOT NULL AND v.consultation_start IS NOT NULL
GROUP BY d.department_name
ORDER BY d.department_name;

-- 4. Average consultation duration by department.
SELECT
    d.department_name,
    ROUND(AVG(TIMESTAMPDIFF(MINUTE, v.consultation_start, v.consultation_end)), 2) AS average_consultation_duration_minutes
FROM visits v
JOIN department_master d ON d.department_id = v.department_id
WHERE v.consultation_start IS NOT NULL AND v.consultation_end IS NOT NULL
GROUP BY d.department_name
ORDER BY d.department_name;

-- 5. Laboratory turnaround time by test code and department.
SELECT
    d.department_name,
    l.test_code,
    COUNT(*) AS completed_lab_orders,
    ROUND(AVG(TIMESTAMPDIFF(MINUTE, l.sample_collected_at, l.result_ready_at)), 2) AS average_turnaround_minutes
FROM lab_orders l
JOIN visits v ON v.visit_id = l.visit_id
JOIN department_master d ON d.department_id = v.department_id
WHERE l.sample_collected_at IS NOT NULL AND l.result_ready_at IS NOT NULL
GROUP BY d.department_name, l.test_code
ORDER BY d.department_name, l.test_code;

-- 6. Pending laboratory results beyond the configurable 24-hour threshold.
SET @LAB_PENDING_THRESHOLD_HOURS = 24;
SELECT
    l.lab_order_id,
    l.visit_id,
    d.department_name,
    l.test_code,
    l.ordered_at,
    TIMESTAMPDIFF(HOUR, l.ordered_at, NOW()) AS elapsed_hours
FROM lab_orders l
JOIN visits v ON v.visit_id = l.visit_id
JOIN department_master d ON d.department_id = v.department_id
WHERE l.result_ready_at IS NULL
  AND l.ordered_at IS NOT NULL
  AND TIMESTAMPDIFF(HOUR, l.ordered_at, NOW()) > @LAB_PENDING_THRESHOLD_HOURS
ORDER BY l.ordered_at;

-- 7. Prescribed versus dispensed medicine quantities.
WITH dispensing_summary AS (
    SELECT
        prescription_id,
        SUM(dispensed_quantity) AS dispensed_quantity,
        COUNT(*) AS dispensing_record_count
    FROM pharmacy_dispensing
    GROUP BY prescription_id
)
SELECT
    p.medicine_code,
    SUM(p.prescribed_quantity) AS prescribed_quantity,
    SUM(COALESCE(d.dispensed_quantity, 0)) AS dispensed_quantity,
    SUM(COALESCE(d.dispensed_quantity, 0)) - SUM(p.prescribed_quantity) AS quantity_difference
FROM prescriptions p
LEFT JOIN dispensing_summary d ON d.prescription_id = p.prescription_id
GROUP BY p.medicine_code
ORDER BY p.medicine_code;

-- 8. Daily billing, discounts, and net revenue by department.
SELECT
    b.bill_date,
    d.department_name,
    COUNT(*) AS bill_count,
    SUM(b.consultation_charge) AS consultation_charges,
    SUM(b.lab_charge) AS lab_charges,
    SUM(b.pharmacy_charge) AS pharmacy_charges,
    SUM(b.discount) AS total_discounts,
    SUM(b.net_amount) AS net_revenue
FROM bills b
JOIN visits v ON v.visit_id = b.visit_id
JOIN department_master d ON d.department_id = v.department_id
GROUP BY b.bill_date, d.department_name
ORDER BY b.bill_date, d.department_name;

-- 9. Bill-to-payment reconciliation by payment status.
WITH successful_payments AS (
    SELECT bill_id, SUM(amount) AS successful_payment_amount
    FROM payments
    WHERE payment_status = 'Success'
    GROUP BY bill_id
)
SELECT
    CASE
        WHEN COALESCE(sp.successful_payment_amount, 0) = 0 THEN 'Unpaid'
        WHEN sp.successful_payment_amount < b.net_amount THEN 'Partially Paid'
        WHEN sp.successful_payment_amount = b.net_amount THEN 'Fully Paid'
        ELSE 'Overpaid'
    END AS payment_status,
    COUNT(*) AS bill_count,
    SUM(b.net_amount) AS bill_net_amount,
    SUM(COALESCE(sp.successful_payment_amount, 0)) AS successful_collection_amount
FROM bills b
LEFT JOIN successful_payments sp ON sp.bill_id = b.bill_id
GROUP BY CASE
    WHEN COALESCE(sp.successful_payment_amount, 0) = 0 THEN 'Unpaid'
    WHEN sp.successful_payment_amount < b.net_amount THEN 'Partially Paid'
    WHEN sp.successful_payment_amount = b.net_amount THEN 'Fully Paid'
    ELSE 'Overpaid'
END
ORDER BY payment_status;

-- 10. Admission count, average length of stay, and pending discharge.
SELECT
    d.department_name,
    COUNT(*) AS admission_count,
    ROUND(AVG(TIMESTAMPDIFF(MINUTE, ad.admitted_at, ad.discharged_at)), 2) AS average_length_of_stay_minutes,
    SUM(CASE WHEN ad.discharged_at IS NULL THEN 1 ELSE 0 END) AS pending_discharge_count
FROM admissions_discharge ad
JOIN visits v ON v.visit_id = ad.visit_id
JOIN department_master d ON d.department_id = v.department_id
GROUP BY d.department_name
ORDER BY d.department_name;

-- 11. Patient revisit count using canonical patient_id.
SELECT
    p.patient_id,
    COUNT(a.appointment_id) AS appointment_count,
    COUNT(a.appointment_id) - 1 AS revisit_count
FROM patient_master p
JOIN appointments a ON a.patient_id = p.patient_id
GROUP BY p.patient_id
HAVING COUNT(a.appointment_id) > 1
ORDER BY revisit_count DESC, p.patient_id;

-- 12. Department operational scorecard.
WITH appointment_metrics AS (
    SELECT department_id, COUNT(*) AS appointments
    FROM appointments GROUP BY department_id
),
visit_metrics AS (
    SELECT department_id,
           COUNT(*) AS completed_visits,
           AVG(TIMESTAMPDIFF(MINUTE, checkin_time, consultation_start)) AS average_waiting_minutes,
           AVG(TIMESTAMPDIFF(MINUTE, consultation_start, consultation_end)) AS average_consultation_minutes
    FROM visits
    WHERE visit_status = 'Completed'
    GROUP BY department_id
),
lab_metrics AS (
    SELECT v.department_id,
           COUNT(l.lab_order_id) AS laboratory_orders,
           SUM(CASE WHEN l.result_ready_at IS NULL THEN 1 ELSE 0 END) AS pending_laboratory_results,
           AVG(TIMESTAMPDIFF(MINUTE, l.sample_collected_at, l.result_ready_at)) AS average_lab_turnaround_minutes
    FROM lab_orders l
    JOIN visits v ON v.visit_id = l.visit_id
    GROUP BY v.department_id
),
bill_metrics AS (
    SELECT v.department_id,
           SUM(b.net_amount) AS net_revenue,
           SUM(b.discount) AS discounts
    FROM bills b
    JOIN visits v ON v.visit_id = b.visit_id
    GROUP BY v.department_id
),
payment_metrics AS (
    SELECT v.department_id,
           SUM(CASE WHEN p.payment_status = 'Success' THEN p.amount ELSE 0 END) AS successful_collections
    FROM payments p
    JOIN bills b ON b.bill_id = p.bill_id
    JOIN visits v ON v.visit_id = b.visit_id
    GROUP BY v.department_id
)
SELECT
    d.department_name,
    COALESCE(am.appointments, 0) AS appointments,
    COALESCE(vm.completed_visits, 0) AS completed_visits,
    ROUND(vm.average_waiting_minutes, 2) AS average_waiting_minutes,
    ROUND(vm.average_consultation_minutes, 2) AS average_consultation_minutes,
    COALESCE(lm.laboratory_orders, 0) AS laboratory_orders,
    COALESCE(lm.pending_laboratory_results, 0) AS pending_laboratory_results,
    ROUND(lm.average_lab_turnaround_minutes, 2) AS average_lab_turnaround_minutes,
    COALESCE(bm.net_revenue, 0) AS net_revenue,
    COALESCE(bm.discounts, 0) AS discounts,
    COALESCE(pm.successful_collections, 0) AS successful_collections
FROM department_master d
LEFT JOIN appointment_metrics am ON am.department_id = d.department_id
LEFT JOIN visit_metrics vm ON vm.department_id = d.department_id
LEFT JOIN lab_metrics lm ON lm.department_id = d.department_id
LEFT JOIN bill_metrics bm ON bm.department_id = d.department_id
LEFT JOIN payment_metrics pm ON pm.department_id = d.department_id
ORDER BY d.department_name;
