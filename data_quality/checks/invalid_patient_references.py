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

    print("\nINVALID PATIENT REFERENCE CHECK")
    print("--------------------------------")

    if not results:
        print("PASS: No invalid patient references found.")
    else:
        print(f"FAIL: Found {len(results)} invalid patient references.")

        for row in results[:20]:
            print(row)


if __name__ == "__main__":
    check_invalid_patient_references()
