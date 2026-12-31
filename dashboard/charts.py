import plotly.express as px


def empty_chart(title):
    return px.scatter(title=title).update_layout(
        annotations=[{"text": "No data available", "showarrow": False}],
        height=360,
    )


def appointment_trend(frame):
    if frame.empty:
        return empty_chart("Daily appointment trend")
    return px.line(frame, x="appointment_date", y="appointment_count", color="department_name",
                   markers=True, title="Daily appointment trend")


def department_comparison(frame):
    if frame.empty:
        return empty_chart("Department appointment comparison")
    return px.bar(frame, x="department_name", y="appointments", title="Department appointment comparison")


def laboratory_chart(frame):
    if frame.empty:
        return empty_chart("Laboratory performance")
    return px.bar(frame, x="department_name", y=["laboratory_orders", "pending_laboratory_orders"],
                  barmode="group", title="Laboratory performance")


def pharmacy_chart(frame):
    if frame.empty:
        return empty_chart("Pharmacy reconciliation")
    return px.bar(frame, x="medicine_code", y=["prescribed_quantity", "dispensed_quantity"],
                  barmode="group", title="Prescribed versus dispensed quantities")


def financial_trend(frame):
    if frame.empty:
        return empty_chart("Daily revenue")
    return px.line(frame, x="bill_date", y="net_revenue", color="department_name",
                   markers=True, title="Daily net revenue")


def payment_status_chart(frame):
    if frame.empty:
        return empty_chart("Payment status")
    counts = frame.groupby("payment_status", as_index=False).size()
    return px.pie(counts, names="payment_status", values="size", title="Payment reconciliation")


def admission_chart(frame):
    if frame.empty:
        return empty_chart("Admission distribution")
    return px.bar(frame, x="department_name", y="admission_count", title="Admission distribution")
