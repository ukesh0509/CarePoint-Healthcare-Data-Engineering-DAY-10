import os

import pandas as pd

from database import run_query


def get_departments():
    return run_query("""
        SELECT department_id, department_name
        FROM department_master
        WHERE active_flag = 1
        ORDER BY department_name
    """)


def get_kpis(start_date, end_date, department_ids):
    department_clause = ""
    params = {"start_date": start_date, "end_date": end_date}
    if department_ids:
        placeholders = ", ".join(f":department_{index}" for index in range(len(department_ids)))
        department_clause = f"AND a.department_id IN ({placeholders})"
        params.update({f"department_{index}": value for index, value in enumerate(department_ids)})

    query = f"""
        WITH filtered_appointments AS (
            SELECT *
            FROM appointments a
            WHERE DATE(a.appointment_datetime) BETWEEN :start_date AND :end_date
            {department_clause}
        ),
        visit_metrics AS (
            SELECT COUNT(*) AS completed_visits,
                   AVG(TIMESTAMPDIFF(MINUTE, v.checkin_time, v.consultation_start)) AS average_waiting_minutes
            FROM filtered_appointments a
            JOIN visits v ON v.appointment_id = a.appointment_id
        ),
        lab_metrics AS (
            SELECT COUNT(*) AS pending_laboratory_orders
            FROM filtered_appointments a
            JOIN visits v ON v.appointment_id = a.appointment_id
            JOIN lab_orders l ON l.visit_id = v.visit_id
            WHERE l.result_ready_at IS NULL
              AND l.ordered_at IS NOT NULL
              AND TIMESTAMPDIFF(
                  HOUR,
                  l.ordered_at,
                  NOW()
              ) > :lab_pending_threshold_hours
        ),
        bill_metrics AS (
            SELECT COALESCE(SUM(b.net_amount), 0) AS net_revenue
            FROM filtered_appointments a
            JOIN visits v ON v.appointment_id = a.appointment_id
            JOIN bills b ON b.visit_id = v.visit_id
        ),
        payment_metrics AS (
            SELECT COALESCE(SUM(p.amount), 0) AS successful_collections
            FROM filtered_appointments a
            JOIN visits v ON v.appointment_id = a.appointment_id
            JOIN bills b ON b.visit_id = v.visit_id
            JOIN payments p ON p.bill_id = b.bill_id
            WHERE p.payment_status = 'Success'
        ),
        admission_metrics AS (
            SELECT AVG(TIMESTAMPDIFF(MINUTE, ad.admitted_at, ad.discharged_at)) AS average_inpatient_stay_minutes
            FROM filtered_appointments a
            JOIN admissions_discharge ad ON ad.visit_id = (
                SELECT v.visit_id FROM visits v WHERE v.appointment_id = a.appointment_id LIMIT 1
            )
        )
        SELECT
            (SELECT COUNT(*) FROM filtered_appointments) AS total_appointments,
            vm.completed_visits,
            ROUND(100 * vm.completed_visits / NULLIF((SELECT COUNT(*) FROM filtered_appointments), 0), 2) AS conversion_rate,
            ROUND(100 * (SELECT COUNT(*) FROM filtered_appointments WHERE status IN ('Cancelled', 'No-Show')) /
                  NULLIF((SELECT COUNT(*) FROM filtered_appointments), 0), 2) AS no_show_cancellation_rate,
            vm.average_waiting_minutes,
            lm.pending_laboratory_orders,
            bm.net_revenue,
            pm.successful_collections,
            am.average_inpatient_stay_minutes
        FROM visit_metrics vm
        CROSS JOIN lab_metrics lm
        CROSS JOIN bill_metrics bm
        CROSS JOIN payment_metrics pm
        CROSS JOIN admission_metrics am
    """
    params["lab_pending_threshold_hours"] = int(os.getenv("LAB_PENDING_THRESHOLD_HOURS", "24"))
    return run_query(query, params)


