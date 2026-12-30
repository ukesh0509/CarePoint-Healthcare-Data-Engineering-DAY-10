"""Generate high-resolution ER Diagram (docs/erd.png) for CarePoint_Healthcare_DB."""

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches


def draw_entity(ax, x, y, w, h, title, fields, header_color="#1B4F72", fill_color="#F8F9F9"):
    """Draw a database entity box with header and field list."""
    # Outer box
    box = mpatches.FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.15",
        linewidth=1.4, edgecolor=header_color, facecolor=fill_color, zorder=3
    )
    ax.add_patch(box)

    # Header bar
    header_h = 0.42
    header = mpatches.FancyBboxPatch(
        (x, y + h - header_h), w, header_h,
        boxstyle="round,pad=0.02,rounding_size=0.15",
        linewidth=1.4, edgecolor=header_color, facecolor=header_color, zorder=4
    )
    ax.add_patch(header)
    ax.text(
        x + w / 2, y + h - header_h / 2, title,
        color="white", fontsize=9.5, fontweight="bold", ha="center", va="center", zorder=5
    )

    # Fields
    start_y = y + h - header_h - 0.22
    step_y = 0.24
    for i, field in enumerate(fields):
        fy = start_y - i * step_y
        weight = "bold" if field.startswith(("PK ", "FK ", "UK ")) else "normal"
        color = "#117A65" if field.startswith("PK ") else ("#922B21" if field.startswith("FK ") else "#212F3D")
        ax.text(x + 0.12, fy, field, color=color, fontsize=7.5, fontweight=weight, va="center", zorder=5)


def connect(ax, p1, p2, label="", color="#566573", rad=0.0):
    """Draw a relationship arrow between two points."""
    ax.annotate(
        "", xy=p2, xytext=p1,
        arrowprops=dict(
            arrowstyle="-|>", color=color, lw=1.3,
            connectionstyle=f"arc3,rad={rad}", shrinkA=4, shrinkB=4
        ),
        zorder=2
    )
    if label:
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        ax.text(
            mx, my + 0.12, label, fontsize=7, color="#1F618D",
            fontweight="bold", ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.85),
            zorder=6
        )


