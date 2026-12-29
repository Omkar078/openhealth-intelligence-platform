
from sqlalchemy import text

from ingestion.database import engine


def validate_patient_staging():

    print("\nPATIENT STAGING DATA VALIDATION")
    print("--------------------------------")

    checks = {}

    with engine.connect() as connection:

        checks["Source Patient count"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Patient';
        """)).scalar_one()

        checks["Staged Patient count"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_patient;
        """)).scalar_one()

        checks["Missing patient IDs"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_patient
            WHERE patient_id IS NULL OR TRIM(patient_id) = '';
        """)).scalar_one()

        checks["Missing birth dates"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_patient
            WHERE birth_date IS NULL;
        """)).scalar_one()

        checks["Duplicate patient IDs"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT patient_id
                FROM stg_patient
                GROUP BY patient_id
                HAVING COUNT(*) > 1
            ) duplicates;
        """)).scalar_one()

        checks["Missing deceased status"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_patient
            WHERE deceased IS NULL;
        """)).scalar_one()

        deceased_distribution = connection.execute(text("""
            SELECT deceased, COUNT(*)
            FROM stg_patient
            GROUP BY deceased
            ORDER BY deceased NULLS FIRST;
        """)).fetchall()

    print("\nVALIDATION RESULTS")
    print("------------------")

    for check, result in checks.items():
        print(f"{check}: {result}")

    print("\nDECEASED STATUS DISTRIBUTION")
    print("---------------------------")

    for status, count in deceased_distribution:
        print(f"{status}: {count}")

    passed = (
        checks["Source Patient count"] == checks["Staged Patient count"]
        and checks["Missing patient IDs"] == 0
        and checks["Missing birth dates"] == 0
        and checks["Duplicate patient IDs"] == 0
    )

    print("\nOverall status:", "PASS" if passed else "FAIL")


if __name__ == "__main__":
    validate_patient_staging()
