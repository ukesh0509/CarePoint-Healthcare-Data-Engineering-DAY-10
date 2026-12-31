# End-to-End Execution Guide

## 1. Prerequisites

Install:

- Python 3
- MySQL Server
- MySQL command-line client
- VS Code or another terminal
- pip

Verify Python:

```powershell
python --version
pip --version
```

Verify MySQL:

```powershell
mysql --version
```

## 2. Open the project

Open the project root folder in VS Code or PowerShell.

## 3. Create a virtual environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

If script execution is blocked:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 4. Install dependencies

```powershell
pip install -r dashboard/requirements.txt
```

## 5. Start MySQL

Start the MySQL service using the Windows Services application or your local MySQL configuration. Confirm it accepts connections on port `3306`.

## 6. Create and configure the database

Connect:

```powershell
mysql -u root -p
```

Create the database if it does not already exist:

```sql
CREATE DATABASE IF NOT EXISTS carepoint_db
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;
USE carepoint_db;
exit;
```

## 7. Configure `.env`

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Set local values in `.env`:

```text
DB_HOST=localhost
DB_PORT=3306
DB_NAME=carepoint_db
DB_USER=root
DB_PASSWORD=<local-password>
LAB_PENDING_THRESHOLD_HOURS=24
```

Do not commit `.env`.

## 8. Create the warehouse schema

From the project root:

```powershell
Get-Content sql/schema.sql | mysql -u root -p carepoint_db
```

## 9. Load CSV datasets

```powershell
python load_data.py
```

The loader reads the 11 existing files in `Data/`. It does not modify the source CSV files.

## 10. Generate reports

```powershell
python export_phase3_reports.py
python export_phase4_reports.py
```

Reports are written to `reports/`.

## 11. Launch the dashboard

```powershell
streamlit run dashboard/app.py --server.port=8501
```

Open:

```text
http://localhost:8501
```

## 12. Run tests

```powershell
pytest -q
```

## 13. Stop the dashboard

Press `Ctrl+C` in the terminal where Streamlit is running.

## Troubleshooting

- **Unknown database:** create `carepoint_db` and verify `DB_NAME`.
- **Authentication failure:** verify `DB_USER` and `DB_PASSWORD`.
- **Missing table:** run `sql/schema.sql`.
- **No dashboard data:** confirm MySQL is running and run `load_data.py`.
- **Missing Python package:** activate the virtual environment and rerun the dependency installation command.

The 24-hour laboratory threshold is a project monitoring assumption. Change `LAB_PENDING_THRESHOLD_HOURS` when operational policy changes.
