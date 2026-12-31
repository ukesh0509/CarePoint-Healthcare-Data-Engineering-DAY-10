SELECT 'appointments_without_visits' AS metric_name,
       COUNT(*) AS metric_count
FROM appointments a
LEFT JOIN visits v ON v.appointment_id = a.appointment_id
WHERE v.visit_id IS NULL

UNION ALL

SELECT 'visits_without_bills',
       COUNT(*)
FROM visits v
LEFT JOIN bills b ON b.visit_id = v.visit_id
WHERE b.bill_id IS NULL

UNION ALL

SELECT 'missing_lab_results',
       COUNT(*)
FROM lab_orders
WHERE result_ready_at IS NULL

UNION ALL

SELECT 'prescriptions_without_dispensing',
       COUNT(*)
FROM prescriptions p
LEFT JOIN pharmacy_dispensing d ON d.prescription_id = p.prescription_id
WHERE d.dispense_id IS NULL

UNION ALL

SELECT 'admissions_without_discharge',
       COUNT(*)
FROM admissions_discharge
WHERE discharged_at IS NULL OR discharge_status <> 'Discharged'

UNION ALL

SELECT 'failed_or_other_payments',
       COUNT(*)
FROM payments
WHERE payment_status <> 'Success' OR payment_status IS NULL

UNION ALL

SELECT 'invalid_payment_amounts',
       COUNT(*)
FROM payments
WHERE amount IS NULL OR amount <= 0

UNION ALL

SELECT 'invalid_payment_references',
       COUNT(*)
FROM payments
WHERE transaction_reference IS NULL OR TRIM(transaction_reference) = ''

UNION ALL

SELECT 'orphan_payments',
       COUNT(*)
FROM payments p
LEFT JOIN bills b ON b.bill_id = p.bill_id
WHERE b.bill_id IS NULL

UNION ALL

SELECT 'duplicate_transaction_references',
       COUNT(*) - COUNT(DISTINCT transaction_reference)
FROM payments;
