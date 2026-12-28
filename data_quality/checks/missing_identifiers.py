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

    print("\nMISSING IDENTIFIER CHECK")
    print("------------------------")

    if not results:
        print("PASS: All resources have resourceType and id.")
    else:
        print(f"FAIL: Found {len(results)} resources with missing identifiers.")

        for row in results[:20]:
            print(row)


if __name__ == "__main__":
    check_missing_identifiers()
