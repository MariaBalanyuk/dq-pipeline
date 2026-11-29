import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pytest
from pydantic import ValidationError

from src.app import UserRecord
from src.quality import clean_record, run_ge_checks


def test_user_record_valid():
    user = UserRecord(id=1, name="Leanne Graham", email="Sincere@april.biz")
    assert user.id == 1
    assert user.name == "Leanne Graham"


def test_user_record_invalid_email():
    with pytest.raises(ValidationError):
        UserRecord(id=2, name="Bad Email User", email="not-an-email")


def test_clean_record_normalizes_text():
    raw = {"id": "7", "name": "  John   Doe  ", "email": "  John.Doe@Example.COM  "}
    cleaned = clean_record(raw)
    assert cleaned == {
        "id": 7,
        "name": "John Doe",
        "email": "john.doe@example.com",
    }


def test_ge_checks_pass_on_unique_records():
    rows = [
        {"id": 1, "name": "Alice", "email": "alice@example.com"},
        {"id": 2, "name": "Bob", "email": "bob@example.com"},
    ]
    report = run_ge_checks(rows)
    assert report["passed"] is True
    assert report["failed_expectations"] == []


def test_ge_checks_fail_on_duplicate_id():
    rows = [
        {"id": 1, "name": "Alice", "email": "alice@example.com"},
        {"id": 1, "name": "Duplicate Alice", "email": "dup@example.com"},
    ]
    report = run_ge_checks(rows)
    assert report["passed"] is False
    assert "expect_column_values_to_be_unique" in report["failed_expectations"]
