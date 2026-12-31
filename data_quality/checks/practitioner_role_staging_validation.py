
from sqlalchemy import text

from ingestion.database import engine


def validate_practitioner_role_staging():

    checks = {}

    with engine.connect() as connection:

        # 1. Source-to-staging reconciliation
        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'PractitionerRole'
        """)).scalar_one()

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role
        """)).scalar_one()

        checks["source_reconciliation"] = (
            source_count == staged_count
        )

        # 2. Child table count reconciliation
        expected_counts = {
            "stg_practitioner_role_codes": 274,
            "stg_practitioner_role_specialties": 274,
            "stg_practitioner_role_locations": 274,
            "stg_practitioner_role_telecom": 548,
            "stg_practitioner_role_telecom_extensions": 274,
            "stg_practitioner_role_practitioners": 274,
            "stg_practitioner_role_organizations": 274,
        }

        actual_counts = {}

        for table_name, expected in expected_counts.items():

            actual = connection.execute(text(
                f"SELECT COUNT(*) FROM {table_name}"
            )).scalar_one()

            actual_counts[table_name] = actual
            checks[f"{table_name}_count"] = actual == expected

        # 3. Missing required fields in main staging table
        missing_main_fields = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role
            WHERE practitioner_role_id IS NULL
               OR source_resource_id IS NULL
               OR resource IS NULL
        """)).scalar_one()

        checks["missing_main_fields"] = missing_main_fields == 0

        # 4. Missing role coding fields
        missing_codes = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role_codes
            WHERE code IS NULL
               OR system IS NULL
        """)).scalar_one()

        checks["missing_role_codes"] = missing_codes == 0

        # 5. Missing specialty coding fields
        missing_specialties = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role_specialties
            WHERE code IS NULL
               OR system IS NULL
        """)).scalar_one()

        checks["missing_specialty_codes"] = missing_specialties == 0

        # 6. Missing location reference identifiers
        missing_locations = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role_locations
            WHERE reference_system IS NULL
               OR reference_value IS NULL
        """)).scalar_one()

        checks["missing_location_references"] = missing_locations == 0

        # 7. Missing telecom fields
        missing_telecom = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role_telecom
            WHERE system IS NULL
               OR value IS NULL
        """)).scalar_one()

        checks["missing_telecom_fields"] = missing_telecom == 0

        # 8. Missing telecom extension fields
        missing_extensions = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role_telecom_extensions
            WHERE extension_url IS NULL
        """)).scalar_one()

        checks["missing_telecom_extensions"] = missing_extensions == 0

        # 9. Missing Practitioner references
        missing_practitioners = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role_practitioners
            WHERE reference_system IS NULL
               OR reference_value IS NULL
        """)).scalar_one()

        checks["missing_practitioner_references"] = (
            missing_practitioners == 0
        )

        # 10. Missing Organization references
        missing_organizations = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role_organizations
            WHERE reference_system IS NULL
               OR reference_value IS NULL
        """)).scalar_one()

        checks["missing_organization_references"] = (
            missing_organizations == 0
        )

        # 11. Duplicate PractitionerRole identifiers
        duplicate_roles = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT practitioner_role_id
                FROM stg_practitioner_role
                GROUP BY practitioner_role_id
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        checks["duplicate_role_identifiers"] = duplicate_roles == 0

        # 12. Duplicate location references within a role
        duplicate_locations = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT practitioner_role_id, reference_system,
                       reference_value
                FROM stg_practitioner_role_locations
                GROUP BY practitioner_role_id, reference_system,
                         reference_value
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        checks["duplicate_location_references"] = (
            duplicate_locations == 0
        )

        # 13. Duplicate telecom entries within a role
        duplicate_telecom = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT practitioner_role_id, system, value
                FROM stg_practitioner_role_telecom
                GROUP BY practitioner_role_id, system, value
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        checks["duplicate_telecom_entries"] = duplicate_telecom == 0

        # 14. Verify source PractitionerRole IDs match staged IDs
        mismatched_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources source
            JOIN stg_practitioner_role staged
              ON staged.source_resource_id = source.id
            WHERE source.resource ->> 'id'
                  <> staged.practitioner_role_id
        """)).scalar_one()

        checks["source_identifier_consistency"] = mismatched_ids == 0

        # 15. Verify telecom extension parent relationships
        orphan_extensions = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role_telecom_extensions extension
            LEFT JOIN stg_practitioner_role_telecom telecom
              ON extension.telecom_id = telecom.id
            WHERE telecom.id IS NULL
        """)).scalar_one()

        checks["telecom_extension_relationships"] = (
            orphan_extensions == 0
        )

        # 16. Verify all PractitionerRole records have child references
        missing_child_roles = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_role role
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_practitioner_role_practitioners practitioner
                WHERE practitioner.practitioner_role_id =
                      role.practitioner_role_id
            )
            OR NOT EXISTS (
                SELECT 1
                FROM stg_practitioner_role_organizations organization
                WHERE organization.practitioner_role_id =
                      role.practitioner_role_id
            )
        """)).scalar_one()

        checks["required_child_references"] = missing_child_roles == 0

    # Report
    passed = sum(1 for result in checks.values() if result)
    failed = len(checks) - passed

    print("\nPRACTITIONER ROLE STAGING VALIDATION")
    print("=" * 65)

    print("\nRECORD COUNTS")
    print("-" * 65)
    print(f"Source PractitionerRoles: {source_count}")
    print(f"Staged PractitionerRoles: {staged_count}")

    for table_name, count in actual_counts.items():
        print(f"{table_name}: {count}")

    print("\nVALIDATION CHECKS")
    print("-" * 65)

    for check_name, result in checks.items():
        status = "PASS" if result else "FAIL"
        print(f"{check_name}: {status}")

    print("\nVALIDATION SUMMARY")
    print("-" * 65)
    print(f"Total checks: {len(checks)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    overall_status = "PASS" if failed == 0 else "FAIL"
    print(f"Overall status: {overall_status}")

    return {
        "status": overall_status,
        "total_checks": len(checks),
        "passed": passed,
        "failed": failed,
    }


if __name__ == "__main__":
    validate_practitioner_role_staging()
