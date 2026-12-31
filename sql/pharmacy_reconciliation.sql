/* Prescribed versus dispensed quantities.
   One prescription may have multiple dispensing records. Dispensing is
   aggregated before the prescription is categorized.
*/
WITH dispensing_by_prescription AS (
    SELECT
        prescription_id,
        SUM(dispensed_quantity) AS dispensed_quantity,
        COUNT(*) AS dispensing_record_count,
        SUM(CASE WHEN medicine_code IS NULL THEN 1 ELSE 0 END) AS missing_medicine_code_count,
        COUNT(DISTINCT medicine_code) AS distinct_medicine_code_count,
        MIN(medicine_code) AS first_dispensed_medicine_code,
        MAX(medicine_code) AS last_dispensed_medicine_code
    FROM pharmacy_dispensing
    GROUP BY prescription_id
)
SELECT
    p.prescription_id,
    p.visit_id,
    p.medicine_code AS prescribed_medicine_code,
    p.prescribed_quantity,
    d.dispensed_quantity,
    d.dispensing_record_count,
    COALESCE(d.dispensed_quantity, 0) - p.prescribed_quantity AS quantity_difference,
    CASE
        WHEN d.prescription_id IS NULL THEN 'Not Dispensed'
        WHEN d.distinct_medicine_code_count > 1
             OR (d.first_dispensed_medicine_code IS NOT NULL
                 AND d.first_dispensed_medicine_code <> p.medicine_code)
        THEN 'Medicine Mismatch'
        WHEN d.dispensed_quantity > p.prescribed_quantity THEN 'Excess Dispensed'
        WHEN d.dispensed_quantity = p.prescribed_quantity THEN 'Fully Dispensed'
        ELSE 'Partially Dispensed'
    END AS dispensing_status
FROM prescriptions p
LEFT JOIN dispensing_by_prescription d
    ON d.prescription_id = p.prescription_id

UNION ALL

SELECT
    NULL AS prescription_id,
    NULL AS visit_id,
    d.medicine_code AS dispensed_medicine_code,
    NULL AS prescribed_quantity,
    d.dispensed_quantity,
    1 AS dispensing_record_count,
    d.dispensed_quantity AS quantity_difference,
    'Unmatched' AS dispensing_status
FROM pharmacy_dispensing d
LEFT JOIN prescriptions p ON p.prescription_id = d.prescription_id
WHERE p.prescription_id IS NULL;
