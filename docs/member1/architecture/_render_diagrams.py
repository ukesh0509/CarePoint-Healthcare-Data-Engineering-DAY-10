"""Render the 4 Member 1 architecture diagrams as crisp SVG and PNG (via headless Chrome).

Produces offline, reproducible, publication-grade vector diagrams aligned strictly
with the implemented Member 1 modules and Mermaid (.mmd) source files.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
CHROME_PATHS = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def _svg_header(w: int, h: int, title: str, subtitle: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Segoe UI, Arial, sans-serif">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>
    </marker>
    <marker id="arrowTeal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#0F766E"/>
    </marker>
    <marker id="arrowRed" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#B91C1C"/>
    </marker>
    <marker id="arrowAmber" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#B45309"/>
    </marker>
    <filter id="shadow" x="-5%" y="-5%" width="112%" height="116%">
      <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#0F172A" flood-opacity="0.10"/>
    </filter>
  </defs>
  <rect width="{w}" height="{h}" fill="#F8FAFC"/>
  <rect x="0" y="0" width="{w}" height="74" fill="#0F2A44"/>
  <text x="34" y="34" fill="#FFFFFF" font-size="22" font-weight="700">{title}</text>
  <text x="34" y="57" fill="#BAE6FD" font-size="13">{subtitle}</text>
"""


def _box(
    x: int, y: int, w: int, h: int,
    title: str, lines: list[str],
    fill: str = "#FFFFFF", stroke: str = "#0F2A44",
    title_fill: str = "#0F2A44", text_fill: str = "#334155",
    header_bar: str | None = None, rx: int = 8,
    title_size: int = 13, line_size: int = 11,
) -> str:
    parts = [f'  <g filter="url(#shadow)">']
    parts.append(f'    <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1.8"/>')
    if header_bar:
        parts.append(f'    <rect x="{x}" y="{y}" width="{w}" height="28" rx="{rx}" fill="{header_bar}"/>')
        parts.append(f'    <rect x="{x}" y="{y+18}" width="{w}" height="10" fill="{header_bar}"/>')
        parts.append(f'    <text x="{x + w/2}" y="{y + 19}" text-anchor="middle" fill="#FFFFFF" font-size="{title_size}" font-weight="700">{title}</text>')
        ly = y + 48
    else:
        parts.append(f'    <text x="{x + w/2}" y="{y + 24}" text-anchor="middle" fill="{title_fill}" font-size="{title_size}" font-weight="700">{title}</text>')
        ly = y + 44
    for line in lines:
        parts.append(f'    <text x="{x + w/2}" y="{ly}" text-anchor="middle" fill="{text_fill}" font-size="{line_size}">{line}</text>')
        ly += 16
    parts.append('  </g>')
    return "\n".join(parts)