def get_daily_appointments(start_date, end_date, department_ids):
    department_clause = ""
    params = {"start_date": start_date, "end_date": end_date}
    if department_ids:
        placeholders = ", ".join(f":department_{index}" for index in range(len(department_ids)))
        department_clause = f"AND a.department_id IN ({placeholders})"
        params.update({f"department_{index}": value for index, value in enumerate(department_ids)})
    return run_query(f"""
        SELECT DATE(a.appointment_datetime) AS appointment_date,
               d.department_name,
               COUNT(*) AS appointment_count
        FROM appointments a
        JOIN department_master d ON d.department_id = a.department_id
        WHERE DATE(a.appointment_datetime) BETWEEN :start_date AND :end_date
        {department_clause}
        GROUP BY DATE(a.appointment_datetime), d.department_name
        ORDER BY appointment_date
    """, params)


def get_daily_revenue(start_date, end_date, department_ids):
    department_clause = ""
    params = {"start_date": start_date, "end_date": end_date}
    if department_ids:
        placeholders = ", ".join(f":department_{index}" for index in range(len(department_ids)))
        department_clause = f"AND v.department_id IN ({placeholders})"
        params.update({f"department_{index}": value for index, value in enumerate(department_ids)})
    return run_query(f"""
        SELECT b.bill_date, d.department_name, SUM(b.net_amount) AS net_revenue
        FROM bills b
        JOIN visits v ON v.visit_id=b.visit_id
        JOIN department_master d ON d.department_id=v.department_id
        WHERE b.bill_date BETWEEN :start_date AND :end_date
        {department_clause}
        GROUP BY b.bill_date, d.department_name
        ORDER BY b.bill_date
    """, params)


def get_admissions(start_date, end_date, department_ids):
    department_clause = ""
    params = {"start_date": start_date, "end_date": end_date}
    if department_ids:
        placeholders = ", ".join(f":department_{index}" for index in range(len(department_ids)))
        department_clause = f"AND v.department_id IN ({placeholders})"
        params.update({f"department_{index}": value for index, value in enumerate(department_ids)})
    return run_query(f"""
        SELECT d.department_name, COUNT(*) AS admission_count
        FROM admissions_discharge ad
        JOIN visits v ON v.visit_id=ad.visit_id
        JOIN department_master d ON d.department_id=v.department_id
        WHERE DATE(ad.admitted_at) BETWEEN :start_date AND :end_date
        {department_clause}
        GROUP BY d.department_name
        ORDER BY d.department_name
    """, params)


