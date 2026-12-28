
from sqlalchemy import text

from ingestion.database import engine


def check_uuid_references():
    query = text("""
        WITH uuid_references AS (
            SELECT
                source.id AS source_resource_id,
                source.bundle_id,
                reference.value #>> '{}' AS referenced_full_url
            FROM fhir_resources AS source
            CROSS JOIN LATERAL
                jsonb_path_query(
                    source.resource,
                    '$.**.reference'
                ) AS reference(value)
            WHERE reference.value #>> '{}' LIKE 'urn:uuid:%'
        ),

        resolution AS (
            SELECT
                refs.source_resource_id,
                refs.bundle_id,
                refs.referenced_full_url,
                target.id AS target_resource_id
            FROM uuid_references AS refs
            LEFT JOIN fhir_resources AS target
                ON target.bundle_id = refs.bundle_id
                AND target.full_url = refs.referenced_full_url
        )

        SELECT
            COUNT(*) AS total_uuid_references,
            COUNT(target_resource_id) AS resolved_references,
            COUNT(*) - COUNT(target_resource_id)
                AS unresolved_references
        FROM resolution;
    """)

    with engine.connect() as connection:
        result = connection.execute(query).fetchone()

    total = result.total_uuid_references
    resolved = result.resolved_references
    unresolved = result.unresolved_references

    status = "PASS" if unresolved == 0 else "FAIL"

    print("\nUUID REFERENCE VALIDATION")
    print("-------------------------")
    print(f"Total UUID references: {total:,}")
    print(f"Resolved references:   {resolved:,}")
    print(f"Unresolved references: {unresolved:,}")
    print(f"Status: {status}")

    return {
        "name": "UUID Reference Validation",
        "status": status,
        "total_references": total,
        "resolved_references": resolved,
        "unresolved_references": unresolved
    }


if __name__ == "__main__":
    check_uuid_references()
