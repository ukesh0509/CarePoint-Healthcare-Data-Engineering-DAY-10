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

