from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


def test_patient_journey_report_preserves_appointments_without_visits():
    frame = pd.read_csv(REPORTS / "patient_journey.csv")
    assert len(frame) == 995
    assert frame["appointment_visit_status"].eq("Appointment Without Visit").sum() == 206
    assert frame["visit_id"].isna().sum() == 206


def test_patient_journey_duration_calculations():
    frame = pd.read_csv(REPORTS / "patient_journey.csv")
    linked = frame.dropna(subset=["checkin_time", "consultation_start"])
    assert (linked["waiting_time_minutes"] >= 0).all()

    linked = frame.dropna(subset=["consultation_start", "consultation_end"])
    assert (linked["consultation_duration_minutes"] >= 0).all()


def test_data_quality_counts_match_expected_clean_pack():
    frame = pd.read_csv(REPORTS / "data_quality_report.csv")
    metrics = dict(zip(frame["metric_name"], frame["metric_count"]))

    assert metrics["appointments_without_visits"] == 206
    assert metrics["visits_without_bills"] == 0
    assert metrics["missing_lab_results"] == 0
    assert metrics["prescriptions_without_dispensing"] == 0
    assert metrics["admissions_without_discharge"] == 0
    assert metrics["orphan_payments"] == 0
    assert metrics["duplicate_transaction_references"] == 0


def test_pharmacy_reconciliation_statuses_and_quantity_difference():
    frame = pd.read_csv(REPORTS / "pharmacy_reconciliation_report.csv")
    assert len(frame) == 767
    assert (frame["quantity_difference"] == frame["dispensed_quantity"] - frame["prescribed_quantity"]).all()
    assert set(frame["dispensing_status"]).issubset({
        "Fully Dispensed",
        "Partially Dispensed",
        "Excess Dispensed",
        "Not Dispensed",
        "Unmatched",
        "Medicine Mismatch",
    })


def test_payment_reconciliation_uses_successful_amounts_only():
    frame = pd.read_csv(REPORTS / "payment_reconciliation_report.csv")
    bill_rows = frame.dropna(subset=["bill_id"])
    assert len(bill_rows) == 789
    assert (bill_rows["payment_balance"] == bill_rows["bill_net_amount"] - bill_rows["successful_payment_amount"]).all()
    assert set(bill_rows["payment_status"]).issubset({
        "Unpaid",
        "Partially Paid",
        "Fully Paid",
        "Overpaid",
    })
