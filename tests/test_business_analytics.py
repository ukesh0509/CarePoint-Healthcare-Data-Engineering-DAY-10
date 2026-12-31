from pathlib import Path

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


def test_business_kpis_are_database_derived():
    frame = pd.read_csv(REPORTS / "business_kpis.csv")
    assert set(frame["metric"]) == {
        "total_appointments",
        "total_completed_visits",
        "total_billed_net_amount",
        "total_successful_collections",
    }
    assert frame["value"].notna().all()


def test_department_scorecard_row_count_and_required_metrics():
    frame = pd.read_csv(REPORTS / "department_scorecard.csv")
    assert len(frame) == 7
    required = {
        "department_name",
        "appointments",
        "completed_visits",
        "average_waiting_minutes",
        "average_consultation_minutes",
        "laboratory_orders",
        "pending_laboratory_results",
        "average_lab_turnaround_minutes",
        "net_revenue",
        "discounts",
        "successful_collections",
    }
    assert required.issubset(frame.columns)
    assert frame["appointments"].ge(0).all()
    assert frame["net_revenue"].ge(0).all()
    assert frame["successful_collections"].ge(0).all()


def test_financial_totals_are_not_multiplication_doubled():
    kpis = pd.read_csv(REPORTS / "business_kpis.csv")
    values = dict(zip(kpis["metric"], kpis["value"]))
    scorecard = pd.read_csv(REPORTS / "department_scorecard.csv")

    assert values["total_billed_net_amount"] == pytest.approx(scorecard["net_revenue"].sum())
    assert values["total_successful_collections"] == pytest.approx(scorecard["successful_collections"].sum())
