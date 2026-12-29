
from sqlalchemy import text

from ingestion.database import engine


def validate_condition_staging():

    print("\nCONDITION STAGING DATA VALIDATION")
    print("---------------------------------")

    with engine.connect() as connection:

        checks = {
            "Source Condition count": """
                SELECT COUNT(*)
                FROM fhir_resources
                WHERE resource_type = 'Condition'
            """,

            "Staged Condition count": """
                SELECT COUNT(*)
                FROM stg_condition
            """,

            "Missing condition IDs": """
                SELECT COUNT(*)
                FROM stg_condition
                WHERE condition_id IS NULL
                   OR TRIM(condition_id) = ''
            """,

            "Missing patient references": """
                SELECT COUNT(*)
                FROM stg_condition
                WHERE patient_reference IS NULL
                   OR TRIM(patient_reference) = ''
            """,

            "Missing condition codes": """
                SELECT COUNT(*)
                FROM stg_condition
                WHERE condition_code IS NULL
                   OR TRIM(condition_code) = ''
            """,

            "Missing condition displays": """
                SELECT COUNT(*)
                FROM stg_condition
                WHERE condition_display IS NULL
                   OR TRIM(condition_display) = ''
            """,

            "Duplicate condition IDs": """
                SELECT COUNT(*)
                FROM (
                    SELECT condition_id
                    FROM stg_condition
                    GROUP BY condition_id
                    HAVING COUNT(*) > 1
                ) duplicates
            """,

            "Missing onset dates": """
                SELECT COUNT(*)
                FROM stg_condition
                WHERE onset_datetime IS NULL
            """
        }

        results = {}

        for check, query in checks.items():
            results[check] = connection.execute(
                text(query)
            ).scalar_one()

        clinical_distribution = connection.execute(text("""
            SELECT clinical_status, COUNT(*)
            FROM stg_condition
            GROUP BY clinical_status
            ORDER BY clinical_status;
        """)).fetchall()

        verification_distribution = connection.execute(text("""
            SELECT verification_status, COUNT(*)
            FROM stg_condition
            GROUP BY verification_status
            ORDER BY verification_status;
        """)).fetchall()

    print("\nVALIDATION RESULTS")
    print("------------------")

    for check, result in results.items():
        print(f"{check}: {result}")

    print("\nCLINICAL STATUS DISTRIBUTION")
    print("----------------------------")

    for status, count in clinical_distribution:
        print(f"{status}: {count}")

    print("\nVERIFICATION STATUS DISTRIBUTION")
    print("---------------------------------")

    for status, count in verification_distribution:
        print(f"{status}: {count}")

    passed = (
        results["Source Condition count"]
        == results["Staged Condition count"]
        and results["Missing condition IDs"] == 0
        and results["Missing patient references"] == 0
        and results["Missing condition codes"] == 0
        and results["Duplicate condition IDs"] == 0
    )

    print("\nOverall status:", "PASS" if passed else "FAIL")


if __name__ == "__main__":
    validate_condition_staging()
