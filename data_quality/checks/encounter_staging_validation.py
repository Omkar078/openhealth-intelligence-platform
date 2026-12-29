
from sqlalchemy import text

from ingestion.database import engine


def validate_encounter_staging():

    print("\nENCOUNTER STAGING DATA VALIDATION")
    print("---------------------------------")

    with engine.connect() as connection:

        checks = {
            "Source Encounter count": """
                SELECT COUNT(*)
                FROM fhir_resources
                WHERE resource_type = 'Encounter'
            """,

            "Staged Encounter count": """
                SELECT COUNT(*)
                FROM stg_encounter
            """,

            "Missing encounter IDs": """
                SELECT COUNT(*)
                FROM stg_encounter
                WHERE encounter_id IS NULL
                   OR TRIM(encounter_id) = ''
            """,

            "Missing patient references": """
                SELECT COUNT(*)
                FROM stg_encounter
                WHERE patient_reference IS NULL
                   OR TRIM(patient_reference) = ''
            """,

            "Duplicate encounter IDs": """
                SELECT COUNT(*)
                FROM (
                    SELECT encounter_id
                    FROM stg_encounter
                    GROUP BY encounter_id
                    HAVING COUNT(*) > 1
                ) duplicates
            """,

            "Missing start dates": """
                SELECT COUNT(*)
                FROM stg_encounter
                WHERE start_datetime IS NULL
            """,

            "Invalid date ranges": """
                SELECT COUNT(*)
                FROM stg_encounter
                WHERE start_datetime IS NOT NULL
                  AND end_datetime IS NOT NULL
                  AND end_datetime < start_datetime
            """
        }

        results = {}

        for check, query in checks.items():
            results[check] = connection.execute(
                text(query)
            ).scalar_one()

        status_distribution = connection.execute(text("""
            SELECT status, COUNT(*)
            FROM stg_encounter
            GROUP BY status
            ORDER BY status;
        """)).fetchall()

        class_distribution = connection.execute(text("""
            SELECT encounter_class, COUNT(*)
            FROM stg_encounter
            GROUP BY encounter_class
            ORDER BY encounter_class;
        """)).fetchall()

    print("\nVALIDATION RESULTS")
    print("------------------")

    for check, result in results.items():
        print(f"{check}: {result}")

    print("\nENCOUNTER STATUS DISTRIBUTION")
    print("-----------------------------")

    for status, count in status_distribution:
        print(f"{status}: {count}")

    print("\nENCOUNTER CLASS DISTRIBUTION")
    print("---------------------------")

    for encounter_class, count in class_distribution:
        print(f"{encounter_class}: {count}")

    passed = (
        results["Source Encounter count"]
        == results["Staged Encounter count"]
        and results["Missing encounter IDs"] == 0
        and results["Missing patient references"] == 0
        and results["Duplicate encounter IDs"] == 0
        and results["Invalid date ranges"] == 0
    )

    print("\nOverall status:", "PASS" if passed else "FAIL")


if __name__ == "__main__":
    validate_encounter_staging()
