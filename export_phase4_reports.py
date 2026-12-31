import os
import re
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parent
SQL_FILE = ROOT / "sql" / "business_analytics.sql"
REPORTS_DIR = ROOT / "reports"


def connect():
    password = quote_plus(os.environ["DB_PASSWORD"])
    return create_engine(
        "mysql+mysqlconnector://"
        f"{os.environ['DB_USER']}:{password}"
        f"@{os.environ['DB_HOST']}:{os.environ.get('DB_PORT', '3306')}"
        f"/{os.environ['DB_NAME']}"
    )


def extract_queries():
    text = SQL_FILE.read_text(encoding="utf-8")
    queries = []
    for statement in text.split(";"):
        statement = statement.strip()
        statement = re.sub(r"(?m)^--.*$", "", statement).strip()
        if not statement:
            continue
        queries.append(statement)
    return queries


def main():
    REPORTS_DIR.mkdir(exist_ok=True)
    engine = connect()
    try:
        queries = extract_queries()
        select_queries = [query for query in queries if not re.match(r"^SET\s+", query, re.I)]
        print(f"Executing {len(select_queries)} business intelligence queries")

        results = []
        with engine.connect() as connection:
            index = 0
            for query in queries:
                if re.match(r"^SET\s+", query, re.I):
                    connection.execute(text(query))
                    continue
                index += 1
                frame = pd.read_sql(query, connection)
                results.append(frame)
                print(f"Query {index}: {len(frame)} rows")

        kpis = pd.DataFrame([
            {
                "metric": "total_appointments",
                "value": int(pd.read_sql("SELECT COUNT(*) AS value FROM appointments", engine).iloc[0]["value"]),
            },
            {
                "metric": "total_completed_visits",
                "value": int(pd.read_sql("SELECT COUNT(*) AS value FROM visits WHERE visit_status = 'Completed'", engine).iloc[0]["value"]),
            },
            {
                "metric": "total_billed_net_amount",
                "value": float(pd.read_sql("SELECT COALESCE(SUM(net_amount),0) AS value FROM bills", engine).iloc[0]["value"]),
            },
            {
                "metric": "total_successful_collections",
                "value": float(pd.read_sql("SELECT COALESCE(SUM(amount),0) AS value FROM payments WHERE payment_status='Success'", engine).iloc[0]["value"]),
            },
        ])
        kpis.to_csv(REPORTS_DIR / "business_kpis.csv", index=False)
        results[11].to_csv(REPORTS_DIR / "department_scorecard.csv", index=False)
        print(f"business_kpis.csv: {len(kpis)} rows")
        print(f"department_scorecard.csv: {len(results[11])} rows")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
