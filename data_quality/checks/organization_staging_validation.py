
from sqlalchemy import text

from ingestion.database import engine


def organization_staging_validation():

    checks = []

    def add_check(name, passed, details):
        checks.append({
            "check": name,
            "status": "PASS" if passed else "FAIL",
            "details": details,
        })

    with engine.connect() as connection:

        # 1. Source and staging record counts
        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Organization'
        """)).scalar_one()

        staged_count = connection.execute(text("""
            SELECT COUNT(*) FROM stg_organization
        """)).scalar_one()

        add_check(
            "Organization source-to-staging count",
            source_count == staged_count == 274,
            f"Source: {source_count}, Staged: {staged_count}"
        )

        # 2. Organization ID completeness
        missing_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization
            WHERE organization_id IS NULL
               OR organization_id = ''
        """)).scalar_one()

        add_check(
            "Missing organization IDs",
            missing_ids == 0,
            f"Missing IDs: {missing_ids}"
        )

        # 3. Organization ID uniqueness
        duplicate_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT organization_id
                FROM stg_organization
                GROUP BY organization_id
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        add_check(
            "Duplicate organization IDs",
            duplicate_ids == 0,
            f"Duplicate groups: {duplicate_ids}"
        )

        # 4. Source resource ID completeness
        missing_source_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization
            WHERE source_resource_id IS NULL
               OR source_resource_id = ''
        """)).scalar_one()

        add_check(
            "Missing source resource IDs",
            missing_source_ids == 0,
            f"Missing source IDs: {missing_source_ids}"
        )

        # 5. Organization name completeness
        missing_names = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization
            WHERE name IS NULL OR TRIM(name) = ''
        """)).scalar_one()

        add_check(
            "Missing organization names",
            missing_names == 0,
            f"Missing names: {missing_names}"
        )

        # 6. Active status
        inactive_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization
            WHERE active IS DISTINCT FROM TRUE
        """)).scalar_one()

        add_check(
            "Organization active status",
            inactive_count == 0,
            f"Non-active or missing records: {inactive_count}"
        )

        # 7. Identifier count reconciliation
        source_identifiers = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'identifier', '[]'::jsonb)
                 ) AS identifier
            WHERE resource_type = 'Organization'
        """)).scalar_one()

        staged_identifiers = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_identifiers
        """)).scalar_one()

        add_check(
            "Identifier count reconciliation",
            source_identifiers == staged_identifiers == 274,
            f"Source: {source_identifiers}, Staged: {staged_identifiers}"
        )

        # 8. Missing identifier system
        missing_identifier_systems = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_identifiers
            WHERE identifier_system IS NULL
               OR TRIM(identifier_system) = ''
        """)).scalar_one()

        add_check(
            "Missing identifier systems",
            missing_identifier_systems == 0,
            f"Missing systems: {missing_identifier_systems}"
        )

        # 9. Missing identifier values
        missing_identifier_values = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_identifiers
            WHERE identifier_value IS NULL
               OR TRIM(identifier_value) = ''
        """)).scalar_one()

        add_check(
            "Missing identifier values",
            missing_identifier_values == 0,
            f"Missing values: {missing_identifier_values}"
        )

        # 10. Duplicate identifier combinations
        duplicate_identifiers = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT identifier_system, identifier_value
                FROM stg_organization_identifiers
                GROUP BY identifier_system, identifier_value
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        add_check(
            "Duplicate organization identifier combinations",
            duplicate_identifiers == 0,
            f"Duplicate combinations: {duplicate_identifiers}"
        )

        # 11. Type coding count reconciliation
        source_codings = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'type', '[]'::jsonb)
                 ) AS type_item,
                 LATERAL jsonb_array_elements(
                     COALESCE(type_item->'coding', '[]'::jsonb)
                 ) AS coding
            WHERE resource_type = 'Organization'
        """)).scalar_one()

        staged_codings = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_type_codings
        """)).scalar_one()

        add_check(
            "Type coding count reconciliation",
            source_codings == staged_codings == 274,
            f"Source: {source_codings}, Staged: {staged_codings}"
        )

        # 12. Missing coding systems
        missing_coding_systems = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_type_codings
            WHERE coding_system IS NULL OR coding_system = ''
        """)).scalar_one()

        add_check(
            "Missing type coding systems",
            missing_coding_systems == 0,
            f"Missing systems: {missing_coding_systems}"
        )

        # 13. Missing coding codes
        missing_coding_codes = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_type_codings
            WHERE coding_code IS NULL OR coding_code = ''
        """)).scalar_one()

        add_check(
            "Missing type coding codes",
            missing_coding_codes == 0,
            f"Missing codes: {missing_coding_codes}"
        )

        # 14. Address count reconciliation
        source_addresses = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'address', '[]'::jsonb)
                 ) AS address
            WHERE resource_type = 'Organization'
        """)).scalar_one()

        staged_addresses = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_addresses
        """)).scalar_one()

        add_check(
            "Address count reconciliation",
            source_addresses == staged_addresses == 274,
            f"Source: {source_addresses}, Staged: {staged_addresses}"
        )

        # 15. Address required fields
        missing_address_fields = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_addresses
            WHERE city IS NULL OR city = ''
               OR state IS NULL OR state = ''
               OR country IS NULL OR country = ''
               OR postal_code IS NULL OR postal_code = ''
               OR address_lines IS NULL
               OR address_lines = '[]'::jsonb
        """)).scalar_one()

        add_check(
            "Address required fields",
            missing_address_fields == 0,
            f"Addresses with missing fields: {missing_address_fields}"
        )

        # 16. Telecom count reconciliation
        source_telecom = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'telecom', '[]'::jsonb)
                 ) AS telecom
            WHERE resource_type = 'Organization'
        """)).scalar_one()

        staged_telecom = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_telecom
        """)).scalar_one()

        add_check(
            "Telecom count reconciliation",
            source_telecom == staged_telecom == 274,
            f"Source: {source_telecom}, Staged: {staged_telecom}"
        )

        # 17. Telecom system and value
        invalid_telecom = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_telecom
            WHERE telecom_system IS NULL
               OR telecom_system = ''
               OR telecom_value IS NULL
               OR telecom_value = ''
        """)).scalar_one()

        add_check(
            "Telecom system and value completeness",
            invalid_telecom == 0,
            f"Invalid telecom entries: {invalid_telecom}"
        )

        # 18. Extension count reconciliation
        source_extensions = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'extension', '[]'::jsonb)
                 ) AS extension
            WHERE resource_type = 'Organization'
        """)).scalar_one()

        staged_extensions = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_extensions
        """)).scalar_one()

        add_check(
            "Extension count reconciliation",
            source_extensions == staged_extensions == 1156,
            f"Source: {source_extensions}, Staged: {staged_extensions}"
        )

        # 19. Extension URL completeness
        missing_extension_urls = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_extensions
            WHERE extension_url IS NULL
               OR extension_url = ''
        """)).scalar_one()

        add_check(
            "Missing extension URLs",
            missing_extension_urls == 0,
            f"Missing URLs: {missing_extension_urls}"
        )

        # 20. Extension value type and integer values
        invalid_extension_values = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization_extensions
            WHERE value_type IS DISTINCT FROM 'Integer'
               OR value_integer IS NULL
        """)).scalar_one()

        add_check(
            "Extension integer value completeness",
            invalid_extension_values == 0,
            f"Invalid extension values: {invalid_extension_values}"
        )

        # 21. Expected extension distribution
        expected_extensions = {
            "utilization-encounters-extension": 274,
            "utilization-procedures-extension": 274,
            "utilization-labs-extension": 274,
            "utilization-prescriptions-extension": 274,
            "bed-count-extension": 60,
        }

        actual_extensions = connection.execute(text("""
            SELECT
                SPLIT_PART(extension_url, '/', -1) AS extension_name,
                COUNT(*) AS record_count
            FROM stg_organization_extensions
            GROUP BY extension_url
        """)).fetchall()

        actual_extension_map = {
            row.extension_name: row.record_count
            for row in actual_extensions
        }

        add_check(
            "Extension distribution",
            actual_extension_map == expected_extensions,
            f"Expected: {expected_extensions}, Actual: {actual_extension_map}"
        )

        # 22. Parent-child relationships
        child_tables = [
            "stg_organization_identifiers",
            "stg_organization_type_codings",
            "stg_organization_addresses",
            "stg_organization_telecom",
            "stg_organization_extensions",
        ]

        orphan_counts = {}

        for table in child_tables:
            orphan_counts[table] = connection.execute(
                text(f"""
                    SELECT COUNT(*)
                    FROM {table} child
                    LEFT JOIN stg_organization parent
                        ON child.organization_id = parent.organization_id
                    WHERE parent.organization_id IS NULL
                """)
            ).scalar_one()

        total_orphans = sum(orphan_counts.values())

        add_check(
            "Organization parent-child relationships",
            total_orphans == 0,
            f"Orphan counts: {orphan_counts}"
        )

        # 23. Original FHIR resource consistency
        # source.id is BIGINT; source_resource_id is TEXT.
        # Cast source.id to TEXT before joining.
        json_mismatches = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_organization staged
            LEFT JOIN fhir_resources source
                ON staged.source_resource_id = source.id::TEXT
            WHERE source.id IS NULL
               OR source.resource IS DISTINCT FROM staged.source_resource
               OR staged.organization_id
                    IS DISTINCT FROM staged.source_resource->>'id'
               OR staged.active
                    IS DISTINCT FROM (staged.source_resource->>'active')::BOOLEAN
               OR staged.name
                    IS DISTINCT FROM staged.source_resource->>'name'
        """)).scalar_one()

        add_check(
            "Original FHIR resource consistency",
            json_mismatches == 0,
            f"Mismatched records: {json_mismatches}"
        )

        # 24. Source resource mapping uniqueness
        duplicate_source_mapping = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT source_resource_id
                FROM stg_organization
                GROUP BY source_resource_id
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        add_check(
            "Duplicate source resource mappings",
            duplicate_source_mapping == 0,
            f"Duplicate mappings: {duplicate_source_mapping}"
        )

    # Validation report
    passed = sum(
        check["status"] == "PASS"
        for check in checks
    )

    failed = len(checks) - passed

    print("\nORGANIZATION STAGING DATA QUALITY VALIDATION")
    print("=" * 75)

    for index, check in enumerate(checks, start=1):
        print(
            f"{index:02d}. {check['check']}: "
            f"{check['status']}"
        )
        print(f"    {check['details']}")

    print("\nVALIDATION SUMMARY")
    print("=" * 75)
    print(f"Total checks: {len(checks)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    status = "PASS" if failed == 0 else "FAIL"
    print(f"Overall status: {status}")

    return {
        "check": "Organization Staging Validation",
        "status": status,
        "total_checks": len(checks),
        "passed": passed,
        "failed": failed,
        "details": checks,
    }


if __name__ == "__main__":
    organization_staging_validation()