def generate_erd(output_path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(20, 13), dpi=220)
    ax.set_xlim(0, 20)
    ax.set_ylim(0, 13)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")

    # Title banner
    ax.text(
        10, 12.6, "CarePoint_Healthcare_DB — Entity Relationship Diagram (MySQL 8.0)",
        fontsize=16, fontweight="bold", ha="center", va="center", color="#154360"
    )
    ax.text(
        10, 12.22,
        "11 Core Business Tables + Patient_Cross_Reference + ETL_Run_Control | Surrogate PKs (*_sk) & Natural Key Constraints",
        fontsize=9.5, ha="center", va="center", color="#566573"
    )

    # Row 1: Dimensions & Identity
    draw_entity(ax, 0.5, 9.2, 3.4, 2.5, "Department", [
        "PK department_sk (BIGINT)",
        "UK department_id (VARCHAR)",
        "   department_name",
        "   department_type",
        "   active_flag (CHAR 1)",
        "   batch_id, updated_at"
    ], header_color="#1B4F72")

    draw_entity(ax, 4.6, 9.2, 3.5, 2.5, "Doctor", [
        "PK doctor_sk (BIGINT)",
        "UK doctor_id (VARCHAR)",
        "   doctor_name_token",
        "FK primary_department_id",
        "   specialization, active_flag",
        "   batch_id, updated_at"
    ], header_color="#1B4F72")

    draw_entity(ax, 8.9, 8.9, 4.0, 2.8, "Patient", [
        "PK patient_sk (BIGINT)",
        "UK patient_id, source_system",
        "   canonical_patient_key (CPK)",
        "   name_token, dob, gender_code",
        "   phone_token, city",
        "   registration_date, updated_at",
        "   batch_id, classification"
    ], header_color="#117864")

    draw_entity(ax, 13.8, 9.1, 4.2, 2.6, "Patient_Cross_Reference", [
        "PK xref_sk (BIGINT)",
        "UK source_system + source_patient_id",
        "   canonical_patient_key",
        "   match_status, match_rule",
        "   confidence_level, exception_reason",
        "   batch_id, processing_timestamp"
    ], header_color="#5B2C6F")

    # Row 2: Core Clinical Journey
    draw_entity(ax, 1.2, 5.2, 3.8, 2.9, "Appointment", [
        "PK appointment_sk (BIGINT)",
        "UK appointment_id (VARCHAR)",
        "FK patient_id -> Patient",
        "FK department_id -> Department",
        "FK doctor_id -> Doctor",
        "   appointment_datetime",
        "   status, source_system, updated_at"
    ], header_color="#2874A6")

    draw_entity(ax, 6.2, 5.0, 4.1, 3.1, "Visit", [
        "PK visit_sk (BIGINT)",
        "UK visit_id (VARCHAR)",
        "FK appointment_id (NULL walk-in)",
        "FK patient_id -> Patient",
        "FK department_id -> Department",
        "   checkin_time, consultation_start",
        "   consultation_end, visit_status",
        "   source_system, updated_at"
    ], header_color="#2874A6")

    draw_entity(ax, 11.6, 5.2, 3.9, 2.9, "Admission", [
        "PK admission_sk (BIGINT)",
        "UK admission_id (VARCHAR)",
        "FK patient_id -> Patient",
        "FK visit_id -> Visit",
        "   ward_id, admitted_at",
        "   discharged_at, discharge_status",
        "   batch_id, updated_at"
    ], header_color="#2874A6")

    draw_entity(ax, 16.0, 5.4, 3.5, 2.7, "ETL_Run_Control", [
        "PK run_id (BIGINT)",
        "UK batch_id + source_name",
        "   load_mode (FULL/INCR)",
        "   status (SUCCESS/FAILED)",
        "   rows_read, inserted, updated",
        "   rejected, watermark_value"
    ], header_color="#424949")

    # Row 3: Downstream Orders, Pharmacy & Finance
    draw_entity(ax, 0.5, 0.9, 3.7, 2.9, "Lab_Order", [
        "PK lab_order_sk (BIGINT)",
        "UK lab_order_id (VARCHAR)",
        "FK visit_id -> Visit",
        "   test_code, ordered_at",
        "   sample_collected_at",
        "   result_ready_at, lab_status",
        "   batch_id, updated_at"
    ], header_color="#7D6608")

    draw_entity(ax, 4.7, 1.0, 3.6, 2.8, "Prescription", [
        "PK prescription_sk (BIGINT)",
        "UK prescription_id (VARCHAR)",
        "FK visit_id -> Visit",
        "   medicine_code",
        "   prescribed_quantity (>0)",
        "   prescribed_at, status"
    ], header_color="#7D6608")

    draw_entity(ax, 8.8, 1.0, 3.7, 2.8, "Pharmacy_Dispensing", [
        "PK dispense_sk (BIGINT)",
        "UK dispense_id (VARCHAR)",
        "FK prescription_id -> Prescription",
        "   medicine_code",
        "   dispensed_quantity (>0)",
        "   dispensed_at, dispense_status"
    ], header_color="#7D6608")

    draw_entity(ax, 13.0, 0.9, 3.3, 2.9, "Bill", [
        "PK bill_sk (BIGINT)",
        "UK bill_id (VARCHAR)",
        "FK visit_id -> Visit",
        "   bill_date, consultation_charge",
        "   lab_charge, pharmacy_charge",
        "   discount, net_amount, bill_status"
    ], header_color="#922B21")

    draw_entity(ax, 16.7, 0.9, 3.0, 2.9, "Payment", [
        "PK payment_sk (BIGINT)",
        "UK payment_id (VARCHAR)",
        "FK bill_id -> Bill",
        "   payment_datetime, amount",
        "   payment_mode, payment_status",
        "UK transaction_reference"
    ], header_color="#922B21")

    # Relationships
    connect(ax, (3.9, 10.4), (4.6, 10.4), "1:N")           # Department -> Doctor
    connect(ax, (2.2, 9.2), (2.2, 8.1), "1:N")             # Department -> Appointment
    connect(ax, (3.2, 9.2), (6.5, 8.1), "1:N", rad=-0.08)  # Department -> Visit
    connect(ax, (6.3, 9.2), (3.8, 8.1), "1:N")             # Doctor -> Appointment
    connect(ax, (9.4, 8.9), (4.8, 8.1), "1:N")             # Patient -> Appointment
    connect(ax, (10.5, 8.9), (8.6, 8.1), "1:N")            # Patient -> Visit
    connect(ax, (12.0, 8.9), (13.2, 8.1), "1:N")           # Patient -> Admission
    connect(ax, (12.9, 10.4), (13.8, 10.4), "1:1")         # Patient <-> Patient_Cross_Reference

    connect(ax, (5.0, 6.6), (6.2, 6.6), "0..1:1")          # Appointment -> Visit
    connect(ax, (10.3, 6.6), (11.6, 6.6), "1:N")           # Visit -> Admission

    connect(ax, (6.8, 5.0), (2.4, 3.8), "1:N")             # Visit -> Lab_Order
    connect(ax, (7.6, 5.0), (6.5, 3.8), "1:N")             # Visit -> Prescription
    connect(ax, (9.4, 5.0), (14.4, 3.8), "1:N")            # Visit -> Bill

    connect(ax, (8.3, 2.4), (8.8, 2.4), "1:N")             # Prescription -> Pharmacy_Dispensing
    connect(ax, (16.3, 2.4), (16.7, 2.4), "1:N")           # Bill -> Payment

    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    plt.savefig(output_path, dpi=220, bbox_inches="tight")
    plt.close(fig)
    return output_path


if __name__ == "__main__":
    out = generate_erd(Path("docs/erd.png"))
    print(f"Generated ERD at {out}")
