
from sqlalchemy import text

from ingestion.database import engine


def run_practitioner_staging_validation():
    errors = {}

    print("\nPRACTITIONER STAGING VALIDATION")
    print("=" * 65)

    with engine.connect() as connection:

        # 1. Record reconciliation
        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Practitioner'
        """)).scalar_one()

        staged_count = connection.execute(text("""
            SELECT COUNT(*) FROM stg_practitioner
        """)).scalar_one()

        print("\nRECORD RECONCILIATION")
        print("-" * 65)
        print(f"Source Practitioner records: {source_count}")
        print(f"Staged Practitioner records: {staged_count}")

        errors["practitioner_count_mismatch"] = (
            source_count != staged_count
        )

        # 2. Required field validation
        required_fields = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (WHERE practitioner_id IS NULL) AS missing_ids,
                COUNT(*) FILTER (WHERE active IS NULL) AS missing_active,
                COUNT(*) FILTER (WHERE gender IS NULL) AS missing_gender,
                COUNT(*) FILTER (WHERE resource IS NULL) AS missing_resources
            FROM stg_practitioner
        """)).mappings().one()

        print("\nMISSING REQUIRED FIELDS")
        print("-" * 65)

        for field, count in required_fields.items():
            print(f"{field}: {count}")
            errors[field] = count > 0

        # 3. Duplicate Practitioner IDs
        duplicate_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT practitioner_id
                FROM stg_practitioner
                GROUP BY practitioner_id
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        print(f"\nDuplicate Practitioner IDs: {duplicate_ids}")
        errors["duplicate_practitioner_ids"] = duplicate_ids > 0

        # 4. Source link validation
        invalid_source_links = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner s
            LEFT JOIN fhir_resources f
                ON s.source_resource_id = f.id
            WHERE f.id IS NULL
               OR f.resource_type != 'Practitioner'
        """)).scalar_one()

        print(f"Invalid source links: {invalid_source_links}")
        errors["invalid_source_links"] = invalid_source_links > 0

        # 5. Raw JSON consistency
        raw_mismatches = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner s
            JOIN fhir_resources f
                ON s.source_resource_id = f.id
            WHERE s.resource IS DISTINCT FROM f.resource
        """)).scalar_one()

        print(f"Raw resource mismatches: {raw_mismatches}")
        errors["raw_resource_mismatches"] = raw_mismatches > 0

        # 6. Extracted parent field consistency
        parent_mismatches = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner s
            JOIN fhir_resources f
                ON s.source_resource_id = f.id
            WHERE s.practitioner_id IS DISTINCT FROM f.resource->>'id'
               OR s.active IS DISTINCT FROM
                    (f.resource->>'active')::BOOLEAN
               OR s.gender IS DISTINCT FROM f.resource->>'gender'
        """)).scalar_one()

        print(f"Parent field mismatches: {parent_mismatches}")
        errors["parent_field_mismatches"] = parent_mismatches > 0

        # 7. Child table reconciliation
        child_tables = {
            "names": (
                "stg_practitioner_names",
                "$.name"
            ),
            "addresses": (
                "stg_practitioner_addresses",
                "$.address"
            ),
            "telecom": (
                "stg_practitioner_telecom",
                "$.telecom"
            ),
            "identifiers": (
                "stg_practitioner_identifiers",
                "$.identifier"
            ),
            "extensions": (
                "stg_practitioner_extensions",
                "$.extension"
            ),
        }

        print("\nCHILD TABLE RECONCILIATION")
        print("-" * 65)

        for label, (table, json_path) in child_tables.items():
            source_total = connection.execute(text("""
                SELECT COALESCE(
                    SUM(jsonb_array_length(
                        COALESCE(
                            resource #> CAST(:json_path AS text[]),
                            '[]'::jsonb
                        )
                    )), 0
                )
                FROM fhir_resources
                WHERE resource_type = 'Practitioner'
            """), {"json_path": json_path.replace("$.", "{}").format(
                ""
            ).split(".")}).scalar_one()

            staged_total = connection.execute(
                text(f"SELECT COUNT(*) FROM {table}")
            ).scalar_one()

            print(
                f"{label}: source={source_total}, "
                f"staged={staged_total}"
            )

            errors[f"{label}_count_mismatch"] = (
                source_total != staged_total
            )

        source_telecom_extensions = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources f
            CROSS JOIN LATERAL jsonb_array_elements(
                COALESCE(f.resource->'telecom', '[]'::jsonb)
            ) telecom
            CROSS JOIN LATERAL jsonb_array_elements(
                COALESCE(telecom->'extension', '[]'::jsonb)
            ) extension
            WHERE f.resource_type = 'Practitioner'
        """)).scalar_one()

        staged_telecom_extensions = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_telecom_extensions
        """)).scalar_one()

        print(
            f"Telecom extensions: source={source_telecom_extensions}, "
            f"staged={staged_telecom_extensions}"
        )

        errors["telecom_extension_count_mismatch"] = (
            source_telecom_extensions != staged_telecom_extensions
        )

        # 8. Duplicate NPI validation
        duplicate_npis = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT identifier_value
                FROM stg_practitioner_identifiers
                WHERE identifier_system =
                    'http://hl7.org/fhir/sid/us-npi'
                GROUP BY identifier_value
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        print("\nIDENTIFIER VALIDATION")
        print("-" * 65)
        print(f"Duplicate NPI values: {duplicate_npis}")
        errors["duplicate_npi_values"] = duplicate_npis > 0

        # 9. Foreign key relationship validation
        invalid_child_links = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT n.practitioner_id
                FROM stg_practitioner_names n
                LEFT JOIN stg_practitioner p
                    ON n.practitioner_id = p.practitioner_id
                WHERE p.practitioner_id IS NULL

                UNION ALL

                SELECT a.practitioner_id
                FROM stg_practitioner_addresses a
                LEFT JOIN stg_practitioner p
                    ON a.practitioner_id = p.practitioner_id
                WHERE p.practitioner_id IS NULL

                UNION ALL

                SELECT t.practitioner_id
                FROM stg_practitioner_telecom t
                LEFT JOIN stg_practitioner p
                    ON t.practitioner_id = p.practitioner_id
                WHERE p.practitioner_id IS NULL

                UNION ALL

                SELECT i.practitioner_id
                FROM stg_practitioner_identifiers i
                LEFT JOIN stg_practitioner p
                    ON i.practitioner_id = p.practitioner_id
                WHERE p.practitioner_id IS NULL

                UNION ALL

                SELECT e.practitioner_id
                FROM stg_practitioner_extensions e
                LEFT JOIN stg_practitioner p
                    ON e.practitioner_id = p.practitioner_id
                WHERE p.practitioner_id IS NULL

                UNION ALL

                SELECT te.practitioner_telecom_id::VARCHAR
                FROM stg_practitioner_telecom_extensions te
                LEFT JOIN stg_practitioner_telecom t
                    ON te.practitioner_telecom_id = t.id
                WHERE t.id IS NULL
            ) invalid_links
        """)).scalar_one()

        print(f"Invalid child relationships: {invalid_child_links}")
        errors["invalid_child_relationships"] = (
            invalid_child_links > 0
        )

        # 10. Telecom extension value validation
        invalid_telecom_extensions = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_practitioner_telecom_extensions
            WHERE extension_url IS NULL
               OR value_boolean IS NULL
        """)).scalar_one()

        print(
            f"Invalid telecom extensions: "
            f"{invalid_telecom_extensions}"
        )
        errors["invalid_telecom_extensions"] = (
            invalid_telecom_extensions > 0
        )

        # 11. Optional field profile
        optional_profile = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (WHERE active = FALSE) AS inactive,
                COUNT(*) FILTER (
                    WHERE gender NOT IN ('male', 'female', 'other', 'unknown')
                ) AS unexpected_gender_values
            FROM stg_practitioner
        """)).mappings().one()

        print("\nDATA PROFILE")
        print("-" * 65)
        print(f"Inactive practitioners: {optional_profile['inactive']}")
        print(
            "Unexpected gender values: "
            f"{optional_profile['unexpected_gender_values']}"
        )

        errors["unexpected_gender_values"] = (
            optional_profile["unexpected_gender_values"] > 0
        )

    total_errors = sum(errors.values())

    print("\nVALIDATION SUMMARY")
    print("=" * 65)
    print(f"Total validation errors: {total_errors}")

    status = "PASS" if total_errors == 0 else "FAIL"
    print(f"Practitioner staging validation: {status}")

    return {
        "check_name": "Practitioner staging validation",
        "status": status,
        "total_errors": total_errors,
        "errors": errors,
    }


if __name__ == "__main__":
    run_practitioner_staging_validation()
