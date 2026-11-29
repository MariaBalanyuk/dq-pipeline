import os
import psycopg
import requests
from pydantic import BaseModel, EmailStr, ValidationError

try:
    from src.logger import get_logger
    from src.quality import clean_record, run_ge_checks
except ModuleNotFoundError:
    from logger import get_logger
    from quality import clean_record, run_ge_checks

logger = get_logger("dq_pipeline")


class UserRecord(BaseModel):
    id: int
    name: str
    email: EmailStr


def save_to_db(records: list[dict], db_url: str) -> None:
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL
                )
            """)
            for row in records:
                cur.execute(
                    """
                    INSERT INTO users (id, name, email)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (id) DO UPDATE
                    SET name = EXCLUDED.name, email = EXCLUDED.email
                    """,
                    (row["id"], row["name"], row["email"]),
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
            record = UserRecord(**item)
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