import great_expectations as gx
import pandas as pd


def clean_record(record: dict) -> dict:
    address = record.get("address")
    city = ""
    if isinstance(address, dict):
        city = str(address.get("city") or "")
    elif "city" in record:
        city = str(record.get("city") or "")

    cleaned_name = " ".join(str(record.get("name") or "").strip().split())
    cleaned_username = " ".join(str(record.get("username") or "").strip().split())
    cleaned_email = str(record.get("email") or "").strip().lower()
    cleaned_city = " ".join(city.strip().split())

    return {
        "id": int(record["id"]),
        "name": cleaned_name,
        "username": cleaned_username,
        "email": cleaned_email,
        "city": cleaned_city,
    }


def run_ge_checks(records: list[dict]) -> dict:
    if not records:
        return {
            "passed": False,
            "failed_expectations": ["no_valid_records"],
            "total_expectations": 4,
        }

    df = pd.DataFrame(records)
    context = gx.get_context()
    data_source = context.data_sources.add_pandas(name="users_ds")
    data_asset = data_source.add_dataframe_asset(name="users_asset")
    batch_definition = data_asset.add_batch_definition_whole_dataframe(name="users_batch")

    suite = context.suites.add(gx.ExpectationSuite(name="users_quality_suite"))
    suite.add_expectation(
        gx.expectations.ExpectTableRowCountToBeBetween(min_value=1)
    )
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeUnique(column="id")
    )
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeBetween(column="id", min_value=1)
    )
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToNotBeNull(column="email")
    )

    validation_definition = context.validation_definitions.add(
        gx.ValidationDefinition(
            name="users_validation_def",
            data=batch_definition,
            suite=suite,
        )
    )
    result = validation_definition.run(batch_parameters={"dataframe": df})

    failed = [
        res.expectation_config.type
        for res in result.results
        if not res.success
    ]

    return {
        "passed": bool(result.success),
        "failed_expectations": failed,
        "total_expectations": len(result.results),
    }
