from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_configuration_files_exist():
    assert (ROOT / "dashboard" / "app.py").is_file()
    assert (ROOT / "dashboard" / "database.py").is_file()
    assert (ROOT / "dashboard" / "queries.py").is_file()
    assert (ROOT / "dashboard" / "charts.py").is_file()
    assert (ROOT / ".env.example").is_file()


def test_environment_example_has_required_keys():
    content = (ROOT / ".env.example").read_text(encoding="utf-8")
    for key in ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD", "LAB_PENDING_THRESHOLD_HOURS"):
        assert f"{key}=" in content
