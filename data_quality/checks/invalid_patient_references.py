from sqlalchemy import text

from ingestion.database import engine


def check_invalid_patient_references():
    query = text("""
        SELECT
            r.resource_type,
            r.resource_id,
            r.patient_reference
        FROM fhir_resources r
        LEFT JOIN fhir_resources p
            ON p.resource_type = 'Patient'
            AND p.resource_id = SPLIT_PART(r.patient_reference, '/', 2)
        WHERE r.patient_reference LIKE 'Patient/%'
          AND p.id IS NULL;
    """)

    with engine.connect() as connection:
        results = connection.execute(query).fetchall()

    failed_records = len(results)
    status = "PASS" if failed_records == 0 else "FAIL"

    print("\nINVALID PATIENT REFERENCE CHECK")
    print("--------------------------------")
    print(f"{status}: {failed_records} invalid patient references found.")

    return {
        "name": "Invalid Patient Reference Check",
        "status": status,
        "failed_records": failed_records
    }


if __name__ == "__main__":
    check_invalid_patient_references()