def get_department_analytics(start_date, end_date, department_ids):
    department_clause = ""
    params = {"start_date": start_date, "end_date": end_date}
    if department_ids:
        placeholders = ", ".join(f":department_{index}" for index in range(len(department_ids)))
        department_clause = f"AND d.department_id IN ({placeholders})"
        params.update({f"department_{index}": value for index, value in enumerate(department_ids)})
    return run_query(f"""
        WITH appointment_metrics AS (
            SELECT department_id, COUNT(*) AS appointments
            FROM appointments
            WHERE DATE(appointment_datetime) BETWEEN :start_date AND :end_date
            {department_clause.replace("d.department_id", "department_id")}
            GROUP BY department_id
        ),
        visit_metrics AS (
            SELECT v.department_id, COUNT(*) AS completed_visits,
                   AVG(TIMESTAMPDIFF(MINUTE, v.checkin_time, v.consultation_start)) AS average_waiting_minutes,
                   AVG(TIMESTAMPDIFF(MINUTE, v.consultation_start, v.consultation_end)) AS average_consultation_minutes
            FROM visits v
            JOIN appointments a ON a.appointment_id = v.appointment_id
            WHERE DATE(a.appointment_datetime) BETWEEN :start_date AND :end_date
            {department_clause.replace("d.department_id", "v.department_id")}
            GROUP BY v.department_id
        ),
        lab_metrics AS (
            SELECT v.department_id, COUNT(*) AS laboratory_orders,
                   SUM(CASE WHEN l.result_ready_at IS NULL THEN 1 ELSE 0 END) AS pending_laboratory_orders,
                   AVG(TIMESTAMPDIFF(MINUTE, l.sample_collected_at, l.result_ready_at)) AS average_lab_turnaround_minutes
            FROM lab_orders l JOIN visits v ON v.visit_id=l.visit_id
            JOIN appointments a ON a.appointment_id=v.appointment_id
            WHERE DATE(a.appointment_datetime) BETWEEN :start_date AND :end_date
            {department_clause.replace("d.department_id", "v.department_id")}
            GROUP BY v.department_id
        ),
        bill_metrics AS (
            SELECT v.department_id, SUM(b.net_amount) AS net_revenue
            FROM bills b JOIN visits v ON v.visit_id=b.visit_id
            JOIN appointments a ON a.appointment_id=v.appointment_id
            WHERE DATE(a.appointment_datetime) BETWEEN :start_date AND :end_date
            {department_clause.replace("d.department_id", "v.department_id")}
            GROUP BY v.department_id
        ),
        payment_metrics AS (
            SELECT v.department_id, SUM(p.amount) AS successful_collections
            FROM payments p JOIN bills b ON b.bill_id=p.bill_id
            JOIN visits v ON v.visit_id=b.visit_id
            JOIN appointments a ON a.appointment_id=v.appointment_id
            WHERE p.payment_status='Success'
              AND DATE(a.appointment_datetime) BETWEEN :start_date AND :end_date
            {department_clause.replace("d.department_id", "v.department_id")}
            GROUP BY v.department_id
        )
        SELECT d.department_name,
               COALESCE(am.appointments,0) AS appointments,
               COALESCE(vm.completed_visits,0) AS completed_visits,
               vm.average_waiting_minutes,
               vm.average_consultation_minutes,
               COALESCE(lm.laboratory_orders,0) AS laboratory_orders,
               COALESCE(lm.pending_laboratory_orders,0) AS pending_laboratory_orders,
               lm.average_lab_turnaround_minutes,
               COALESCE(bm.net_revenue,0) AS net_revenue,
               COALESCE(pm.successful_collections,0) AS successful_collections
        FROM department_master d
        LEFT JOIN appointment_metrics am ON am.department_id=d.department_id
        LEFT JOIN visit_metrics vm ON vm.department_id=d.department_id
        LEFT JOIN lab_metrics lm ON lm.department_id=d.department_id
        LEFT JOIN bill_metrics bm ON bm.department_id=d.department_id
        LEFT JOIN payment_metrics pm ON pm.department_id=d.department_id
        WHERE 1=1 {department_clause}
        ORDER BY d.department_name
    """, params)


def get_patient_journey(limit=500):
    return run_query("""
        SELECT p.patient_id,
               a.appointment_id,
               d.department_name,
               a.status AS appointment_status,
               v.visit_status,
               CASE WHEN COUNT(l.lab_order_id) = 0 THEN 'No Lab Order'
                    WHEN SUM(CASE WHEN l.result_ready_at IS NULL THEN 1 ELSE 0 END) > 0 THEN 'Pending'
                    ELSE 'Completed' END AS lab_status,
               CASE WHEN COUNT(pr.prescription_id) = 0 THEN 'No Prescription'
                    WHEN COUNT(pd.dispense_id) = 0 THEN 'Not Dispensed'
                    ELSE 'Dispensed' END AS prescription_status,
               CASE WHEN COALESCE(SUM(CASE WHEN pay.payment_status = 'Success' THEN pay.amount ELSE 0 END), 0) = 0 THEN 'Unpaid'
                    ELSE 'Paid' END AS payment_status,
               CASE WHEN ad.admission_id IS NULL THEN 'No Admission'
                    WHEN ad.discharged_at IS NULL THEN 'Pending Discharge'
                    ELSE 'Discharged' END AS admission_status
        FROM appointments a
        JOIN patient_master p ON p.patient_id = a.patient_id
        JOIN department_master d ON d.department_id = a.department_id
        LEFT JOIN visits v ON v.appointment_id = a.appointment_id
        LEFT JOIN lab_orders l ON l.visit_id = v.visit_id
        LEFT JOIN prescriptions pr ON pr.visit_id = v.visit_id
        LEFT JOIN pharmacy_dispensing pd ON pd.prescription_id = pr.prescription_id
        LEFT JOIN bills b ON b.visit_id = v.visit_id
        LEFT JOIN payments pay ON pay.bill_id = b.bill_id
        LEFT JOIN admissions_discharge ad ON ad.visit_id = v.visit_id
        GROUP BY p.patient_id, a.appointment_id, d.department_name, a.status,
                 v.visit_status, ad.admission_id, ad.discharged_at
        ORDER BY a.appointment_datetime DESC
        LIMIT :limit
    """, {"limit": limit})


