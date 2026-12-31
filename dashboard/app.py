import sys
from pathlib import Path

import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from charts import admission_chart, appointment_trend, department_comparison, financial_trend, laboratory_chart, payment_status_chart, pharmacy_chart
from queries import (
    get_daily_appointments,
    get_daily_revenue,
    get_admissions,
    get_data_quality,
    get_department_analytics,
    get_departments,
    get_kpis,
    get_patient_journey,
    get_payment_reconciliation,
    get_pharmacy_reconciliation,
)


st.set_page_config(page_title="CAREPOINT – Healthcare Operations Intelligence",
                   page_icon="🏥", layout="wide")

st.markdown("""
<style>
.main {background:#f4f7fb;}
section[data-testid="stMain"] > div {
    max-width:1600px !important;
    width:100% !important;
    padding-left:3rem !important;
    padding-right:3rem !important;
}
h1 {
    font-size:2.25rem !important;
    white-space:nowrap;
}
div[data-testid="stMetric"] {
    background:#ffffff;
    padding:16px;
    border-radius:10px;
    border:1px solid #dce6f2;
}
div[data-testid="stMetric"] [data-testid="stMetricLabel"] p {
    color:#45627a !important;
    font-weight:600;
}
div[data-testid="stMetric"] [data-testid="stMetricValue"] div {
    color:#123d63 !important;
    font-weight:700;
}
h1,h2,h3 {color:#123d63;}
</style>
""", unsafe_allow_html=True)

st.title("CAREPOINT – Healthcare Operations Intelligence")
st.caption("Patient Journey | Hospital Operations | Financial Reconciliation")

try:
    departments = get_departments()
except RuntimeError as error:
    st.error(f"Database unavailable: {error}")
    st.info("Check dashboard/.env or the project .env configuration and confirm MySQL is running.")
    st.stop()

department_names = ["All departments"] + departments["department_name"].tolist()
department_name = st.sidebar.selectbox("Department", department_names)
start_date = st.sidebar.date_input("Start date", value=pd.Timestamp("2026-01-01").date())
end_date = st.sidebar.date_input("End date", value=pd.Timestamp("2026-12-31").date())

department_ids = []
if department_name != "All departments":
    department_ids = departments.loc[
        departments["department_name"].eq(department_name), "department_id"
    ].tolist()

if start_date > end_date:
    st.error("Start date must be on or before end date.")
    st.stop()

try:
    kpis = get_kpis(start_date, end_date, department_ids)
    daily = get_daily_appointments(start_date, end_date, department_ids)
    department = get_department_analytics(start_date, end_date, department_ids)
    daily_revenue = get_daily_revenue(start_date, end_date, department_ids)
    admissions = get_admissions(start_date, end_date, department_ids)
except RuntimeError as error:
    st.error(f"Unable to load dashboard data: {error}")
    st.stop()

kpi = kpis.iloc[0] if not kpis.empty else pd.Series(dtype=float)

def formatted_metric(column, suffix="", decimals=1, thousands=False):
    value = kpi.get(column)
    if value is None or pd.isna(value):
        value = 0
    pattern = ",.2f" if thousands else f".{decimals}f"
    return f"{float(value):{pattern}}{suffix}"

cards = [
    ("Total appointments", kpi.get("total_appointments", 0)),
    ("Completed visits", kpi.get("completed_visits", 0)),
    ("Appointment conversion", formatted_metric("conversion_rate", "%")),
    ("No-show/cancellation", formatted_metric("no_show_cancellation_rate", "%")),
    ("Average waiting", formatted_metric("average_waiting_minutes", " min")),
    ("Pending laboratory", kpi.get("pending_laboratory_orders", 0)),
    ("Net revenue", formatted_metric("net_revenue", thousands=True)),
    ("Successful collections", formatted_metric("successful_collections", thousands=True)),
    ("Average inpatient stay", formatted_metric("average_inpatient_stay_minutes", " min")),
]

columns = st.columns(3)
for index, (label, value) in enumerate(cards):
    columns[index % 3].metric(label, value)

st.subheader("Operational analytics")
left, right = st.columns(2)
left.plotly_chart(appointment_trend(daily), use_container_width=True)
right.plotly_chart(department_comparison(department), use_container_width=True)

left, right = st.columns(2)
left.plotly_chart(laboratory_chart(department), use_container_width=True)
right.plotly_chart(pharmacy_chart(get_pharmacy_reconciliation()), use_container_width=True)

left, right = st.columns(2)
left.plotly_chart(financial_trend(daily_revenue), use_container_width=True)
right.plotly_chart(admission_chart(admissions), use_container_width=True)

st.subheader("Financial and reconciliation analytics")
payment = get_payment_reconciliation()
left, right = st.columns(2)
left.plotly_chart(payment_status_chart(payment), use_container_width=True)
right.dataframe(payment, use_container_width=True, hide_index=True)

st.subheader("Department operational scorecard")
st.dataframe(department, use_container_width=True, hide_index=True)

st.subheader("Patient journey")
journey = get_patient_journey()
search = st.text_input("Search patient or appointment ID")
if search:
    journey = journey[
        journey["patient_id"].astype(str).str.contains(search, case=False, na=False)
        | journey["appointment_id"].astype(str).str.contains(search, case=False, na=False)
    ]
st.dataframe(journey, use_container_width=True, hide_index=True)
st.download_button("Download patient journey", journey.to_csv(index=False),
                   "patient_journey_dashboard.csv", "text/csv")

st.subheader("Data quality and freshness")
quality = get_data_quality()
st.dataframe(quality, use_container_width=True, hide_index=True)
st.caption("Last successful database query: current session. ETL run-control tables are not present in the current schema.")
