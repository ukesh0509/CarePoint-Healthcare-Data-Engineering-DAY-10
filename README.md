# CarePoint-Healthcare-Data-Engineering-DAY-10
Healthcare Operations and Patient Journey Intelligence Platform using Python, Pandas, SQL and MySQL

---

## Member 1 — Data Profiling & Patient Identity Engineer (`day10/siddiq`)

Implemented by **Siddiq** on branch `day10/siddiq`. All datasets are **100% synthetic and PII-free** (`NAME_*`, `PHONE_TOKEN_*`, `PAT######`).

### Architecture & Modules

| Path | Responsibility |
|---|---|
| `config/member1_config.yaml` | Deterministic seed (`20261210`), batch ID, dataset targets, DQ thresholds, and vocabularies |
| `src/config_loader.py` | Shared config, metadata, standardisation helpers, and logging |
| `src/data_generator.py` | Generates all 10 synthetic healthcare source CSVs (`47,790` raw rows) into `data/raw/` |
| `src/profiling.py` | Read-only profiling, anomaly discovery, source-to-target mapping & data dictionary (`reports/`) |
| `src/patient_identity.py` | Deterministic canonical patient resolution (`CPK######`), name-only guard & Incident Card 13 collision blocking |
| `src/cleaning.py` | 5-bucket mutually exclusive classification (`ACCEPTED`, `CORRECTED`, `QUARANTINED`, `UNRESOLVED`, `REJECTED`) |
| `src/run_member1_pipeline.py` | Repeatable 10-step orchestrator with SHA-256 raw immutability verification |
| `tests/` | 20 automated pytest unit & integration tests (`pytest.ini` configured) |
| `docs/member1/` | Implementation report PDF, testing report PDF, evidence index PDF, architecture diagrams & genuine screenshots |

### Execution

```powershell
# Install dependencies (Python 3.12+)
pip install -r requirements.txt

# Run the complete Member 1 workflow
python -m src.run_member1_pipeline

# Run automated tests
pytest
```

### Key Results (`BATCH_2026_12_30_M1_001`)

- **Total Raw Rows Generated:** `47,790` across all 10 CSV datasets (every dataset exceeds its minimum both raw and cleaned)
- **Cleaned Output Rows:** `45,497` (`36,502` Accepted + `8,995` Corrected)
- **Excluded With Full Audit Trail:** `2,293` (`1,554` Quarantined + `86` Unresolved Identity + `653` Rejected) — **100% Reconciled**
- **Canonical Patient Keys:** `5,207` distinct `CPK######` keys (`60` exact cross-system matches merged, `27` name-only pairs kept separate, `30` uncertain partial matches held `UNRESOLVED`, `20` cross-system ID collision rows blocked, `101` total identity exception rows)
- **Automated Tests:** `20 passed` (`pytest`)
- **Downstream Handoff:** `data/cleaned/` (10 clean CSVs + `patient_cross_reference.csv`) and `reports/source_to_target_mapping.csv` / `reports/data_dictionary.csv` ready for Member 2 MySQL warehouse integration.

See [docs/member1/README_MEMBER1.md](docs/member1/README_MEMBER1.md) for the full deliverable index.


---

## Member 2 — MySQL Data Warehouse Engineer (`day10/charan`)

Implemented by **Charan** on branch `day10/charan`. Designs and delivers the central `CarePoint_Healthcare_DB` MySQL 8.0+ relational warehouse, staging layer, constraints, indexes, ER diagram, data dictionary, and query performance benchmark.

### Architecture & Deliverables

| Path | Responsibility |
|---|---|
| `sql/create_database.sql` | Creates `CarePoint_Healthcare_DB` (`utf8mb4`, `STRICT_TRANS_TABLES`) |
| `sql/create_tables.sql` | Creates all 11 core business tables (`Department`, `Doctor`, `Patient`, `Appointment`, `Visit`, `Lab_Order`, `Prescription`, `Pharmacy_Dispensing`, `Admission`, `Bill`, `Payment`) + `Patient_Cross_Reference` + `ETL_Run_Control` |
| `sql/create_constraints.sql` | Enforces natural-key `UNIQUE` constraints, `FOREIGN KEY` relationships, and MySQL 8.0 `CHECK` constraints |
| `sql/create_indexes.sql` | Creates composite B-Tree & watermark (`updated_at`) indexes for Mission G analytics and Member 3 incremental ETL |
| `sql/create_staging_tables.sql` | Creates `stg_*` staging tables for lock-free batch landing prior to atomic publish |
| `sql/load_staging_to_warehouse.sql` | `sp_publish_batch_to_warehouse` stored procedure with `START TRANSACTION`, `COMMIT`, `ROLLBACK` error handler, and idempotent `ON DUPLICATE KEY UPDATE` |
| `docs/erd.png` / `docs/erd.mmd` | High-resolution Entity Relationship Diagram and Mermaid source |
| `docs/data_dictionary.md` | Complete table-grain and column-level database data dictionary |
| `src/benchmark_indexes.py` | Query plan & execution benchmark before vs. after indexing (`reports/index_performance_comparison.md`) |
| `tests/test_member2_warehouse.py` | Automated `pytest` verification for DDL, constraints, FK integrity, idempotent upserts, rollback, and index speedups |

### Execution

```powershell
# 1. Provision MySQL 8.0+ warehouse (run in order)
mysql -u root -p < sql/create_database.sql
mysql -u root -p CarePoint_Healthcare_DB < sql/create_tables.sql
mysql -u root -p CarePoint_Healthcare_DB < sql/create_constraints.sql
mysql -u root -p CarePoint_Healthcare_DB < sql/create_indexes.sql
mysql -u root -p CarePoint_Healthcare_DB < sql/create_staging_tables.sql
mysql -u root -p CarePoint_Healthcare_DB < sql/load_staging_to_warehouse.sql

# 2. Run index performance benchmark & automated tests
python -m src.benchmark_indexes
pytest tests/test_member2_warehouse.py -v
```
