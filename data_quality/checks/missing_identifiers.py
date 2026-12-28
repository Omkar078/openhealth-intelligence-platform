from sqlalchemy import text

from ingestion.database import engine


def check_missing_identifiers():
    query = text("""
        SELECT
            resource_type,
            resource_id,
            bundle_id
        FROM fhir_resources
        WHERE resource_type IS NULL
           OR TRIM(resource_type) = ''
           OR resource_id IS NULL
           OR TRIM(resource_id) = '';
    """)

    with engine.connect() as connection:
        results = connection.execute(query).fetchall()

    failed_records = len(results)
    status = "PASS" if failed_records == 0 else "FAIL"

    print("\nMISSING IDENTIFIER CHECK")
    print("------------------------")
    print(f"{status}: {failed_records} resources with missing identifiers.")

    return {
        "name": "Missing Identifier Check",
        "status": status,
        "failed_records": failed_records
    }


if __name__ == "__main__":
    check_missing_identifiers()