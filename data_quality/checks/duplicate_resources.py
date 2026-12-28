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
        HAVING COUNT(*) > 1
        ORDER BY duplicate_count DESC;
    """)

    with engine.connect() as connection:
        results = connection.execute(query).fetchall()

    print("\nDUPLICATE FHIR RESOURCE CHECK")
    print("-----------------------------")

    if not results:
        print("PASS: No duplicate resources found.")
    else:
        print(f"FAIL: Found {len(results)} duplicate groups.")

        for row in results:
            print(row)


if __name__ == "__main__":
    check_duplicate_resources()
