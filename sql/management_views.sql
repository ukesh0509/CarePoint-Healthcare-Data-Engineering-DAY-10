CREATE OR REPLACE VIEW vw_daily_appointment_volume AS
SELECT
    DATE(a.appointment_datetime) AS appointment_date,
    d.department_name,
    a.status AS appointment_status,
    COUNT(*) AS appointment_count
FROM appointments a
JOIN department_master d ON d.department_id = a.department_id
GROUP BY DATE(a.appointment_datetime), d.department_name, a.status;

CREATE OR REPLACE VIEW vw_department_conversion AS
SELECT
    d.department_name,
    COUNT(a.appointment_id) AS total_appointments,
    COUNT(v.visit_id) AS completed_visits,
    ROUND(100 * COUNT(v.visit_id) / NULLIF(COUNT(a.appointment_id), 0), 2) AS conversion_rate_percent
FROM appointments a
JOIN department_master d ON d.department_id = a.department_id
LEFT JOIN visits v ON v.appointment_id = a.appointment_id
GROUP BY d.department_name;

CREATE OR REPLACE VIEW vw_department_operational_scorecard AS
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
           COUNT(*) AS laboratory_orders,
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
LEFT JOIN payment_metrics pm ON pm.department_id = d.department_id;
