
from sqlalchemy import text

from ingestion.database import engine


def diagnose_location_mismatches():
    query = """
        SELECT
            COUNT(*) FILTER (
                WHERE staged.location_id IS DISTINCT FROM source.resource->>'id'
            ) AS location_id_mismatches,

            COUNT(*) FILTER (
                WHERE staged.status IS DISTINCT FROM source.resource->>'status'
            ) AS status_mismatches,

            COUNT(*) FILTER (
                WHERE staged.name IS DISTINCT FROM source.resource->>'name'
            ) AS name_mismatches,

            COUNT(*) FILTER (
                WHERE staged.address_city IS DISTINCT FROM source.resource->'address'->>'city'
            ) AS city_mismatches,

            COUNT(*) FILTER (
                WHERE staged.address_state IS DISTINCT FROM source.resource->'address'->>'state'
            ) AS state_mismatches,

            COUNT(*) FILTER (
                WHERE staged.address_postal_code IS DISTINCT FROM source.resource->'address'->>'postalCode'
            ) AS postal_code_mismatches,

            COUNT(*) FILTER (
                WHERE staged.address_country IS DISTINCT FROM source.resource->'address'->>'country'
            ) AS country_mismatches,

            COUNT(*) FILTER (
                WHERE staged.latitude IS DISTINCT FROM
                    (source.resource->'position'->>'latitude')::NUMERIC
            ) AS latitude_mismatches,

            COUNT(*) FILTER (
                WHERE staged.longitude IS DISTINCT FROM
                    (source.resource->'position'->>'longitude')::NUMERIC
            ) AS longitude_mismatches,

            COUNT(*) FILTER (
                WHERE staged.address_line IS DISTINCT FROM
                    COALESCE(source.resource->'address'->'line', 'null'::JSONB)
            ) AS address_line_mismatches,

            COUNT(*) FILTER (
                WHERE staged.identifiers IS DISTINCT FROM
                    COALESCE(source.resource->'identifier', '[]'::JSONB)
            ) AS identifier_mismatches,

            COUNT(*) FILTER (
                WHERE staged.telecom IS DISTINCT FROM
                    COALESCE(source.resource->'telecom', '[]'::JSONB)
            ) AS telecom_mismatches,

            COUNT(*) FILTER (
                WHERE staged.managing_organization_reference IS DISTINCT FROM
                    source.resource->'managingOrganization'->>'reference'
            ) AS managing_org_reference_mismatches,

            COUNT(*) FILTER (
                WHERE staged.managing_organization_display IS DISTINCT FROM
                    source.resource->'managingOrganization'->>'display'
            ) AS managing_org_display_mismatches

        FROM stg_location staged
        JOIN fhir_resources source
            ON staged.source_resource_id = source.id
        WHERE source.resource_type = 'Location';
    """

    sample_query = """
        SELECT
            staged.location_id,
            source.resource->'managingOrganization' AS source_managing_organization,
            staged.managing_organization_reference,
            source.resource->'address'->'line' AS source_address_line,
            staged.address_line,
            source.resource->'identifier' AS source_identifiers,
            staged.identifiers
        FROM stg_location staged
        JOIN fhir_resources source
            ON staged.source_resource_id = source.id
        WHERE source.resource_type = 'Location'
        LIMIT 5;
    """

    with engine.connect() as connection:
        results = connection.execute(text(query)).mappings().one()

        print("\nLOCATION FIELD MISMATCH DIAGNOSTICS")
        print("=" * 65)

        for field, count in results.items():
            print(f"{field}: {count}")

        print("\nSAMPLE SOURCE AND STAGED VALUES")
        print("=" * 65)

        samples = connection.execute(
            text(sample_query)
        ).mappings().all()

        for index, sample in enumerate(samples, start=1):
            print(f"\nSAMPLE {index}")
            print("-" * 65)

            for field, value in sample.items():
                print(f"{field}: {value}")


if __name__ == "__main__":
    diagnose_location_mismatches()
