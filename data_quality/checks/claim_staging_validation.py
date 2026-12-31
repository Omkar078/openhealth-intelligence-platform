
from sqlalchemy import text

from ingestion.database import engine


CHECKS = []


def run_check(name, query, expected=0):
    """Execute a validation query and record its result."""

    try:
        with engine.connect() as connection:
            result = connection.execute(text(query)).scalar()

        passed = result == expected

        CHECKS.append({
            "check": name,
            "result": result,
            "expected": expected,
            "status": "PASS" if passed else "FAIL",
        })

        return result

    except Exception as error:
        CHECKS.append({
            "check": name,
            "result": str(error),
            "expected": expected,
            "status": "ERROR",
        })

        return None


def print_result(label, result, suffix=""):
    status = CHECKS[-1]["status"]
    print(f"{status}: {label}: {result}{suffix}")


def validate_claim_staging():
    global CHECKS
    CHECKS = []

    print("\nCLAIM STAGING VALIDATION")
    print("=" * 70)

    # ---------------------------------------------------------
    # 1. SOURCE-TO-STAGING COUNT RECONCILIATION
    # ---------------------------------------------------------

    print("\nSOURCE-TO-STAGING COUNT RECONCILIATION")
    print("-" * 70)

    expected_counts = {
        "stg_claim": 16275,
        "stg_claim_type_codings": 32550,
        "stg_claim_items": 53897,
        "stg_claim_item_codings": 53897,
        "stg_claim_diagnoses": 4347,
        "stg_claim_procedures": 20658,
        "stg_claim_supporting_info": 12617,
        "stg_claim_insurance": 16275,
        "stg_claim_item_encounters": 16275,
        "stg_claim_item_procedure_sequences": 20658,
    }

    for table, expected in expected_counts.items():

        result = run_check(
            f"{table} count",
            f"SELECT COUNT(*) FROM {table}",
            expected,
        )

        print_result(
            table,
            f"{result:,}" if result is not None else "Unavailable",
            f" / {expected:,}",
        )

    # ---------------------------------------------------------
    # 2. REQUIRED FIELD COMPLETENESS
    # ---------------------------------------------------------

    print("\nREQUIRED FIELD COMPLETENESS")
    print("-" * 70)

    required_checks = [
        (
            "Claim ID",
            """
            SELECT COUNT(*)
            FROM stg_claim
            WHERE claim_id IS NULL
            """,
        ),
        (
            "Claim status",
            """
            SELECT COUNT(*)
            FROM stg_claim
            WHERE status IS NULL
            """,
        ),
        (
            "Claim use type",
            """
            SELECT COUNT(*)
            FROM stg_claim
            WHERE use_type IS NULL
            """,
        ),
        (
            "Claim patient reference",
            """
            SELECT COUNT(*)
            FROM stg_claim
            WHERE patient_reference IS NULL
            """,
        ),
        (
            "Claim provider reference",
            """
            SELECT COUNT(*)
            FROM stg_claim
            WHERE provider_reference IS NULL
            """,
        ),
        (
            "Claim type coding system and code",
            """
            SELECT COUNT(*)
            FROM stg_claim_type_codings
            WHERE coding_system IS NULL
               OR coding_code IS NULL
            """,
        ),
        (
            "Claim item sequence",
            """
            SELECT COUNT(*)
            FROM stg_claim_items
            WHERE sequence IS NULL
            """,
        ),
        (
            "Claim item coding",
            """
            SELECT COUNT(*)
            FROM stg_claim_item_codings
            WHERE coding_code IS NULL
            """,
        ),
        (
            "Claim procedure sequence",
            """
            SELECT COUNT(*)
            FROM stg_claim_procedures
            WHERE sequence IS NULL
            """,
        ),
        (
            "Claim insurance sequence",
            """
            SELECT COUNT(*)
            FROM stg_claim_insurance
            WHERE sequence IS NULL
            """,
        ),
    ]

    for label, query in required_checks:

        result = run_check(label, query)

        print_result(
            label,
            f"{result:,}" if result is not None else "Unavailable",
            " missing",
        )

    # ---------------------------------------------------------
    # 3. PARENT-CHILD RELATIONSHIP VALIDATION
    # ---------------------------------------------------------

    print("\nPARENT-CHILD RELATIONSHIP VALIDATION")
    print("-" * 70)

    relationship_checks = [
        (
            "Claim type coding orphans",
            """
            SELECT COUNT(*)
            FROM stg_claim_type_codings child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim item orphans",
            """
            SELECT COUNT(*)
            FROM stg_claim_items child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim item coding orphans",
            """
            SELECT COUNT(*)
            FROM stg_claim_item_codings child
            LEFT JOIN stg_claim_items parent
                ON parent.claim_id = child.claim_id
                AND parent.sequence = child.item_sequence
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim diagnosis orphans",
            """
            SELECT COUNT(*)
            FROM stg_claim_diagnoses child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim procedure orphans",
            """
            SELECT COUNT(*)
            FROM stg_claim_procedures child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim supporting info orphans",
            """
            SELECT COUNT(*)
            FROM stg_claim_supporting_info child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim insurance orphans",
            """
            SELECT COUNT(*)
            FROM stg_claim_insurance child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim item encounter orphans",
            """
            SELECT COUNT(*)
            FROM stg_claim_item_encounters child
            LEFT JOIN stg_claim_items parent
                ON parent.claim_id = child.claim_id
                AND parent.sequence = child.item_sequence
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim item procedure sequence orphans",
            """
            SELECT COUNT(*)
            FROM stg_claim_item_procedure_sequences child
            LEFT JOIN stg_claim_items parent
                ON parent.claim_id = child.claim_id
                AND parent.sequence = child.item_sequence
            WHERE parent.claim_id IS NULL
            """,
        ),
    ]

    for label, query in relationship_checks:

        result = run_check(label, query)

        print_result(
            label,
            f"{result:,}" if result is not None else "Unavailable",
        )

    # ---------------------------------------------------------
    # 4. SOURCE RESOURCE RECONCILIATION
    # ---------------------------------------------------------

    print("\nSOURCE RESOURCE RECONCILIATION")
    print("-" * 70)

    source_checks = [
        (
            "Claim source resource mapping",
            """
            SELECT COUNT(*)
            FROM stg_claim staged
            LEFT JOIN fhir_resources source
                ON staged.source_resource_id = source.id::TEXT
            WHERE source.id IS NULL
               OR source.resource_type <> 'Claim'
            """,
        ),
        (
            "Claim source ID consistency",
            """
            SELECT COUNT(*)
            FROM stg_claim staged
            JOIN fhir_resources source
                ON staged.source_resource_id = source.id::TEXT
            WHERE staged.claim_id <> source.resource->>'id'
            """,
        ),
    ]

    for label, query in source_checks:

        result = run_check(label, query)

        print_result(
            label,
            f"{result:,}" if result is not None else "Unavailable",
        )

    # ---------------------------------------------------------
    # 5. NESTED COLLECTION RECONCILIATION
    # ---------------------------------------------------------

    print("\nNESTED COLLECTION RECONCILIATION")
    print("-" * 70)

    nested_checks = [
        (
            "Claim type and priority coding source reconciliation",
            """
            SELECT
                (SELECT COUNT(*)
                 FROM stg_claim_type_codings)
                -
                (
                    SELECT COUNT(*)
                    FROM fhir_resources source,
                    LATERAL (
                        SELECT jsonb_array_elements(
                            COALESCE(
                                source.resource->'type'->'coding',
                                '[]'::jsonb
                            )
                        )

                        UNION ALL

                        SELECT jsonb_array_elements(
                            COALESCE(
                                source.resource->'priority'->'coding',
                                '[]'::jsonb
                            )
                        )
                    ) AS coding
                    WHERE source.resource_type = 'Claim'
                )
            """,
        ),
        (
            "Claim item source reconciliation",
            """
            SELECT
                (SELECT COUNT(*) FROM stg_claim_items)
                -
                (
                    SELECT COUNT(*)
                    FROM fhir_resources,
                    LATERAL jsonb_array_elements(
                        COALESCE(resource->'item', '[]'::jsonb)
                    ) AS item
                    WHERE resource_type = 'Claim'
                )
            """,
        ),
        (
            "Claim diagnosis source reconciliation",
            """
            SELECT
                (SELECT COUNT(*) FROM stg_claim_diagnoses)
                -
                (
                    SELECT COUNT(*)
                    FROM fhir_resources,
                    LATERAL jsonb_array_elements(
                        COALESCE(resource->'diagnosis', '[]'::jsonb)
                    ) AS diagnosis
                    WHERE resource_type = 'Claim'
                )
            """,
        ),
        (
            "Claim procedure source reconciliation",
            """
            SELECT
                (SELECT COUNT(*) FROM stg_claim_procedures)
                -
                (
                    SELECT COUNT(*)
                    FROM fhir_resources,
                    LATERAL jsonb_array_elements(
                        COALESCE(resource->'procedure', '[]'::jsonb)
                    ) AS procedure
                    WHERE resource_type = 'Claim'
                )
            """,
        ),
        (
            "Claim supporting info source reconciliation",
            """
            SELECT
                (SELECT COUNT(*) FROM stg_claim_supporting_info)
                -
                (
                    SELECT COUNT(*)
                    FROM fhir_resources,
                    LATERAL jsonb_array_elements(
                        COALESCE(
                            resource->'supportingInfo',
                            '[]'::jsonb
                        )
                    ) AS info
                    WHERE resource_type = 'Claim'
                )
            """,
        ),
        (
            "Claim insurance source reconciliation",
            """
            SELECT
                (SELECT COUNT(*) FROM stg_claim_insurance)
                -
                (
                    SELECT COUNT(*)
                    FROM fhir_resources,
                    LATERAL jsonb_array_elements(
                        COALESCE(
                            resource->'insurance',
                            '[]'::jsonb
                        )
                    ) AS insurance
                    WHERE resource_type = 'Claim'
                )
            """,
        ),
    ]

    for label, query in nested_checks:

        result = run_check(label, query)

        print_result(
            label,
            f"{result:,}" if result is not None else "Unavailable",
            " difference",
        )

    # ---------------------------------------------------------
    # 6. FINAL VALIDATION SUMMARY
    # ---------------------------------------------------------

    passed = sum(
        1 for check in CHECKS
        if check["status"] == "PASS"
    )

    failed = sum(
        1 for check in CHECKS
        if check["status"] == "FAIL"
    )

    errors = sum(
        1 for check in CHECKS
        if check["status"] == "ERROR"
    )

    print("\nCLAIM STAGING VALIDATION SUMMARY")
    print("=" * 70)

    print(f"Total checks : {len(CHECKS)}")
    print(f"Passed       : {passed}")
    print(f"Failed       : {failed}")
    print(f"Errors       : {errors}")

    print("-" * 70)

    for check in CHECKS:

        if check["status"] != "PASS":
            print(
                f"{check['status']}: "
                f"{check['check']} | "
                f"Result: {check['result']}"
            )

    overall_status = (
        "PASS"
        if failed == 0 and errors == 0
        else "FAIL"
    )

    print(f"\nOverall status: {overall_status}")

    return {
        "status": overall_status,
        "total_checks": len(CHECKS),
        "passed": passed,
        "failed": failed,
        "errors": errors,
    }


if __name__ == "__main__":
    validate_claim_staging()
