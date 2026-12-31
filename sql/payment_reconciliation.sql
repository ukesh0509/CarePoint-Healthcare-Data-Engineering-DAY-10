/* Bill-level payment reconciliation.
   Successful payments are aggregated by bill_id before joining to bills.
*/
WITH successful_payments AS (
    SELECT
        bill_id,
        SUM(amount) AS successful_payment_amount,
        COUNT(*) AS successful_payment_count
    FROM payments
    WHERE payment_status = 'Success'
    GROUP BY bill_id
),
payment_issues AS (
    SELECT
        bill_id,
        SUM(CASE WHEN payment_status <> 'Success' OR payment_status IS NULL THEN 1 ELSE 0 END) AS failed_or_other_payment_count,
        SUM(CASE WHEN amount IS NULL OR amount <= 0 THEN 1 ELSE 0 END) AS invalid_payment_amount_count,
        SUM(CASE WHEN transaction_reference IS NULL OR TRIM(transaction_reference) = '' THEN 1 ELSE 0 END) AS invalid_reference_count
    FROM payments
    GROUP BY bill_id
)
SELECT
    b.bill_id,
    b.visit_id,
    b.net_amount AS bill_net_amount,
    COALESCE(sp.successful_payment_amount, 0) AS successful_payment_amount,
    b.net_amount - COALESCE(sp.successful_payment_amount, 0) AS payment_balance,
    COALESCE(sp.successful_payment_count, 0) AS successful_payment_count,
    COALESCE(pi.failed_or_other_payment_count, 0) AS failed_or_other_payment_count,
    COALESCE(pi.invalid_payment_amount_count, 0) AS invalid_payment_amount_count,
    COALESCE(pi.invalid_reference_count, 0) AS invalid_reference_count,
    CASE
        WHEN COALESCE(sp.successful_payment_amount, 0) = 0 THEN 'Unpaid'
        WHEN sp.successful_payment_amount < b.net_amount THEN 'Partially Paid'
        WHEN sp.successful_payment_amount = b.net_amount THEN 'Fully Paid'
        ELSE 'Overpaid'
    END AS payment_status
FROM bills b
LEFT JOIN successful_payments sp ON sp.bill_id = b.bill_id
LEFT JOIN payment_issues pi ON pi.bill_id = b.bill_id

UNION ALL

SELECT
    NULL AS bill_id,
    NULL AS visit_id,
    NULL AS bill_net_amount,
    p.amount AS successful_payment_amount,
    NULL AS payment_balance,
    1 AS successful_payment_count,
    CASE WHEN p.payment_status <> 'Success' OR p.payment_status IS NULL THEN 1 ELSE 0 END AS failed_or_other_payment_count,
    CASE WHEN p.amount IS NULL OR p.amount <= 0 THEN 1 ELSE 0 END AS invalid_payment_amount_count,
    CASE WHEN p.transaction_reference IS NULL OR TRIM(p.transaction_reference) = '' THEN 1 ELSE 0 END AS invalid_reference_count,
    'Orphan Payment' AS payment_status
FROM payments p
LEFT JOIN bills b ON b.bill_id = p.bill_id
WHERE b.bill_id IS NULL;
