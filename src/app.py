import os
import psycopg
import requests
from pydantic import BaseModel, EmailStr, Field, ValidationError, field_validator

try:
    from src.logger import get_logger
    from src.quality import clean_record, run_ge_checks
except ModuleNotFoundError:
    from logger import get_logger
    from quality import clean_record, run_ge_checks

logger = get_logger("dq_pipeline")


class UserRecord(BaseModel):
    id: int = Field(gt=0)
    name: str
    username: str = ""
    email: EmailStr
    city: str = ""

    @field_validator("name")
    @classmethod
    def name_must_not_be_empty(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("name cannot be empty")
        return value


def extract_user_payload(item: dict) -> dict:
    address = item.get("address")
    city = item.get("city", "")
    if isinstance(address, dict) and address.get("city"):
        city = address["city"]

    return {
        "id": item.get("id"),
        "name": item.get("name"),
        "username": item.get("username", ""),
        "email": item.get("email"),
        "city": city,
    }


def save_to_db(records: list[dict], db_url: str) -> None:
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    username TEXT NOT NULL DEFAULT '',
                    email TEXT NOT NULL,
                    city TEXT NOT NULL DEFAULT ''
                )
            """)
            cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS username TEXT NOT NULL DEFAULT ''")
            cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS city TEXT NOT NULL DEFAULT ''")
            for row in records:
                cur.execute(
                    """
                    INSERT INTO users (id, name, username, email, city)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE
                    SET
                        name = EXCLUDED.name,
                        username = EXCLUDED.username,
                        email = EXCLUDED.email,
                        city = EXCLUDED.city
                    """,
                    (
                        row["id"],
                        row["name"],
                        row["username"],
                        row["email"],
                        row["city"],
                    ),
                )
        conn.commit()


def main() -> None:
    url = "https://jsonplaceholder.typicode.com/users"
    db_url = os.environ["DATABASE_URL"]

    logger.info("Fetching data from API", extra={"extra_data": {"url": url}})
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    raw_items = response.json()

    valid_cleaned: list[dict] = []
    invalid_count = 0

    for item in raw_items:
        try:
            payload = extract_user_payload(item)
            record = UserRecord(**payload)
            cleaned = clean_record(record.model_dump())
            valid_cleaned.append(cleaned)
        except ValidationError:
            invalid_count += 1

    ge_report = run_ge_checks(valid_cleaned)
    logger.info("Great Expectations check completed", extra={"extra_data": ge_report})

    if not ge_report["passed"]:
        logger.warning(
            "Data quality check had failed expectations",
            extra={"extra_data": {"failed_expectations": ge_report["failed_expectations"]}},
        )

    save_to_db(valid_cleaned, db_url)
    logger.info(
        "Pipeline finished",
        extra={
            "extra_data": {
                "fetched": len(raw_items),
                "saved_to_db": len(valid_cleaned),
                "invalid_rows": invalid_count,
            }
        },
    )


if __name__ == "__main__":
    main()
