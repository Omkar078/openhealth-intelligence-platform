from sqlalchemy import text

from ingestion.database import engine


def check_duplicate_resources():
    query = text("""
        SELECT
            bundle_id,
            resource_type,
            resource_id,
            COUNT(*) AS duplicate_count
        FROM fhir_resources
        GROUP BY
            bundle_id,
            resource_type,
            resource_id
        HAVING COUNT(*) > 1;
    """)

    with engine.connect() as connection:
        results = connection.execute(query).fetchall()

    failed_records = len(results)
    status = "PASS" if failed_records == 0 else "FAIL"

    print("\nDUPLICATE FHIR RESOURCE CHECK")
    print("-----------------------------")
    print(f"{status}: {failed_records} duplicate groups found.")

    return {
        "name": "Duplicate Resource Check",
        "status": status,
        "failed_records": failed_records
    }


if __name__ == "__main__":
    check_duplicate_resources()