def _arrow(x1: int, y1: int, x2: int, y2: int, color: str = "#334155", marker: str = "arrow", dashed: bool = False, label: str = "", lx: int = 0, ly: int = 0) -> str:
    dash = ' stroke-dasharray="6,4"' if dashed else ""
    out = f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2"{dash} marker-end="url(#{marker})"/>'
    if label:
        out += f'\n  <rect x="{lx-22}" y="{ly-11}" width="44" height="16" rx="4" fill="#FFFFFF" stroke="{color}" stroke-width="0.8"/>'
        out += f'\n  <text x="{lx}" y="{ly+1}" text-anchor="middle" fill="{color}" font-size="10" font-weight="700">{label}</text>'
    return out


def _poly_arrow(points: str, color: str = "#334155", marker: str = "arrow", dashed: bool = False) -> str:
    dash = ' stroke-dasharray="6,4"' if dashed else ""
    return f'  <polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"{dash} marker-end="url(#{marker})"/>'


def _footer(w: int, h: int, text: str) -> str:
    return f'  <text x="{w - 28}" y="{h - 14}" text-anchor="end" fill="#64748B" font-size="10.5">{text}</text>\n</svg>\n'


def build_diagram1() -> str:
    w, h = 1360, 740
    parts = [
        _svg_header(
            w, h,
            "Diagram 1 — Member 1 Data Engineering Architecture",
            "CarePoint Healthcare Data Engineering Day 10  |  Siddiq (day10/siddiq)  |  End-to-End Synthetic Data, Profiling, Identity & Cleaning Architecture",
        )
    ]
    # Lane backgrounds
    parts.append('  <rect x="24" y="96" width="1312" height="120" rx="10" fill="#EFF6FF" stroke="#BFDBFE" stroke-width="1"/>')
    parts.append('  <text x="40" y="116" fill="#1E40AF" font-size="11" font-weight="700">STAGE 1  |  CONFIGURATION &amp; SYNTHETIC SOURCE GENERATION</text>')
    parts.append('  <rect x="24" y="232" width="1312" height="218" rx="10" fill="#F0FDFA" stroke="#99F6E4" stroke-width="1"/>')
    parts.append('  <text x="40" y="252" fill="#0F766E" font-size="11" font-weight="700">STAGE 2  |  CORE MEMBER 1 PROCESSING MODULES (src/)</text>')
    parts.append('  <rect x="24" y="466" width="1312" height="226" rx="10" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="1"/>')
    parts.append('  <text x="40" y="486" fill="#334155" font-size="11" font-weight="700">STAGE 3  |  CLEANED, QUARANTINED, IDENTITY &amp; DISCOVERY OUTPUTS  →  TEAM HANDOFF</text>')

    # Stage 1 boxes
    parts.append(_box(48, 128, 280, 72, "config/member1_config.yaml", ["Seed: 20261210  |  Batch ID &amp; Cutoff", "Min Row Targets, Thresholds, Vocabularies"], header_bar="#1E3A8A"))
    parts.append(_box(392, 128, 320, 72, "src/data_generator.py", ["10 Synthetic PII-Free Healthcare CSVs", "Controlled DQ Issues &amp; Incident Scenarios"], header_bar="#0F2A44"))
    parts.append(_box(778, 128, 310, 72, "data/raw/  (10 Raw CSV Datasets)", ["patient_master, appointments, visits, lab_orders", "prescriptions, dispensing, bills, payments, adm, dept"], header_bar="#0D9488"))
    parts.append(_box(1140, 128, 174, 72, "SHA-256 Guard", ["Pre &amp; Post Pipeline", "Hash Check: Immutable"], fill="#FEF3C7", stroke="#B45309", title_fill="#92400E"))

    # Stage 2 boxes
    parts.append(_box(48, 272, 360, 152, "src/profiling.py (Read-Only)", [
        "• Loads all 10 raw CSVs (dtype=str)",
        "• Schema &amp; semantic type inference",
        "• Null counts &amp; percentages per column",
        "• Exact &amp; business-key duplicate checks",
        "• FK / medicine mismatch / inactive dept",
        "• Financial, qty &amp; date anomaly counts",
    ], header_bar="#0369A1"))

    parts.append(_box(476, 272, 390, 152, "src/patient_identity.py (MDM)", [
        "• Normalizes synthetic IDs, DOB, gender",
        "• Consolidates exact source duplicates",
        "• Cross-system ID collision guard (Card 13)",
        "• Rule 1: Never merge on name_token alone",
        "• Exact 4-attr match → shared CPK######",
        "• Uncertain partial match → UNRESOLVED",
    ], header_bar="#0F766E"))

    parts.append(_box(934, 272, 380, 152, "src/cleaning.py (5-Bucket DQ)", [
        "• Column, ID, ISO timestamp, status norms",
        "• FK integrity &amp; chronology (Card 19)",
        "• Pharmacy mismatch check (Card 16)",
        "• Bill total check &amp; revision (Card 18)",
        "• Payment dup &amp; orphan check (Card 15)",
        "• Mutually exclusive classification",
    ], header_bar="#0F2A44"))

    # Stage 3 boxes
    parts.append(_box(48, 504, 280, 162, "reports/  (Discovery CSVs)", [
        "• source_profile.csv",
        "• source_profile_summary.csv",
        "• duplicate_report.csv",
        "• null_analysis.csv",
        "• invalid_reference_report.csv",
        "• source_to_target_mapping.csv",
        "• data_dictionary.csv",
    ], header_bar="#0369A1", line_size=10.8))

    parts.append(_box(360, 504, 272, 162, "Identity Outputs", [
        "• patient_cross_reference.csv",
        "  (data/cleaned/ &amp; reports/)",
        "• identity_match_report.csv",
        "• identity_exceptions.csv",
        "• identity_resolution_summary.csv",
        "• Traceable CPK###### lineage",
    ], header_bar="#0F766E", line_size=10.8))

    parts.append(_box(664, 504, 224, 162, "data/cleaned/  (10+1 CSVs)", [
        "ACCEPTED &amp; CORRECTED rows",
        "Unique PKs &amp; canonical IDs",
        "ISO YYYY-MM-DD HH:MM:SS",
        "Canonical status codes",
        "canonical_patient_key linked",
        "dq_warnings preserved",
    ], header_bar="#15803D", line_size=10.8))

    parts.append(_box(918, 504, 214, 162, "data/quarantine/", [
        "QUARANTINED, UNRESOLVED",
        "&amp; REJECTED records",
        "Per-dataset *_quarantine.csv",
        "+ all_quarantined_records.csv",
        "Reason, rule, batch_id,",
        "timestamp &amp; raw JSON payload",
    ], header_bar="#B91C1C", line_size=10.8))

    parts.append(_box(1162, 504, 152, 162, "Team Handoff", [
        "Member 2:",
        "MySQL Warehouse",
        "Member 3:",
        "ETL Pipeline",
        "Member 4:",
        "Journey &amp; BI",
        "cleaning_summary",
    ], header_bar="#475569", line_size=10.5))

    # Arrows Stage 1
    parts.append(_arrow(328, 164, 392, 164))
    parts.append(_arrow(712, 164, 778, 164))
    parts.append(_arrow(1088, 164, 1140, 164, color="#B45309", marker="arrowAmber"))

    # Raw -> Stage 2
    parts.append(_poly_arrow("933,200 933,218 228,218 228,272", color="#0F766E", marker="arrowTeal"))
    parts.append(_poly_arrow("933,200 933,218 671,218 671,272", color="#0F766E", marker="arrowTeal"))
    parts.append(_poly_arrow("933,200 933,218 1124,218 1124,272", color="#0F766E", marker="arrowTeal"))

    # Identity -> Cleaning feed
    parts.append(_arrow(866, 348, 934, 348, color="#0F766E", marker="arrowTeal"))

    # Stage 2 -> Stage 3 (routed cleanly without crossing lane headers)
    parts.append(_poly_arrow("228,424 228,454 188,454 188,504", color="#0369A1"))
    parts.append(_poly_arrow("671,424 671,454 496,454 496,504", color="#0F766E", marker="arrowTeal"))
    parts.append(_poly_arrow("1060,424 1060,454 776,454 776,504", color="#15803D"))
    parts.append(_poly_arrow("1160,424 1160,454 1025,454 1025,504", color="#B91C1C", marker="arrowRed"))
    parts.append(_arrow(888, 585, 918, 585, dashed=True, color="#64748B"))
    parts.append(_poly_arrow("776,666 776,684 1238,684 1238,666", color="#475569"))

    parts.append(_footer(w, h, "Source: src/run_member1_pipeline.py  |  Editable Mermaid: diagram1_member1_architecture.mmd"))
    return "\n".join(parts)


def build_diagram2() -> str:
    w, h = 1320, 760
    parts = [
        _svg_header(
            w, h,
            "Diagram 2 — Data Profiling &amp; Cleaning Workflow",
            "Read-Only Discovery (src/profiling.py) Followed by Deterministic Standardisation &amp; 5-Bucket Classification (src/cleaning.py)",
        )
    ]
    # Top row: Profiling
    parts.append(_box(40, 112, 230, 88, "1. Source Ingestion", ["Read 10 raw CSVs strictly", "read-only (dtype=str,", "keep_default_na=False)"], header_bar="#0F2A44"))
    parts.append(_box(322, 112, 225, 88, "2. Schema &amp; Types", ["Snake-case col check", "Semantic type inference", "DATE / INT / DEC / ID"], header_bar="#0369A1"))

    # 4 parallel profiling checks
    parts.append(_box(608, 100, 165, 98, "3. Null Detection", ["Per-col blank count", "&amp; null percentage", "null_analysis.csv"], header_bar="#0284C7", line_size=10.5))
    parts.append(_box(788, 100, 165, 98, "4. Duplicate Checks", ["Exact dup rows", "Business-key dups", "txn_ref dups"], header_bar="#0284C7", line_size=10.5))
    parts.append(_box(968, 100, 165, 98, "5. FK &amp; References", ["Patient/Dept/Apt/Vis", "Rx/Bill/Med codes", "Med mismatch check"], header_bar="#0284C7", line_size=10.5))
    parts.append(_box(1148, 100, 140, 98, "6. Anomalies", ["Invalid dates", "Invalid statuses", "Bill/qty checks"], header_bar="#0284C7", line_size=10.5))

    # Profiling report output
    parts.append(_box(608, 228, 680, 74, "Profiling &amp; Discovery Artifacts (reports/)", [
        "source_profile.csv  •  source_profile_summary.csv  •  duplicate_report.csv  •  null_analysis.csv",
        "invalid_reference_report.csv  •  source_to_target_mapping.csv  •  data_dictionary.csv",
    ], header_bar="#0F766E", line_size=11))

    # Divider
    parts.append('  <line x1="36" y1="330" x2="1284" y2="330" stroke="#CBD5E1" stroke-width="1.5" stroke-dasharray="8,5"/>')
    parts.append('  <rect x="200" y="319" width="430" height="22" fill="#F8FAFC"/>')
    parts.append('  <text x="210" y="334" fill="#0F2A44" font-size="11.5" font-weight="700">CLEANING, STANDARDISATION &amp; CLASSIFICATION (src/cleaning.py)</text>')

    # Cleaning row
    parts.append(_box(40, 366, 300, 118, "7. Deterministic Standardisation", [
        "• Normalize column names (snake_case)",
        "• Trim/upper IDs &amp; collapse PAT-001 → PAT001",
        "• Parse multi-format dates → ISO format",
        "• Map status / gender / mode / flag synonyms",
    ], header_bar="#0F2A44", line_size=10.8))

    parts.append(_box(402, 366, 310, 118, "8. Rule Engine &amp; Validation", [
        "• PK non-null &amp; duplicate detection",
        "• Cross-dataset FK validation",
        "• Timestamp chronology (Card 19)",
        "• Med mismatch (16) &amp; Bill revision (18)",
    ], header_bar="#1E3A8A", line_size=10.8))

    parts.append(_box(774, 366, 514, 118, "9. Mutually Exclusive Record Classification", [
        "Every input row enters EXACTLY ONE bucket — zero silent drops:",
        "accepted + corrected + quarantined + unresolved + rejected == total_input",
        "Overlapping warning flags (LATE_ARRIVAL, PARTIAL_DISPENSING, etc.)",
        "are tracked separately in validation_scorecard.csv.",
    ], header_bar="#0F766E", line_size=10.8))

    # 5 buckets
    buckets = [
        (40, "ACCEPTED", "#15803D", "#DCFCE7", ["Passed all rules", "No changes needed", "→ data/cleaned/"]),
        (292, "CORRECTED", "#0284C7", "#E0F2FE", ["Passed after norm", "or revised bill kept", "→ data/cleaned/"]),
        (544, "QUARANTINED", "#D97706", "#FEF3C7", ["FK / date / status /", "chronology / amt fail", "→ data/quarantine/"]),
        (796, "UNRESOLVED", "#7C3AED", "#EDE9FE", ["Identity collision", "or partial match", "→ quarantine + exc"]),
        (1048, "REJECTED", "#B91C1C", "#FEE2E2", ["Null PK, exact dup,", "or superseded bill", "→ data/quarantine/"]),
    ]
    for bx, btitle, bstroke, bfill, blines in buckets:
        parts.append(_box(bx, 528, 240, 102, btitle, blines, fill=bfill, stroke=bstroke, header_bar=bstroke))

    # Final outputs
    parts.append(_box(40, 658, 492, 62, "data/cleaned/  (10 Clean CSVs + patient_cross_reference.csv)", ["Unique primary keys, canonical statuses, ISO timestamps, batch_id"], fill="#F0FDF4", stroke="#15803D", title_fill="#166534"))
    parts.append(_box(564, 658, 724, 62, "data/quarantine/  +  reports/cleaning_summary.csv  +  validation_scorecard.csv", ["Per-source *_quarantine.csv &amp; all_quarantined_records.csv with reason, rule, batch_id, timestamp, JSON"], fill="#FEF2F2", stroke="#B91C1C", title_fill="#991B1B"))

    # Arrows
    parts.append(_arrow(270, 156, 322, 156))
    parts.append(_arrow(547, 150, 608, 150))
    parts.append(_poly_arrow("690,198 690,228"))
    parts.append(_poly_arrow("870,198 870,228"))
    parts.append(_poly_arrow("1050,198 1050,228"))
    parts.append(_poly_arrow("1218,198 1218,228"))
    parts.append(_poly_arrow("155,200 155,366", color="#0F2A44"))
    parts.append(_arrow(340, 425, 402, 425))
    parts.append(_arrow(712, 425, 774, 425))
    for bx in (160, 412, 664, 916, 1168):
        parts.append(_poly_arrow(f"1031,484 1031,506 {bx},506 {bx},528", color="#334155"))
    parts.append(_poly_arrow("160,630 160,658", color="#15803D"))
    parts.append(_poly_arrow("412,630 412,658", color="#0284C7"))
    parts.append(_poly_arrow("664,630 664,658", color="#D97706", marker="arrowAmber"))
    parts.append(_poly_arrow("916,630 916,658", color="#7C3AED"))
    parts.append(_poly_arrow("1168,630 1168,658", color="#B91C1C", marker="arrowRed"))

    parts.append(_footer(w, h, "Source: src/profiling.py &amp; src/cleaning.py  |  Editable Mermaid: diagram2_profiling_cleaning_workflow.mmd"))
    return "\n".join(parts)


def build_diagram3() -> str:
    w, h = 1320, 760
    parts = [
        _svg_header(
            w, h,
            "Diagram 3 — Patient Identity Resolution Architecture",
            "Deterministic Synthetic-Attribute MDM Engine (src/patient_identity.py)  |  Name-Only Guard &amp; Incident Card 13 Collision Protection",
        )
    ]
    # Left column: decision spine
    parts.append(_box(46, 106, 360, 76, "Input: data/raw/patient_master.csv", [
        "source_system, patient_id, name_token,",
        "dob, gender_code, phone_token (read-only)",
    ], header_bar="#0F2A44"))

    parts.append(_box(46, 208, 360, 76, "Step 1: In-Memory Normalisation", [
        "Trim/upper IDs &amp; tokens, ISO DOB YYYY-MM-DD,",
        "map gender synonyms (M/F/O/U); raw untouched",
    ], header_bar="#0369A1"))

    parts.append(_box(46, 310, 360, 74, "Step 2: Null Source ID Check", [
        "Is source_patient_id blank/null?",
        "Non-null proceeds to (source_system, id) grouping",
    ], fill="#FEF3C7", stroke="#B45309", title_fill="#92400E"))

    parts.append(_box(46, 410, 360, 76, "Step 3: Same-Source Grouping &amp; Dedup", [
        "Group by (source_system, source_patient_id)",
        "Consolidate exact dups; block attribute conflicts",
    ], header_bar="#0F766E"))

    parts.append(_box(46, 512, 360, 82, "Step 4: Cross-System ID Collision Guard", [
        "Incident Card 13: Same patient_id reused across",
        "source_systems with conflicting attributes?",
        "Unsafe auto-merge strictly BLOCKED",
    ], fill="#FEE2E2", stroke="#B91C1C", title_fill="#991B1B"))

    # Middle column: matching rules
    parts.append(_box(494, 106, 390, 118, "Step 5: Uncertain Partial Match Check", [
        "Same (name_token, dob) across records, BUT",
        "missing or conflicting phone_token / gender_code",
        "• Complete anchor retained as valid primary",
        "• Ambiguous secondary held UNRESOLVED",
        "Rule: RULE_UNCERTAIN_PARTIAL",
    ], fill="#EDE9FE", stroke="#7C3AED", header_bar="#7C3AED", line_size=10.8))

    parts.append(_box(494, 260, 390, 118, "Step 6A: Exact 4-Attribute Match", [
        "Matches ALL 4 non-null synthetic attributes:",
        "(name_token, dob, gender_code, phone_token)",
        "• Assigns SHARED CPK###### canonical key",
        "• Status: MATCHED_DUPLICATE | Confidence: HIGH",
        "Rule: RULE_EXACT_4ATTR",
    ], fill="#DCFCE7", stroke="#15803D", header_bar="#15803D", line_size=10.8))

    parts.append(_box(494, 414, 390, 126, "Step 6B: Unique Entity / Name-Only Guard", [
        "Single synthetic person OR name_token-only pair",
        "with different dob, gender_code &amp; phone_token",
        "• Rule 1: NEVER merge based on name alone!",
        "• Assigns DISTINCT CPK###### keys",
        "Rule: RULE_UNIQUE_ENTITY / RULE_NAME_ONLY_NO_MERGE",
    ], fill="#E0F2FE", stroke="#0284C7", header_bar="#0284C7", line_size=10.5))

    parts.append(_box(494, 568, 390, 104, "Blocked / Exception Classifications", [
        "• RULE_NULL_SOURCE_ID  →  UNRESOLVED",
        "• RULE_SAME_SOURCE_ID_CONFLICT  →  CONFLICT_UNRESOLVED",
        "• RULE_COLLISION_GUARD  →  CONFLICT_UNRESOLVED",
        "• canonical_patient_key left BLANK (no unsafe key)",
    ], fill="#FEF2F2", stroke="#B91C1C", header_bar="#B91C1C", line_size=10.5))

    # Right column: Output artifacts
    parts.append(_box(964, 136, 314, 160, "patient_cross_reference.csv", [
        "Saved in data/cleaned/ &amp; reports/",
        "• source_system",
        "• source_patient_id",
        "• canonical_patient_key (CPK######)",
        "• match_status  |  match_rule",
        "• confidence_level  |  exception_reason",
    ], header_bar="#0F766E", line_size=10.8))

    parts.append(_box(964, 336, 314, 136, "identity_exceptions.csv", [
        "Manual Stewardship Review Queue",
        "• IDENTITY_COLLISION (Card 13)",
        "• UNCERTAIN_PARTIAL_MATCH",
        "• SAME_SOURCE_ID_CONFLICT",
        "• NULL_SOURCE_PATIENT_ID",
    ], header_bar="#B91C1C", line_size=10.8))

    parts.append(_box(964, 512, 314, 138, "Match &amp; Summary Reports", [
        "• identity_match_report.csv",
        "  (merged, dup, name-only separate,",
        "   uncertain, collision decisions)",
        "• identity_resolution_summary.csv",
        "  (batch-level MDM KPI counts)",
    ], header_bar="#0F2A44", line_size=10.8))

    # Arrows
    parts.append(_arrow(226, 182, 226, 208))
    parts.append(_arrow(226, 284, 226, 310))
    parts.append(_arrow(226, 384, 226, 410))
    parts.append(_arrow(226, 486, 226, 512))
    # Exception branches to Step 5/6/Blocked
    parts.append(_poly_arrow("406,347 450,347 450,620 494,620", color="#B45309", marker="arrowAmber"))
    parts.append(_poly_arrow("406,448 450,448 450,620 494,620", color="#B91C1C", marker="arrowRed"))
    parts.append(_poly_arrow("406,553 450,553 450,620 494,620", color="#B91C1C", marker="arrowRed"))
    # Clean spine -> Matching rules
    parts.append(_poly_arrow("406,540 434,540 434,165 494,165", color="#0F766E", marker="arrowTeal"))
    parts.append(_poly_arrow("434,319 494,319", color="#15803D"))
    parts.append(_poly_arrow("434,473 494,473", color="#0284C7"))
    # Outputs
    parts.append(_poly_arrow("884,165 924,165 924,216 964,216", color="#7C3AED"))
    parts.append(_poly_arrow("884,195 936,195 936,385 964,385", color="#B91C1C", marker="arrowRed"))
    parts.append(_poly_arrow("884,319 924,319 924,216 964,216", color="#15803D"))
    parts.append(_poly_arrow("884,473 924,473 924,216 964,216", color="#0284C7"))
    parts.append(_poly_arrow("884,492 946,492 946,581 964,581", color="#0F2A44"))
    parts.append(_poly_arrow("884,620 936,620 936,425 964,425", color="#B91C1C", marker="arrowRed"))
    parts.append(_poly_arrow("884,638 964,638", color="#B91C1C", marker="arrowRed"))

    # Bottom callout bar
    parts.append('  <rect x="46" y="648" width="400" height="58" rx="8" fill="#FEF3C7" stroke="#D97706" stroke-width="1.4"/>')
    parts.append('  <text x="64" y="672" fill="#92400E" font-size="11.5" font-weight="700">KEY GUARANTEE: Deterministic Key Stability</text>')
    parts.append('  <text x="64" y="692" fill="#78350F" font-size="10.5">Entities sorted by (patient_id, source_system) before assigning CPK######.</text>')

    parts.append(_footer(w, h, "Source: src/patient_identity.py  |  Editable Mermaid: diagram3_patient_identity_resolution.mmd"))
    return "\n".join(parts)


def build_diagram4() -> str:
    w, h = 1320, 680
    parts = [
        _svg_header(
            w, h,
            "Diagram 4 — Data Quality &amp; Quarantine Workflow",
            "Sequential Gatekeeping Validation Rules, Quarantine Audit Fields &amp; Reconciliation Scorecard (src/cleaning.py)",
        )
    ]
    # Gate pipeline row
    parts.append(_box(36, 126, 180, 126, "Incoming Records", [
        "10 Raw CSV Datasets",
        "Preserved verbatim",
        "with original row #",
        "and raw JSON copy",
    ], header_bar="#0F2A44", line_size=10.8))

    parts.append(_box(262, 126, 224, 126, "Gate 1: PK &amp; Dups", [
        "• RULE_NULL_PK",
        "• RULE_EXACT_DUP",
        "• RULE_SUPERSEDED_",
        "  BILL_REVISION (18)",
    ], header_bar="#B91C1C", line_size=10.8))

    parts.append(_box(532, 126, 232, 126, "Gate 2: Identity MDM", [
        "• RULE_COLLISION_GUARD",
        "• RULE_SAME_SOURCE_",
        "  ID_CONFLICT",
        "• RULE_UNCERTAIN_PARTIAL",
    ], header_bar="#7C3AED", line_size=10.8))

    parts.append(_box(810, 126, 240, 126, "Gate 3: Critical DQ", [
        "• FK checks (Pat/Dep/Vis/Rx)",
        "• Chronology (Card 19)",
        "• Med Mismatch (Card 16)",
        "• Bill Total / Amt / Status",
    ], header_bar="#D97706", line_size=10.6))

    parts.append(_box(1096, 126, 186, 126, "Gate 4: Norm?", [
        "Was any ID, date,",
        "status, gender, mode",
        "or revised bill",
        "standardised?",
    ], header_bar="#0284C7", line_size=10.8))

    # Outcome boxes row
    parts.append(_box(262, 336, 224, 108, "REJECTED", [
        "Null PKs, exact dup rows,",
        "superseded bill revisions",
        "Saved to data/quarantine/",
    ], fill="#FEE2E2", stroke="#B91C1C", header_bar="#B91C1C", line_size=10.8))

    parts.append(_box(532, 336, 232, 108, "UNRESOLVED", [
        "Identity collisions &amp;",
        "uncertain partial matches",
        "Quarantine + identity_exceptions",
    ], fill="#EDE9FE", stroke="#7C3AED", header_bar="#7C3AED", line_size=10.6))

    parts.append(_box(810, 336, 240, 108, "QUARANTINED", [
        "Failed critical/FK/financial",
        "or chronology rule",
        "Saved to data/quarantine/",
    ], fill="#FEF3C7", stroke="#D97706", header_bar="#D97706", line_size=10.8))

    parts.append(_box(1096, 312, 186, 68, "CORRECTED", [
        "Standardised &amp; valid",
        "→ data/cleaned/",
    ], fill="#E0F2FE", stroke="#0284C7", header_bar="#0284C7", line_size=10.5))

    parts.append(_box(1096, 396, 186, 68, "ACCEPTED", [
        "Clean as-received",
        "→ data/cleaned/",
    ], fill="#DCFCE7", stroke="#15803D", header_bar="#15803D", line_size=10.5))

    # Quarantine schema box + Warning box + Reconciliation box
    parts.append(_box(36, 514, 420, 118, "Required Quarantine Metadata Fields", [
        "Every excluded record retains full auditability:",
        "source_dataset  •  original_source_id  •  raw_row_num",
        "record_classification  •  rejection_reason  •  validation_rule",
        "batch_id  •  processing_timestamp  •  raw_payload_json",
    ], fill="#FEF2F2", stroke="#B91C1C", header_bar="#991B1B", line_size=10.5))

    parts.append(_box(486, 514, 388, 118, "Overlapping Warning Flags (Non-Blocking)", [
        "Tracked separately in dq_warnings &amp; scorecard:",
        "• LATE_ARRIVAL  •  LATE_LAB_RESULT (&gt;24h SLA)",
        "• PARTIAL_DISPENSING  •  EXCESS_DISPENSING",
        "• INACTIVE_DEPARTMENT_REF  •  MISSING_OPTIONAL_*",
    ], fill="#FFFBEB", stroke="#D97706", header_bar="#B45309", line_size=10.5))

    parts.append(_box(904, 514, 378, 118, "Batch Reconciliation Scorecard", [
        "reports/cleaning_summary.csv",
        "reports/validation_scorecard.csv",
        "Accepted + Corrected + Quarantined",
        "+ Unresolved + Rejected == Total Input (100%)",
    ], fill="#F0FDFA", stroke="#0F766E", header_bar="#0F766E", line_size=10.8))

    # Horizontal arrows across gates
    parts.append(_arrow(216, 189, 262, 189))
    parts.append(_arrow(486, 189, 532, 189, label="PASS", lx=509, ly=175))
    parts.append(_arrow(764, 189, 810, 189, label="PASS", lx=787, ly=175))
    parts.append(_arrow(1050, 189, 1096, 189, label="PASS", lx=1073, ly=175))

    # Fail arrows downward
    parts.append(_arrow(374, 252, 374, 336, color="#B91C1C", marker="arrowRed", label="FAIL", lx=374, ly=294))
    parts.append(_arrow(648, 252, 648, 336, color="#7C3AED", label="FLAG", lx=648, ly=294))
    parts.append(_arrow(930, 252, 930, 336, color="#D97706", marker="arrowAmber", label="FAIL", lx=930, ly=294))
    parts.append(_poly_arrow("1189,252 1189,312", color="#0284C7"))
    parts.append(_poly_arrow("1265,252 1265,430 1282,430", color="#15803D"))  # subtle fallback; draw clean left side instead
    parts.pop()  # remove awkwardly placed line
    parts.append(_poly_arrow("1096,232 1076,232 1076,430 1096,430", color="#15803D"))
    parts.append('  <text x="1152" y="294" fill="#0284C7" font-size="10" font-weight="700">YES</text>')
    parts.append('  <rect x="1062" y="366" width="26" height="16" rx="3" fill="#F8FAFC"/>')
    parts.append('  <text x="1075" y="378" text-anchor="middle" fill="#15803D" font-size="10" font-weight="700">NO</text>')

    # Arrows to bottom boxes
    parts.append(_poly_arrow("374,444 374,480 246,480 246,514", color="#991B1B", marker="arrowRed"))
    parts.append(_poly_arrow("648,444 648,480 246,480 246,514", color="#991B1B", marker="arrowRed"))
    parts.append(_poly_arrow("930,444 930,480 246,480 246,514", color="#991B1B", marker="arrowRed"))
    parts.append(_poly_arrow("1189,464 1189,488 1093,488 1093,514", color="#0F766E", marker="arrowTeal"))
    parts.append(_poly_arrow("1189,464 1189,488 680,488 680,514", color="#B45309", marker="arrowAmber", dashed=True))
    parts.append(_arrow(874, 573, 904, 573, color="#0F766E", marker="arrowTeal", dashed=True))

    parts.append(_footer(w, h, "Source: src/cleaning.py  |  Editable Mermaid: diagram4_data_quality_quarantine_workflow.mmd"))
    return "\n".join(parts)


def _find_browser() -> Path | None:
    for p in CHROME_PATHS:
        if p.exists():
            return p
    return None


def main() -> None:
    diagrams = [
        ("diagram1_member1_architecture", build_diagram1(), 1360, 740),
        ("diagram2_profiling_cleaning_workflow", build_diagram2(), 1320, 760),
        ("diagram3_patient_identity_resolution", build_diagram3(), 1320, 760),
        ("diagram4_data_quality_quarantine_workflow", build_diagram4(), 1320, 680),
    ]
    browser = _find_browser()
    for name, svg_content, w, h in diagrams:
        svg_path = OUT_DIR / f"{name}.svg"
        png_path = OUT_DIR / f"{name}.png"
        svg_path.write_text(svg_content, encoding="utf-8")
        print(f"Wrote SVG: {svg_path.name}")
        if browser:
            html_path = OUT_DIR / f"_{name}.html"
            html = (
                f'<!doctype html><html><head><meta charset="utf-8">'
                f'<style>html,body{{margin:0;padding:0;background:#F8FAFC;overflow:hidden;}}</style>'
                f'</head><body>{svg_content}</body></html>'
            )
            html_path.write_text(html, encoding="utf-8")
            try:
                cmd = [
                    str(browser),
                    "--headless=new",
                    "--disable-gpu",
                    "--hide-scrollbars",
                    "--force-device-scale-factor=2",
                    f"--window-size={w},{h}",
                    f"--screenshot={png_path}",
                    html_path.as_uri(),
                ]
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                print(f"Wrote PNG: {png_path.name}")
            finally:
                html_path.unlink(missing_ok=True)
        else:
            print("WARNING: No Chrome/Edge browser found for PNG rendering.")


if __name__ == "__main__":
    main()
