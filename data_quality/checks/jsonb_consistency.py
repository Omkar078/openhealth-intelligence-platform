from sqlalchemy import text

from ingestion.database import engine


def check_jsonb_consistency():
    query = text("""
        SELECT
            id,
            resource_type,
            resource_id,
            resource->>'resourceType' AS json_resource_type,
            resource->>'id' AS json_resource_id
        FROM fhir_resources
        WHERE resource->>'resourceType' IS DISTINCT FROM resource_type
           OR resource->>'id' IS DISTINCT FROM resource_id;
    """)

    with engine.connect() as connection:
        results = connection.execute(query).fetchall()

    failed_records = len(results)
    status = "PASS" if failed_records == 0 else "FAIL"

    print("\nFHIR JSONB CONSISTENCY CHECK")
    print("----------------------------")
    print(f"{status}: {failed_records} inconsistent resources found.")

    for row in results[:20]:
        print(row)

    return {
        "name": "FHIR JSONB Consistency",
        "status": status,
        "failed_records": failed_records
    }


if __name__ == "__main__":
    check_jsonb_consistency()
    