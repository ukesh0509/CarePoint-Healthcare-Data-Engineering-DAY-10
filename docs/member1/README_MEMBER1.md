# Member 1 — Data Profiling & Patient Identity Engineer

**Author:** Siddiq  
**Working Branch:** `day10/siddiq`  
**Project:** CarePoint Healthcare Operations & Patient Journey Intelligence Platform (Day 10 Hackathon)  
**Batch ID:** `BATCH_2026_12_30_M1_001` | **Deterministic Seed:** `20261210`

## Scope & Responsibilities

1. **Synthetic Data Generation (`src/data_generator.py`)**: Generates all 10 PII-free synthetic healthcare CSVs (`47,790` raw rows total) with controlled data-quality defects and real-world incident scenarios (Incident Cards 13, 14, 15, 16, 18, and 19).
2. **Read-Only Source Profiling (`src/profiling.py`)**: Profiles all 10 raw datasets (`dtype=str`, zero mutation) and produces 7 discovery CSV reports including source-to-target mapping and business-grain data dictionary.
3. **Canonical Patient Identity Resolution (`src/patient_identity.py`)**: Implements deterministic matching across synthetic attributes (`name_token`, `dob`, `gender_code`, `phone_token`), blocks unsafe name-only merges (Rule 1), blocks cross-system `patient_id` collisions (Incident Card 13), and keeps uncertain partial matches unresolved for stewardship.
4. **Data Cleaning, Validation & Quarantine (`src/cleaning.py`)**: Standardizes columns, IDs, dates/timestamps, statuses, gender codes, active flags, and payment modes; classifies **every** input record into exactly one mutually exclusive bucket (`ACCEPTED`, `CORRECTED`, `QUARANTINED`, `UNRESOLVED`, `REJECTED`) with 100% reconciliation (`47,790 == 36,502 + 8,995 + 1,554 + 86 + 653`).
5. **Orchestration (`src/run_member1_pipeline.py`)**: Repeatable 10-step entry point with SHA-256 raw-file immutability verification, structured logging, and manifest generation.

## Quick Commands

```powershell
# Run complete end-to-end Member 1 pipeline
python -m src.run_member1_pipeline

# Run individual modules
python -m src.data_generator
python -m src.profiling
python -m src.patient_identity
python -m src.cleaning

# Re-run safely without regenerating raw CSVs
python -m src.run_member1_pipeline --skip-generate

# Run automated tests
pytest
```

## Key Verified Outputs

| Dataset | Raw Rows | Min Req. | Cleaned Rows | Quarantined | Unresolved | Rejected | Reconciled |
|---|---:|---:|---:|---:|---:|---:|:---:|
| `department_master.csv` | 19 | 15 | 18 | 0 | 0 | 1 | PASS |
| `patient_master.csv` | 5,448 | 5,000 | 5,222 | 45 | 86 | 95 | PASS |
| `appointments.csv` | 8,540 | 8,000 | 8,250 | 185 | 0 | 105 | PASS |
| `visits.csv` | 6,500 | 6,000 | 6,189 | 239 | 0 | 72 | PASS |
| `lab_orders.csv` | 5,384 | 5,000 | 5,141 | 183 | 0 | 60 | PASS |
| `prescriptions.csv` | 5,389 | 5,000 | 5,132 | 192 | 0 | 65 | PASS |
| `pharmacy_dispensing.csv` | 4,375 | 4,000 | 4,128 | 192 | 0 | 55 | PASS |
| `bills.csv` | 5,450 | 5,000 | 5,139 | 211 | 0 | 100 | PASS |
| `payments.csv` | 5,450 | 5,000 | 5,194 | 181 | 0 | 75 | PASS |
| `admissions_discharge.csv` | 1,235 | 1,000 | 1,084 | 126 | 0 | 25 | PASS |
| **ALL DATASETS TOTAL** | **47,790** | — | **45,497** | **1,554** | **86** | **653** | **PASS (100%)** |

## Documentation & Evidence Package

- `Member1_Individual_Implementation_Report.pdf` — Complete implementation report
- `Member1_Testing_Report.pdf` — Detailed pytest & test-case execution report
- `Member1_Evidence_Index.pdf` — Index of all genuine screenshots and outputs
- `architecture/` — 4 architecture diagrams (`.mmd`, `.svg`, `.png`)
- `screenshots/` — Genuine Windows PowerShell execution screenshots
- `evidence/` — Captured textual execution logs & evidence index markdown
