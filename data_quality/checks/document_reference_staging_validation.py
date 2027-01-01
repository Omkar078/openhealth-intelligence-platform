
from sqlalchemy import text

from ingestion.database import engine


def run_check(connection, name, query, expected=0):
    """Execute a SQL validation check."""

    actual = connection.execute(text(query)).scalar_one()
    passed = actual == expected

    print(
        f"{'PASS' if passed else 'FAIL'}: {name} "
        f"(actual={actual}, expected={expected})"
    )

    return {
        "name": name,
        "status": "PASS" if passed else "FAIL",
        "actual": actual,
        "expected": expected,
    }


def validate_document_reference_staging():

    print("\nDOCUMENTREFERENCE STAGING DATA QUALITY VALIDATION")
    print("=" * 75)

    checks = []

    with engine.connect() as connection:

        # --------------------------------------------------
        # 1. SOURCE AND MAIN TABLE RECONCILIATION
        # --------------------------------------------------

        checks.append(run_check(
            connection,
            "Source and main table count reconciliation",
            """
            SELECT
                ABS(
                    (
                        SELECT COUNT(*)
                        FROM fhir_resources
                        WHERE resource_type = 'DocumentReference'
                    ) -
                    (
                        SELECT COUNT(*)
                        FROM stg_document_reference
                    )
                )
            """,
        ))

        # Source records missing from staging
        checks.append(run_check(
            connection,
            "Source records missing from staging",
            """
            SELECT COUNT(*)
            FROM fhir_resources s
            WHERE s.resource_type = 'DocumentReference'
              AND NOT EXISTS (
                  SELECT 1
                  FROM stg_document_reference d
                  WHERE d.source_resource_id = s.id::TEXT
              )
            """,
        ))

        # Extra staged records
        checks.append(run_check(
            connection,
            "Extra staged records",
            """
            SELECT COUNT(*)
            FROM stg_document_reference d
            WHERE NOT EXISTS (
                SELECT 1
                FROM fhir_resources s
                WHERE s.resource_type = 'DocumentReference'
                  AND s.id::TEXT = d.source_resource_id
            )
            """,
        ))

        # --------------------------------------------------
        # 2. MAIN TABLE VALIDATION
        # --------------------------------------------------

        checks.append(run_check(
            connection,
            "Duplicate document reference IDs",
            """
            SELECT COUNT(*)
            FROM (
                SELECT document_reference_id
                FROM stg_document_reference
                GROUP BY document_reference_id
                HAVING COUNT(*) > 1
            ) duplicates
            """,
        ))

        checks.append(run_check(
            connection,
            "Missing document reference IDs",
            """
            SELECT COUNT(*)
            FROM stg_document_reference
            WHERE document_reference_id IS NULL
               OR TRIM(document_reference_id) = ''
            """,
        ))

        checks.append(run_check(
            connection,
            "Missing source resource IDs",
            """
            SELECT COUNT(*)
            FROM stg_document_reference
            WHERE source_resource_id IS NULL
               OR TRIM(source_resource_id) = ''
            """,
        ))

        checks.append(run_check(
            connection,
            "Missing document status",
            """
            SELECT COUNT(*)
            FROM stg_document_reference
            WHERE status IS NULL
               OR TRIM(status) = ''
            """,
        ))

        checks.append(run_check(
            connection,
            "Invalid DocumentReference status",
            """
            SELECT COUNT(*)
            FROM stg_document_reference
            WHERE status NOT IN (
                'current',
                'superseded',
                'entered-in-error'
            )
            """,
        ))

        checks.append(run_check(
            connection,
            "Missing subject references",
            """
            SELECT COUNT(*)
            FROM stg_document_reference
            WHERE subject_reference IS NULL
               OR TRIM(subject_reference) = ''
            """,
        ))

        checks.append(run_check(
            connection,
            "Missing original FHIR JSON",
            """
            SELECT COUNT(*)
            FROM stg_document_reference
            WHERE source_resource IS NULL
            """,
        ))

        checks.append(run_check(
            connection,
            "Incorrect source resource type",
            """
            SELECT COUNT(*)
            FROM stg_document_reference
            WHERE source_resource->>'resourceType'
                  IS DISTINCT FROM 'DocumentReference'
            """,
        ))

        # --------------------------------------------------
        # 3. IDENTIFIER VALIDATION
        # --------------------------------------------------

        checks.append(run_check(
            connection,
            "Documents without identifiers",
            """
            SELECT COUNT(*)
            FROM stg_document_reference d
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_document_reference_identifiers i
                WHERE i.document_reference_id =
                      d.document_reference_id
            )
            """,
        ))

        checks.append(run_check(
            connection,
            "Identifiers missing values",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_identifiers
            WHERE identifier_value IS NULL
               OR TRIM(identifier_value) = ''
            """,
        ))

        checks.append(run_check(
            connection,
            "Duplicate identifier positions",
            """
            SELECT COUNT(*)
            FROM (
                SELECT document_reference_id, identifier_position
                FROM stg_document_reference_identifiers
                GROUP BY document_reference_id, identifier_position
                HAVING COUNT(*) > 1
            ) duplicates
            """,
        ))

        # --------------------------------------------------
        # 4. TYPE AND CATEGORY CODINGS
        # --------------------------------------------------

        checks.append(run_check(
            connection,
            "Documents without type codings",
            """
            SELECT COUNT(*)
            FROM stg_document_reference d
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_document_reference_type_codings t
                WHERE t.document_reference_id =
                      d.document_reference_id
            )
            """,
        ))

        checks.append(run_check(
            connection,
            "Type codings missing code",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_type_codings
            WHERE coding_code IS NULL
               OR TRIM(coding_code) = ''
            """,
        ))

        checks.append(run_check(
            connection,
            "Documents without category codings",
            """
            SELECT COUNT(*)
            FROM stg_document_reference d
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_document_reference_category_codings c
                WHERE c.document_reference_id =
                      d.document_reference_id
            )
            """,
        ))

        checks.append(run_check(
            connection,
            "Category codings missing code",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_category_codings
            WHERE coding_code IS NULL
               OR TRIM(coding_code) = ''
            """,
        ))

        # --------------------------------------------------
        # 5. AUTHOR AND CONTEXT VALIDATION
        # --------------------------------------------------

        checks.append(run_check(
            connection,
            "Documents without authors",
            """
            SELECT COUNT(*)
            FROM stg_document_reference d
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_document_reference_authors a
                WHERE a.document_reference_id =
                      d.document_reference_id
            )
            """,
        ))

        checks.append(run_check(
            connection,
            "Author references missing values",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_authors
            WHERE author_reference IS NULL
               OR TRIM(author_reference) = ''
            """,
        ))

        checks.append(run_check(
            connection,
            "Documents without context encounters",
            """
            SELECT COUNT(*)
            FROM stg_document_reference d
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_document_reference_context_encounters e
                WHERE e.document_reference_id =
                      d.document_reference_id
            )
            """,
        ))

        checks.append(run_check(
            connection,
            "Encounter references missing values",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_context_encounters
            WHERE encounter_reference IS NULL
               OR TRIM(encounter_reference) = ''
            """,
        ))

        # --------------------------------------------------
        # 6. ATTACHMENT VALIDATION
        # --------------------------------------------------

        checks.append(run_check(
            connection,
            "Documents without content records",
            """
            SELECT COUNT(*)
            FROM stg_document_reference d
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_document_reference_contents c
                WHERE c.document_reference_id =
                      d.document_reference_id
            )
            """,
        ))

        checks.append(run_check(
            connection,
            "Missing attachment data",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_contents
            WHERE attachment_data IS NULL
               OR TRIM(attachment_data) = ''
            """,
        ))

        checks.append(run_check(
            connection,
            "Missing attachment content type",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_contents
            WHERE attachment_content_type IS NULL
               OR TRIM(attachment_content_type) = ''
            """,
        ))

        checks.append(run_check(
            connection,
            "Base64 attachment data mismatches",
            """
            SELECT COUNT(*)
            FROM stg_document_reference d
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    d.source_resource->'content'
                ) WITH ORDINALITY AS source_content(item, position)
            JOIN stg_document_reference_contents c
                ON c.document_reference_id =
                   d.document_reference_id
               AND c.content_position = source_content.position - 1
            WHERE c.attachment_data IS DISTINCT FROM
                  source_content.item->'attachment'->>'data'
            """,
        ))

        # --------------------------------------------------
        # 7. FORMAT CODING VALIDATION
        # --------------------------------------------------

        checks.append(run_check(
            connection,
            "Documents without format codings",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_contents c
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_document_reference_format_codings f
                WHERE f.content_id = c.content_id
            )
            """,
        ))

        checks.append(run_check(
            connection,
            "Format codings missing code",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_format_codings
            WHERE coding_code IS NULL
               OR TRIM(coding_code) = ''
            """,
        ))

        # --------------------------------------------------
        # 8. META PROFILE VALIDATION
        # --------------------------------------------------

        checks.append(run_check(
            connection,
            "Documents without meta profiles",
            """
            SELECT COUNT(*)
            FROM stg_document_reference d
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_document_reference_meta_profiles p
                WHERE p.document_reference_id =
                      d.document_reference_id
            )
            """,
        ))

        checks.append(run_check(
            connection,
            "Missing meta profile URLs",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_meta_profiles
            WHERE profile_url IS NULL
               OR TRIM(profile_url) = ''
            """,
        ))

        # --------------------------------------------------
        # 9. PARENT-CHILD INTEGRITY
        # --------------------------------------------------

        child_tables = [
            "stg_document_reference_identifiers",
            "stg_document_reference_type_codings",
            "stg_document_reference_category_codings",
            "stg_document_reference_authors",
            "stg_document_reference_contents",
            "stg_document_reference_context_encounters",
            "stg_document_reference_meta_profiles",
        ]

        for table in child_tables:

            checks.append(run_check(
                connection,
                f"Orphan records in {table}",
                f"""
                SELECT COUNT(*)
                FROM {table} child
                LEFT JOIN stg_document_reference parent
                    ON parent.document_reference_id =
                       child.document_reference_id
                WHERE parent.document_reference_id IS NULL
                """,
            ))

        checks.append(run_check(
            connection,
            "Orphan format coding records",
            """
            SELECT COUNT(*)
            FROM stg_document_reference_format_codings f
            LEFT JOIN stg_document_reference_contents c
                ON c.content_id = f.content_id
            WHERE c.content_id IS NULL
            """,
        ))

        # --------------------------------------------------
        # 10. ORIGINAL FHIR JSON RECONCILIATION
        # --------------------------------------------------

        checks.append(run_check(
            connection,
            "Original FHIR JSON mismatches",
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            JOIN stg_document_reference staged
                ON staged.source_resource_id = source.id::TEXT
            WHERE source.resource_type = 'DocumentReference'
              AND staged.source_resource IS DISTINCT FROM
                  source.resource::JSONB
            """,
        ))

    # ------------------------------------------------------
    # FINAL REPORT
    # ------------------------------------------------------

    passed = sum(
        1 for check in checks
        if check["status"] == "PASS"
    )

    failed = len(checks) - passed

    print("\nDOCUMENTREFERENCE DATA QUALITY SUMMARY")
    print("=" * 75)
    print(f"Total checks: {len(checks)}")
    print(f"Passed:       {passed}")
    print(f"Failed:       {failed}")

    result = {
        "validator": "document_reference_staging_validation",
        "status": "PASS" if failed == 0 else "FAIL",
        "total_checks": len(checks),
        "passed": passed,
        "failed": failed,
        "checks": checks,
    }

    if failed:
        print("\nOVERALL RESULT: FAIL")
    else:
        print("\nOVERALL RESULT: PASS")

    return result


if __name__ == "__main__":
    validate_document_reference_staging()
