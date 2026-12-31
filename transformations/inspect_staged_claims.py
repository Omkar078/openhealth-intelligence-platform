
import json

from sqlalchemy import text

from ingestion.database import engine


CHECKS = []


def run_check(name, query, expected=None):
    with engine.connect() as connection:
        result = connection.execute(text(query)).scalar()

    passed = result == expected if expected is not None else result == 0

    CHECKS.append({
        "check": name,
        "result": result,
        "expected": expected,
        "status": "PASS" if passed else "FAIL",
    })

    return result


def validate_claim_staging():
    global CHECKS
    CHECKS = []

    print("\nCLAIM STAGING VALIDATION")
    print("=" * 70)

    # ---------------------------------------------------------
    # 1. Source-to-staging count reconciliation
    # ---------------------------------------------------------

    count_checks = [
        ("Claim records", "stg_claim", "Claim"),
        ("Claim type codings", "stg_claim_type_codings", None),
        ("Claim items", "stg_claim_items", None),
        ("Claim item codings", "stg_claim_item_codings", None),
        ("Claim diagnoses", "stg_claim_diagnoses", None),
        ("Claim procedures", "stg_claim_procedures", None),
        ("Claim supporting information", "stg_claim_supporting_info", None),
        ("Claim insurance", "stg_claim_insurance", None),
        ("Claim item encounters", "stg_claim_item_encounters", None),
        ("Claim item procedure sequences", "stg_claim_item_procedure_sequences", None),
    ]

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

    print("\nSOURCE-TO-STAGING COUNT RECONCILIATION")
    print("-" * 70)

    for label, table, resource_type in count_checks:
        actual = run_check(
            f"{label} count",
            f"SELECT COUNT(*) FROM {table}",
            expected_counts[table],
        )

        print(
            f"{CHECKS[-1]['status']}: {label}: "
            f"{actual:,} / {expected_counts[table]:,}"
        )

    # ---------------------------------------------------------
    # 2. Required field completeness
    # ---------------------------------------------------------

    print("\nREQUIRED FIELD COMPLETENESS")
    print("-" * 70)

    required_checks = [
        (
            "Claim ID",
            "SELECT COUNT(*) FROM stg_claim WHERE claim_id IS NULL",
        ),
        (
            "Claim status",
            "SELECT COUNT(*) FROM stg_claim WHERE status IS NULL",
        ),
        (
            "Claim use",
            "SELECT COUNT(*) FROM stg_claim WHERE claim_use IS NULL",
        ),
        (
            "Claim patient reference",
            "SELECT COUNT(*) FROM stg_claim WHERE patient_reference IS NULL",
        ),
        (
            "Claim provider reference",
            "SELECT COUNT(*) FROM stg_claim WHERE provider_reference IS NULL",
        ),
        (
            "Claim type coding system",
            """
            SELECT COUNT(*)
            FROM stg_claim_type_codings
            WHERE system IS NULL OR code IS NULL
            """,
        ),
        (
            "Claim item sequence",
            "SELECT COUNT(*) FROM stg_claim_items WHERE sequence IS NULL",
        ),
        (
            "Claim item coding",
            """
            SELECT COUNT(*)
            FROM stg_claim_item_codings
            WHERE code IS NULL
            """,
        ),
        (
            "Claim procedure sequence",
            "SELECT COUNT(*) FROM stg_claim_procedures WHERE sequence IS NULL",
        ),
        (
            "Claim insurance sequence",
            "SELECT COUNT(*) FROM stg_claim_insurance WHERE sequence IS NULL",
        ),
    ]

    for label, query in required_checks:
        result = run_check(label, query)
        print(f"{CHECKS[-1]['status']}: {label}: {result:,} missing")

    # ---------------------------------------------------------
    # 3. Parent-child integrity
    # ---------------------------------------------------------

    print("\nPARENT-CHILD RELATIONSHIP VALIDATION")
    print("-" * 70)

    relationship_checks = [
        (
            "Claim type coding orphan records",
            """
            SELECT COUNT(*)
            FROM stg_claim_type_codings child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim item orphan records",
            """
            SELECT COUNT(*)
            FROM stg_claim_items child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim item coding orphan records",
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
            "Claim diagnosis orphan records",
            """
            SELECT COUNT(*)
            FROM stg_claim_diagnoses child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim procedure orphan records",
            """
            SELECT COUNT(*)
            FROM stg_claim_procedures child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim supporting info orphan records",
            """
            SELECT COUNT(*)
            FROM stg_claim_supporting_info child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim insurance orphan records",
            """
            SELECT COUNT(*)
            FROM stg_claim_insurance child
            LEFT JOIN stg_claim parent
                ON parent.claim_id = child.claim_id
            WHERE parent.claim_id IS NULL
            """,
        ),
        (
            "Claim item encounter orphan records",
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
            "Claim item procedure sequence orphan records",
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
        print(f"{CHECKS[-1]['status']}: {label}: {result:,}")

    # ---------------------------------------------------------
    # 4. Source resource reconciliation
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
        print(f"{CHECKS[-1]['status']}: {label}: {result:,}")

    # ---------------------------------------------------------
    # 5. Nested collection reconciliation
    # ---------------------------------------------------------

    print("\nNESTED COLLECTION RECONCILIATION")
    print("-" * 70)

    nested_checks = [
        (
            "Claim type coding source reconciliation",
            """
            SELECT
                (SELECT COUNT(*)
                 FROM stg_claim_type_codings)
                -
                (SELECT COUNT(*)
                 FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'type'->'coding', '[]'::jsonb)
                 ) AS coding
                 WHERE resource_type = 'Claim')
            """,
        ),
        (
            "Claim item source reconciliation",
            """
            SELECT
                (SELECT COUNT(*) FROM stg_claim_items)
                -
                (SELECT COUNT(*)
                 FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'item', '[]'::jsonb)
                 ) AS item
                 WHERE resource_type = 'Claim')
            """,
        ),
        (
            "Claim diagnosis source reconciliation",
            """
            SELECT
                (SELECT COUNT(*) FROM stg_claim_diagnoses)
                -
                (SELECT COUNT(*)
                 FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'diagnosis', '[]'::jsonb)
                 ) AS diagnosis
                 WHERE resource_type = 'Claim')
            """,
        ),
        (
            "Claim procedure source reconciliation",
            """
            SELECT
                (SELECT COUNT(*) FROM stg_claim_procedures)
                -
                (SELECT COUNT(*)
                 FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'procedure', '[]'::jsonb)
                 ) AS procedure
                 WHERE resource_type = 'Claim')
            """,
        ),
        (
            "Claim supporting info source reconciliation",
            """
            SELECT
                (SELECT COUNT(*) FROM stg_claim_supporting_info)
                -
                (SELECT COUNT(*)
                 FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'supportingInfo', '[]'::jsonb)
                 ) AS info
                 WHERE resource_type = 'Claim')
            """,
        ),
        (
            "Claim insurance source reconciliation",
            """
            SELECT
                (SELECT COUNT(*) FROM stg_claim_insurance)
                -
                (SELECT COUNT(*)
                 FROM fhir_resources,
                 LATERAL jsonb_array_elements(
                     COALESCE(resource->'insurance', '[]'::jsonb)
                 ) AS insurance
                 WHERE resource_type = 'Claim')
            """,
        ),
    ]

    for label, query in nested_checks:
        result = run_check(label, query)
        print(f"{CHECKS[-1]['status']}: {label}: difference {result:,}")

    # ---------------------------------------------------------
    # 6. Final report
    # ---------------------------------------------------------

    passed = sum(1 for check in CHECKS if check["status"] == "PASS")
    failed = len(CHECKS) - passed

    print("\nCLAIM STAGING VALIDATION SUMMARY")
    print("=" * 70)
    print(f"Total checks : {len(CHECKS)}")
    print(f"Passed       : {passed}")
    print(f"Failed       : {failed}")
    print("-" * 70)

    for check in CHECKS:
        if check["status"] == "FAIL":
            print(
                f"FAIL: {check['check']} | "
                f"Actual: {check['result']} | "
                f"Expected: {check['expected']}"
            )

    status = "PASS" if failed == 0 else "FAIL"
    print(f"\nOverall status: {status}")

    return {
        "status": status,
        "total_checks": len(CHECKS),
        "passed": passed,
        "failed": failed,
    }


if __name__ == "__main__":
    validate_claim_staging()