def get_payment_reconciliation():
    return run_query("""
        SELECT b.bill_id, b.visit_id, b.net_amount AS bill_net_amount,
               COALESCE(SUM(CASE WHEN p.payment_status = 'Success' THEN p.amount ELSE 0 END), 0) AS successful_payment_amount,
               CASE
                   WHEN COALESCE(SUM(CASE WHEN p.payment_status = 'Success' THEN p.amount ELSE 0 END), 0) = 0 THEN 'Unpaid'
                   WHEN SUM(CASE WHEN p.payment_status = 'Success' THEN p.amount ELSE 0 END) < b.net_amount THEN 'Partially Paid'
                   WHEN SUM(CASE WHEN p.payment_status = 'Success' THEN p.amount ELSE 0 END) = b.net_amount THEN 'Fully Paid'
                   ELSE 'Overpaid'
               END AS payment_status
        FROM bills b
        LEFT JOIN payments p ON p.bill_id = b.bill_id
        GROUP BY b.bill_id, b.visit_id, b.net_amount
        ORDER BY b.bill_id
    """)


def get_pharmacy_reconciliation():
    return run_query("""
        SELECT p.medicine_code,
               SUM(p.prescribed_quantity) AS prescribed_quantity,
               COALESCE(SUM(d.dispensed_quantity), 0) AS dispensed_quantity,
               SUM(COALESCE(d.dispensed_quantity, 0)) - SUM(p.prescribed_quantity) AS quantity_difference
        FROM prescriptions p
        LEFT JOIN (
            SELECT prescription_id, SUM(dispensed_quantity) AS dispensed_quantity
            FROM pharmacy_dispensing GROUP BY prescription_id
        ) d ON d.prescription_id = p.prescription_id
        GROUP BY p.medicine_code
        ORDER BY p.medicine_code
    """)


def get_data_quality():
    return run_query("""
        SELECT 'Appointments without visits' AS issue, COUNT(*) AS issue_count
        FROM appointments a LEFT JOIN visits v ON v.appointment_id=a.appointment_id
        WHERE v.visit_id IS NULL
        UNION ALL
        SELECT 'Visits without bills', COUNT(*) FROM visits v
        LEFT JOIN bills b ON b.visit_id=v.visit_id WHERE b.bill_id IS NULL
        UNION ALL
        SELECT 'Missing lab results', COUNT(*) FROM lab_orders WHERE result_ready_at IS NULL
        UNION ALL
        SELECT 'Prescriptions without dispensing', COUNT(*) FROM prescriptions p
        LEFT JOIN pharmacy_dispensing d ON d.prescription_id=p.prescription_id
        WHERE d.dispense_id IS NULL
        UNION ALL
        SELECT 'Admissions without discharge', COUNT(*) FROM admissions_discharge
        WHERE discharged_at IS NULL
    """)
