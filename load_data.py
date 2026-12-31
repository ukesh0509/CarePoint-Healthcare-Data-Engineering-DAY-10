import os
from pathlib import Path

import mysql.connector
import pandas as pd


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "Data"

TABLES = [
    "patient_master",
    "department_master",
    "doctor_master",
    "appointments",
    "visits",
    "lab_orders",
    "prescriptions",
    "pharmacy_dispensing",
    "bills",
    "payments",
    "admissions_discharge",
]


def connect():
    return mysql.connector.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ.get("DB_PORT", "3306")),
        database=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    )


def load_table(connection, table):
    frame = pd.read_csv(DATA / f"{table}.csv")
    columns = list(frame.columns)
    placeholders = ", ".join(["%s"] * len(columns))
    column_sql = ", ".join(f"`{column}`" for column in columns)
    insert_sql = f"INSERT INTO `{table}` ({column_sql}) VALUES ({placeholders})"

    values = [
        tuple(None if pd.isna(value) else value for value in row)
        for row in frame.itertuples(index=False, name=None)
    ]
    cursor = connection.cursor()
    cursor.executemany(insert_sql, values)
    connection.commit()
    cursor.close()
    return len(values)


def main():
    connection = connect()
    try:
        cursor = connection.cursor()
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
        for table in reversed(TABLES):
            cursor.execute(f"DELETE FROM `{table}`")
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
        connection.commit()
        cursor.close()

        for table in TABLES:
            print(f"{table}: {load_table(connection, table)} rows")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
