"""Benchmark Mission G analytical queries before vs. after indexing."""

import sqlite3
import time
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt


BENCHMARK_QUERIES = [
    (
        "Q1_Daily_Appt_Volume",
        "Daily appointment volume by department & status",
        """
        SELECT d.department_name, a.status, DATE(a.appointment_datetime) AS appt_date, COUNT(*) AS cnt
        FROM Appointment a
        JOIN Department d ON a.department_id = d.department_id
        WHERE a.department_id = 'DEP002' AND a.status = 'COMPLETED'
        GROUP BY d.department_name, a.status, DATE(a.appointment_datetime);
        """,
    ),
    (
        "Q2_Patient_Revisit_CPK",
        "Patient revisit count using canonical_patient_key",
        """
        SELECT p.canonical_patient_key, COUNT(v.visit_id) AS visit_count
        FROM Patient p
        JOIN Visit v ON p.patient_id = v.patient_id
        WHERE p.canonical_patient_key = 'CPK000010'
        GROUP BY p.canonical_patient_key;
        """,
    ),
    (
        "Q3_Pending_Lab_Orders",
        "Pending lab orders filtered by status and ordered_at",
        """
        SELECT l.lab_order_id, l.test_code, l.ordered_at, v.department_id
        FROM Lab_Order l
        JOIN Visit v ON l.visit_id = v.visit_id
        WHERE l.lab_status = 'PENDING' AND l.ordered_at >= '2026-06-01 00:00:00';
        """,
    ),
    (
        "Q4_Rx_vs_Dispensing",
        "Prescribed vs dispensed quantity reconciliation",
        """
        SELECT p.prescription_id, p.prescribed_quantity, COALESCE(SUM(pd.dispensed_quantity), 0) AS dispensed_qty
        FROM Prescription p
        LEFT JOIN Pharmacy_Dispensing pd ON p.prescription_id = pd.prescription_id
        WHERE p.medicine_code = 'MED002'
        GROUP BY p.prescription_id, p.prescribed_quantity;
        """,
    ),
    (
        "Q5_Bill_Payment_Reconciliation",
        "Bill-to-payment reconciliation for unpaid/partial bills",
        """
        SELECT b.bill_id, b.net_amount, COALESCE(SUM(py.amount), 0) AS paid_amount
        FROM Bill b
        LEFT JOIN Payment py ON b.bill_id = py.bill_id AND py.payment_status = 'SUCCESS'
        WHERE b.bill_date BETWEEN '2026-06-01' AND '2026-06-30'
          AND b.bill_status IN ('ISSUED', 'PARTIALLY_PAID')
        GROUP BY b.bill_id, b.net_amount;
        """,
    ),
    (
        "Q6_Incremental_Watermark_Visits",
        "Incremental watermark extraction on Visit.updated_at",
        """
        SELECT visit_id, patient_id, department_id, visit_status, updated_at
        FROM Visit
        WHERE updated_at >= '2026-12-01 00:00:00'
        ORDER BY updated_at ASC;
        """,
    ),
]

INDEX_STATEMENTS = [
    # Unique business-key indexes (from sql/create_constraints.sql)
    "CREATE UNIQUE INDEX uq_department_id ON Department (department_id);",
    "CREATE UNIQUE INDEX uq_patient_id ON Patient (patient_id);",
    "CREATE UNIQUE INDEX uq_visit_id ON Visit (visit_id);",
    "CREATE UNIQUE INDEX uq_prescription_id ON Prescription (prescription_id);",
    "CREATE UNIQUE INDEX uq_bill_id ON Bill (bill_id);",
    # Secondary analytical & watermark indexes (from sql/create_indexes.sql)
    "CREATE INDEX idx_patient_canonical_key ON Patient (canonical_patient_key);",
    "CREATE INDEX idx_patient_updated_at ON Patient (updated_at);",
    "CREATE INDEX idx_appt_dept_status_dt ON Appointment (department_id, status, appointment_datetime);",
    "CREATE INDEX idx_appt_patient_dt ON Appointment (patient_id, appointment_datetime);",
    "CREATE INDEX idx_visit_patient_checkin ON Visit (patient_id, checkin_time);",
    "CREATE INDEX idx_visit_dept_checkin_status ON Visit (department_id, checkin_time, visit_status);",
    "CREATE INDEX idx_visit_updated_at ON Visit (updated_at);",
    "CREATE INDEX idx_lab_status_ordered ON Lab_Order (lab_status, ordered_at);",
    "CREATE INDEX idx_lab_visit_id ON Lab_Order (visit_id);",
    "CREATE INDEX idx_rx_medicine_dt ON Prescription (medicine_code, prescribed_at);",
    "CREATE INDEX idx_dispense_rx_id ON Pharmacy_Dispensing (prescription_id);",
    "CREATE INDEX idx_bill_date_status ON Bill (bill_date, bill_status);",
    "CREATE INDEX idx_payment_bill_status ON Payment (bill_id, payment_status);",
]


