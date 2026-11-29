import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pytest
from pydantic import ValidationError

from src.app import UserRecord, extract_user_payload
from src.quality import clean_record, run_ge_checks


def test_user_record_valid():
    raw_api_item = {
        "id": 1,
        "name": "Leanne Graham",
        "username": "Bret",
        "email": "Sincere@april.biz",
        "address": {"city": "Gwenborough"},
    }
    payload = extract_user_payload(raw_api_item)
    user = UserRecord(**payload)
    assert user.id == 1
    assert user.name == "Leanne Graham"
    assert user.city == "Gwenborough"


def test_user_record_invalid_email_or_empty_name():
    with pytest.raises(ValidationError):
        UserRecord(id=2, name="Bad Email User", email="not-an-email")

    with pytest.raises(ValidationError):
        UserRecord(id=3, name="   ", email="user@example.com")

    with pytest.raises(ValidationError):
        UserRecord(id=0, name="Zero ID", email="user@example.com")


def test_clean_record_normalizes_text():
    raw = {
        "id": "7",
        "name": "  John   Doe  ",
        "username": "  jdoe  ",
        "email": "  John.Doe@Example.COM  ",
        "city": "  Kyiv  ",
    }
    cleaned = clean_record(raw)
    assert cleaned == {
        "id": 7,
        "name": "John Doe",
        "username": "jdoe",
        "email": "john.doe@example.com",
        "city": "Kyiv",
    }


def test_ge_checks_pass_on_unique_records():
    rows = [
        {"id": 1, "name": "Alice", "username": "alice", "email": "alice@example.com", "city": "Kyiv"},
        {"id": 2, "name": "Bob", "username": "bob", "email": "bob@example.com", "city": "Lviv"},
    ]
    report = run_ge_checks(rows)
    assert report["passed"] is True
    assert report["failed_expectations"] == []


def test_ge_checks_fail_on_duplicate_id():
    rows = [
        {"id": 1, "name": "Alice", "username": "alice", "email": "alice@example.com", "city": "Kyiv"},
        {"id": 1, "name": "Duplicate Alice", "username": "dup", "email": "dup@example.com", "city": "Odesa"},
    ]
    report = run_ge_checks(rows)
    assert report["passed"] is False
    assert "expect_column_values_to_be_unique" in report["failed_expectations"]
