import os
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd
from sqlalchemy import create_engine


ROOT = Path(__file__).resolve().parent
SQL_DIR = ROOT / "sql"
REPORTS_DIR = ROOT / "reports"

REPORTS = [
    ("patient_journey.sql", "patient_journey.csv"),
    ("pharmacy_reconciliation.sql", "pharmacy_reconciliation_report.csv"),
    ("payment_reconciliation.sql", "payment_reconciliation_report.csv"),
    ("data_quality.sql", "data_quality_report.csv"),
]


def connect():
    password = quote_plus(os.environ["DB_PASSWORD"])
    return create_engine(
        "mysql+mysqlconnector://"
        f"{os.environ['DB_USER']}:{password}"
        f"@{os.environ['DB_HOST']}:{os.environ.get('DB_PORT', '3306')}"
        f"/{os.environ['DB_NAME']}"
    )


def load_query(path):
    return path.read_text(encoding="utf-8")


def main():
    REPORTS_DIR.mkdir(exist_ok=True)
    engine = connect()
    try:
        for sql_name, report_name in REPORTS:
            query = load_query(SQL_DIR / sql_name)
            frame = pd.read_sql(query, engine)
            frame.to_csv(REPORTS_DIR / report_name, index=False)
            print(f"{report_name}: {len(frame)} rows")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