def load_cleaned_data(conn: sqlite3.Connection, cleaned_dir: Path) -> None:
    """Load Member 1 cleaned CSVs into warehouse tables."""
    mapping = {
        "Department": "department_master.csv",
        "Patient": "patient_master.csv",
        "Appointment": "appointments.csv",
        "Visit": "visits.csv",
        "Lab_Order": "lab_orders.csv",
        "Prescription": "prescriptions.csv",
        "Pharmacy_Dispensing": "pharmacy_dispensing.csv",
        "Admission": "admissions_discharge.csv",
        "Bill": "bills.csv",
        "Payment": "payments.csv",
    }
    for table, filename in mapping.items():
        df = pd.read_csv(cleaned_dir / filename)
        df.to_sql(table, conn, if_exists="replace", index=False)


def time_query(conn: sqlite3.Connection, sql: str, iterations: int = 30) -> tuple[float, str]:
    """Return average execution time in milliseconds and query plan summary."""
    cur = conn.cursor()
    plan_rows = cur.execute(f"EXPLAIN QUERY PLAN {sql}").fetchall()
    plan_str = " | ".join(str(r[-1]) for r in plan_rows)

    # Warm-up
    cur.execute(sql).fetchall()

    start = time.perf_counter()
    for _ in range(iterations):
        cur.execute(sql).fetchall()
    elapsed_ms = ((time.perf_counter() - start) / iterations) * 1000.0
    return round(elapsed_ms, 3), plan_str


def run_benchmark(cleaned_dir: Path = Path("data/cleaned"), reports_dir: Path = Path("reports")) -> pd.DataFrame:
    conn = sqlite3.connect(":memory:")
    load_cleaned_data(conn, cleaned_dir)

    before_results = {}
    for qid, desc, sql in BENCHMARK_QUERIES:
        ms, plan = time_query(conn, sql)
        before_results[qid] = (desc, ms, plan)

    for stmt in INDEX_STATEMENTS:
        conn.execute(stmt)
    conn.commit()

    rows = []
    for qid, desc, sql in BENCHMARK_QUERIES:
        after_ms, after_plan = time_query(conn, sql)
        _, before_ms, before_plan = before_results[qid]
        speedup = round(before_ms / after_ms, 2) if after_ms > 0 else 1.0
        rows.append({
            "query_id": qid,
            "description": desc,
            "before_index_ms": before_ms,
            "after_index_ms": after_ms,
            "speedup_factor": speedup,
            "plan_before": before_plan,
            "plan_after": after_plan,
        })

    conn.close()
    df = pd.DataFrame(rows)
    reports_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(reports_dir / "index_performance_benchmark.csv", index=False)

    # Save chart
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=180)
    x = range(len(df))
    w = 0.36
    ax.bar([i - w / 2 for i in x], df["before_index_ms"], width=w, label="Before Indexing", color="#C0392B")
    ax.bar([i + w / 2 for i in x], df["after_index_ms"], width=w, label="After Indexing", color="#1F618D")
    ax.set_xticks(list(x))
    ax.set_xticklabels(df["query_id"], rotation=20, ha="right", fontsize=8.5)
    ax.set_ylabel("Avg Execution Time (ms)")
    ax.set_title("CarePoint_Healthcare_DB — Query Execution Time Before vs. After Indexing")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.savefig(reports_dir / "index_performance_chart.png", dpi=180)
    plt.close(fig)

    # Save markdown report
    md_lines = [
        "# Index Performance Comparison Report",
        "",
        "**Environment:** Python 3.13 + SQLite B-Tree simulation over Member 1 cleaned datasets (`45,497` rows) mirroring `sql/create_indexes.sql`.",
        "",
        "| Query ID | Description | Before (ms) | After (ms) | Speedup | Plan Before | Plan After |",
        "|---|---|---:|---:|---:|---|---|",
    ]
    for _, r in df.iterrows():
        md_lines.append(
            f"| `{r['query_id']}` | {r['description']} | {r['before_index_ms']:.3f} | "
            f"{r['after_index_ms']:.3f} | **{r['speedup_factor']}x** | `{r['plan_before']}` | `{r['plan_after']}` |"
        )
    (reports_dir / "index_performance_comparison.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return df


if __name__ == "__main__":
    result = run_benchmark()
    print(result[["query_id", "before_index_ms", "after_index_ms", "speedup_factor"]].to_string(index=False))
