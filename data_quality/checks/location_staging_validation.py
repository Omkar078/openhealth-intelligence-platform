
from sqlalchemy import text

from ingestion.database import engine


def run_location_staging_validation():
    errors = []

    print("\nLOCATION STAGING VALIDATION")
    print("=" * 65)

    with engine.connect() as connection:

        # 1. Source and staging reconciliation
        source_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM fhir_resources
                WHERE resource_type = 'Location'
            """)
        ).scalar_one()

        staged_count = connection.execute(
            text("SELECT COUNT(*) FROM stg_location")
        ).scalar_one()

        print("\nRECORD RECONCILIATION")
        print("-" * 65)
        print(f"Source Location count: {source_count}")
        print(f"Staged Location count: {staged_count}")

        if source_count != staged_count:
            errors.append("Source and staging counts do not match.")

        # 2. Required field validation
        required_fields = connection.execute(
            text("""
                SELECT
                    COUNT(*) FILTER (
                        WHERE location_id IS NULL
                    ) AS missing_ids,

                    COUNT(*) FILTER (
                        WHERE status IS NULL
                    ) AS missing_status,

                    COUNT(*) FILTER (
                        WHERE source_resource_id IS NULL
                    ) AS missing_source_ids,

                    COUNT(*) FILTER (
                        WHERE resource IS NULL
                    ) AS missing_resources

                FROM stg_location
            """)
        ).mappings().one()

        print("\nMISSING REQUIRED FIELDS")
        print("-" * 65)

        for field, count in required_fields.items():
            print(f"{field}: {count}")

            if count > 0:
                errors.append(f"Missing required field: {field}")

        # 3. Duplicate Location IDs
        duplicate_ids = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM (
                    SELECT location_id
                    FROM stg_location
                    GROUP BY location_id
                    HAVING COUNT(*) > 1
                ) duplicates
            """)
        ).scalar_one()

        print(f"\nDuplicate Location IDs: {duplicate_ids}")

        if duplicate_ids > 0:
            errors.append("Duplicate Location IDs found.")

        # 4. Source resource link validation
        invalid_source_links = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_location staged
                LEFT JOIN fhir_resources source
                    ON staged.source_resource_id = source.id
                WHERE source.id IS NULL
                   OR source.resource_type != 'Location'
            """)
        ).scalar_one()

        print(f"Invalid source resource links: {invalid_source_links}")

        if invalid_source_links > 0:
            errors.append("Invalid source resource links found.")

        # 5. Raw JSON consistency
        raw_json_mismatches = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_location staged
                JOIN fhir_resources source
                    ON staged.source_resource_id = source.id
                WHERE staged.resource IS DISTINCT FROM source.resource
            """)
        ).scalar_one()

        print(f"Raw JSON mismatches: {raw_json_mismatches}")

        if raw_json_mismatches > 0:
            errors.append("Raw JSON does not match source resources.")

        # 6. Extracted field consistency
        extraction_mismatches = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_location staged
                JOIN fhir_resources source
                    ON staged.source_resource_id = source.id
                WHERE
                    staged.location_id IS DISTINCT FROM
                        source.resource->>'id'

                    OR staged.status IS DISTINCT FROM
                        source.resource->>'status'

                    OR staged.name IS DISTINCT FROM
                        source.resource->>'name'

                    OR staged.address_city IS DISTINCT FROM
                        source.resource->'address'->>'city'

                    OR staged.address_state IS DISTINCT FROM
                        source.resource->'address'->>'state'

                    OR staged.address_postal_code IS DISTINCT FROM
                        source.resource->'address'->>'postalCode'

                    OR staged.address_country IS DISTINCT FROM
                        source.resource->'address'->>'country'

                    OR staged.latitude IS DISTINCT FROM
                        (source.resource->'position'->>'latitude')::NUMERIC

                    OR staged.longitude IS DISTINCT FROM
                        (source.resource->'position'->>'longitude')::NUMERIC

                    OR staged.address_line IS DISTINCT FROM
                        COALESCE(
                            source.resource->'address'->'line',
                            'null'::JSONB
                        )

                    OR staged.identifiers IS DISTINCT FROM
                        COALESCE(
                            source.resource->'identifier',
                            '[]'::JSONB
                        )

                    OR staged.telecom IS DISTINCT FROM
                        COALESCE(
                            source.resource->'telecom',
                            '[]'::JSONB
                        )

                    OR staged.managing_organization_reference IS DISTINCT FROM
                        source.resource->'managingOrganization'->>'reference'

                    OR staged.managing_organization_display IS DISTINCT FROM
                        source.resource->'managingOrganization'->>'display'

                    OR staged.managing_organization_identifier_system IS DISTINCT FROM
                        source.resource->'managingOrganization'->'identifier'->>'system'

                    OR staged.managing_organization_identifier_value IS DISTINCT FROM
                        source.resource->'managingOrganization'->'identifier'->>'value'
            """)
        ).scalar_one()

        print(f"Extracted field mismatches: {extraction_mismatches}")

        if extraction_mismatches > 0:
            errors.append("Extracted fields do not match source resources.")

        # 7. Location status distribution
        status_distribution = connection.execute(
            text("""
                SELECT status, COUNT(*) AS record_count
                FROM stg_location
                GROUP BY status
                ORDER BY status
            """)
        ).mappings().all()

        print("\nLOCATION STATUS DISTRIBUTION")
        print("-" * 65)

        for row in status_distribution:
            print(f"{row['status']}: {row['record_count']}")

        # 8. Coordinate validation
        coordinate_issues = connection.execute(
            text("""
                SELECT
                    COUNT(*) FILTER (
                        WHERE (latitude IS NULL AND longitude IS NOT NULL)
                           OR (latitude IS NOT NULL AND longitude IS NULL)
                    ) AS incomplete_coordinates,

                    COUNT(*) FILTER (
                        WHERE latitude IS NOT NULL
                          AND (latitude < -90 OR latitude > 90)
                    ) AS invalid_latitudes,

                    COUNT(*) FILTER (
                        WHERE longitude IS NOT NULL
                          AND (longitude < -180 OR longitude > 180)
                    ) AS invalid_longitudes

                FROM stg_location
            """)
        ).mappings().one()

        print("\nCOORDINATE VALIDATION")
        print("-" * 65)

        for field, count in coordinate_issues.items():
            print(f"{field}: {count}")

            if count > 0:
                errors.append(f"Coordinate validation issue: {field}")

        # 9. Optional field completeness
        optional_completeness = connection.execute(
            text("""
                SELECT
                    COUNT(*) FILTER (
                        WHERE name IS NULL
                    ) AS missing_names,

                    COUNT(*) FILTER (
                        WHERE address_city IS NULL
                    ) AS missing_cities,

                    COUNT(*) FILTER (
                        WHERE latitude IS NULL
                    ) AS missing_latitudes,

                    COUNT(*) FILTER (
                        WHERE longitude IS NULL
                    ) AS missing_longitudes,

                    COUNT(*) FILTER (
                        WHERE managing_organization_reference IS NULL
                    ) AS missing_direct_references,

                    COUNT(*) FILTER (
                        WHERE managing_organization_identifier_system IS NULL
                    ) AS missing_managing_org_identifier_systems,

                    COUNT(*) FILTER (
                        WHERE managing_organization_identifier_value IS NULL
                    ) AS missing_managing_org_identifier_values,

                    COUNT(*) FILTER (
                        WHERE jsonb_array_length(identifiers) = 0
                    ) AS locations_without_identifiers,

                    COUNT(*) FILTER (
                        WHERE jsonb_array_length(telecom) = 0
                    ) AS locations_without_telecom

                FROM stg_location
            """)
        ).mappings().one()

        print("\nOPTIONAL FIELD COMPLETENESS")
        print("-" * 65)

        for field, count in optional_completeness.items():
            print(f"{field}: {count}")

        # 10. ManagingOrganization identifier validation
        managing_org_issues = connection.execute(
            text("""
                SELECT
                    COUNT(*) FILTER (
                        WHERE source.resource->'managingOrganization'
                              ->'identifier' IS NOT NULL
                          AND (
                              staged.managing_organization_identifier_system IS NULL
                              OR staged.managing_organization_identifier_value IS NULL
                          )
                    ) AS incomplete_identifiers

                FROM stg_location staged
                JOIN fhir_resources source
                    ON staged.source_resource_id = source.id
                WHERE source.resource_type = 'Location'
            """)
        ).mappings().one()

        print("\nMANAGING ORGANIZATION VALIDATION")
        print("-" * 65)

        for field, count in managing_org_issues.items():
            print(f"{field}: {count}")

            if count > 0:
                errors.append(
                    "ManagingOrganization identifier fields are incomplete."
                )

    # 11. Final validation summary
    print("\nVALIDATION SUMMARY")
    print("=" * 65)

    if errors:
        print(f"Total validation errors: {len(errors)}")

        for error in errors:
            print(f"- {error}")

        print("\nOverall status: FAIL")

        return {
            "check": "location_staging_validation",
            "status": "FAIL",
            "errors": errors,
        }

    print("Total validation errors: 0")
    print("Overall status: PASS")

    return {
        "check": "location_staging_validation",
        "status": "PASS",
        "errors": [],
    }


if __name__ == "__main__":
    run_location_staging_validation()
