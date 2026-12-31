
from sqlalchemy import text

from ingestion.database import engine


RESOURCE_TYPE = "ExplanationOfBenefit"


def run_query(connection, query):
    return connection.execute(text(query)).scalar_one()


def add_check(results, name, actual, expected, operator="equal"):
    if operator == "equal":
        passed = actual == expected
    elif operator == "zero":
        passed = actual == 0
    elif operator == "positive":
        passed = actual > 0
    else:
        raise ValueError(f"Unsupported check operator: {operator}")

    results.append({
        "check": name,
        "status": "PASS" if passed else "FAIL",
        "actual": actual,
        "expected": expected,
    })


def check_eob_staging_validation():

    results = []

    with engine.connect() as connection:

        # ---------------------------------------------------------
        # 1. SOURCE AND STAGING RECONCILIATION
        # ---------------------------------------------------------

        source_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'ExplanationOfBenefit'
            """
        )

        staged_count = run_query(
            connection,
            "SELECT COUNT(*) FROM stg_eob"
        )

        add_check(
            results,
            "Source and staged EOB count",
            staged_count,
            source_count,
        )

        missing_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            LEFT JOIN stg_eob staged
                ON source.id::TEXT = staged.source_resource_id
            WHERE source.resource_type = 'ExplanationOfBenefit'
              AND staged.source_resource_id IS NULL
            """
        )

        add_check(
            results,
            "Missing staged EOB records",
            missing_count,
            0,
        )

        extra_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob staged
            LEFT JOIN fhir_resources source
                ON staged.source_resource_id = source.id::TEXT
               AND source.resource_type = 'ExplanationOfBenefit'
            WHERE source.id IS NULL
            """
        )

        add_check(
            results,
            "Extra staged EOB records",
            extra_count,
            0,
        )

        # ---------------------------------------------------------
        # 2. UNIQUE IDENTIFIERS
        # ---------------------------------------------------------

        duplicate_ids = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM (
                SELECT eob_id
                FROM stg_eob
                GROUP BY eob_id
                HAVING COUNT(*) > 1
            ) duplicates
            """
        )

        add_check(
            results,
            "Duplicate EOB IDs",
            duplicate_ids,
            0,
        )

        duplicate_source_ids = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM (
                SELECT source_resource_id
                FROM stg_eob
                GROUP BY source_resource_id
                HAVING COUNT(*) > 1
            ) duplicates
            """
        )

        add_check(
            results,
            "Duplicate source resource IDs",
            duplicate_source_ids,
            0,
        )

        # ---------------------------------------------------------
        # 3. REQUIRED FIELDS
        # ---------------------------------------------------------

        missing_required_fields = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob
            WHERE eob_id IS NULL
               OR source_resource_id IS NULL
               OR status IS NULL
               OR use_type IS NULL
               OR patient_reference IS NULL
               OR provider_reference IS NULL
            """
        )

        add_check(
            results,
            "Missing required EOB fields",
            missing_required_fields,
            0,
        )

        # ---------------------------------------------------------
        # 4. SOURCE JSONB VALIDATION
        # ---------------------------------------------------------

        invalid_json = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob
            WHERE source_resource IS NULL
               OR jsonb_typeof(source_resource) <> 'object'
            """
        )

        add_check(
            results,
            "Invalid source JSON objects",
            invalid_json,
            0,
        )

        incorrect_resource_type = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob
            WHERE source_resource->>'resourceType'
                  <> 'ExplanationOfBenefit'
            """
        )

        add_check(
            results,
            "Incorrect source resource type",
            incorrect_resource_type,
            0,
        )

        # ---------------------------------------------------------
        # 5. STATUS AND USE VALIDATION
        # ---------------------------------------------------------

        invalid_status = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob
            WHERE status <> 'active'
            """
        )

        add_check(
            results,
            "EOB status validation",
            invalid_status,
            0,
        )

        invalid_use = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob
            WHERE use_type <> 'claim'
            """
        )

        add_check(
            results,
            "EOB use validation",
            invalid_use,
            0,
        )

        # ---------------------------------------------------------
        # 6. IDENTIFIERS
        # ---------------------------------------------------------

        identifier_count = run_query(
            connection,
            "SELECT COUNT(*) FROM stg_eob_identifiers"
        )

        expected_identifiers = source_count * 2

        add_check(
            results,
            "EOB identifier count",
            identifier_count,
            expected_identifiers,
        )

        missing_identifiers = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_eob_identifiers i
                WHERE i.eob_id = stg_eob.eob_id
            )
            """
        )

        add_check(
            results,
            "EOB records without identifiers",
            missing_identifiers,
            0,
        )

        # ---------------------------------------------------------
        # 7. TYPE CODINGS
        # ---------------------------------------------------------

        type_coding_count = run_query(
            connection,
            "SELECT COUNT(*) FROM stg_eob_type_codings"
        )

        add_check(
            results,
            "EOB type coding count",
            type_coding_count,
            source_count,
        )

        invalid_type_codings = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_type_codings
            WHERE coding_system IS NULL
               OR coding_code IS NULL
            """
        )

        add_check(
            results,
            "Invalid EOB type codings",
            invalid_type_codings,
            0,
        )

        # ---------------------------------------------------------
        # 8. CARE TEAM
        # ---------------------------------------------------------

        care_team_count = run_query(
            connection,
            "SELECT COUNT(*) FROM stg_eob_care_team"
        )

        add_check(
            results,
            "Care team record count",
            care_team_count,
            source_count,
        )

        care_team_coding_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_care_team_role_codings
            """
        )

        add_check(
            results,
            "Care team role coding count",
            care_team_coding_count,
            care_team_count,
        )

        missing_care_team_provider = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_care_team
            WHERE provider_reference IS NULL
            """
        )

        add_check(
            results,
            "Care team records without provider",
            missing_care_team_provider,
            0,
        )

        # ---------------------------------------------------------
        # 9. DIAGNOSES
        # ---------------------------------------------------------

        diagnosis_count = run_query(
            connection,
            "SELECT COUNT(*) FROM stg_eob_diagnoses"
        )

        diagnosis_type_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_diagnosis_type_codings
            """
        )

        source_diagnosis_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        source.resource->'diagnosis',
                        '[]'::jsonb
                    )
                ) diagnosis
            WHERE source.resource_type = 'ExplanationOfBenefit'
            """
        )

        add_check(
            results,
            "Diagnosis source reconciliation",
            diagnosis_count,
            source_diagnosis_count,
        )

        add_check(
            results,
            "Diagnosis type coding count",
            diagnosis_type_count,
            diagnosis_count,
        )

        # ---------------------------------------------------------
        # 10. EOB ITEMS
        # ---------------------------------------------------------

        item_count = run_query(
            connection,
            "SELECT COUNT(*) FROM stg_eob_items"
        )

        source_item_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        source.resource->'item',
                        '[]'::jsonb
                    )
                ) item
            WHERE source.resource_type = 'ExplanationOfBenefit'
            """
        )

        add_check(
            results,
            "Item source reconciliation",
            item_count,
            source_item_count,
        )

        # ---------------------------------------------------------
        # 11. ITEM CODINGS
        # ---------------------------------------------------------

        item_category_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_item_category_codings
            """
        )

        item_product_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_item_product_codings
            """
        )

        item_location_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_item_location_codings
            """
        )

        add_check(
            results,
            "Item category coding count",
            item_category_count,
            item_count,
        )

        add_check(
            results,
            "Item product coding count",
            item_product_count,
            item_count,
        )

        add_check(
            results,
            "Item location coding count",
            item_location_count,
            item_count,
        )

        # ---------------------------------------------------------
        # 12. ITEM ENCOUNTERS AND SEQUENCES
        # ---------------------------------------------------------

        item_encounter_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_item_encounters
            """
        )

        item_information_sequence_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_item_information_sequences
            """
        )

        item_diagnosis_sequence_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_item_diagnosis_sequences
            """
        )

        source_encounter_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        source.resource->'item',
                        '[]'::jsonb
                    )
                ) item
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        item->'encounter',
                        '[]'::jsonb
                    )
                ) encounter
            WHERE source.resource_type = 'ExplanationOfBenefit'
            """
        )

        source_information_sequence_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        source.resource->'item',
                        '[]'::jsonb
                    )
                ) item
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        item->'informationSequence',
                        '[]'::jsonb
                    )
                ) sequence
            WHERE source.resource_type = 'ExplanationOfBenefit'
            """
        )

        source_diagnosis_sequence_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        source.resource->'item',
                        '[]'::jsonb
                    )
                ) item
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        item->'diagnosisSequence',
                        '[]'::jsonb
                    )
                ) sequence
            WHERE source.resource_type = 'ExplanationOfBenefit'
            """
        )

        add_check(
            results,
            "Item encounter source reconciliation",
            item_encounter_count,
            source_encounter_count,
        )

        add_check(
            results,
            "Information sequence reconciliation",
            item_information_sequence_count,
            source_information_sequence_count,
        )

        add_check(
            results,
            "Diagnosis sequence reconciliation",
            item_diagnosis_sequence_count,
            source_diagnosis_sequence_count,
        )

        # ---------------------------------------------------------
        # 13. ADJUDICATIONS
        # ---------------------------------------------------------

        adjudication_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_item_adjudications
            """
        )

        source_adjudication_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        source.resource->'item',
                        '[]'::jsonb
                    )
                ) item
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        item->'adjudication',
                        '[]'::jsonb
                    )
                ) adjudication
            WHERE source.resource_type = 'ExplanationOfBenefit'
            """
        )

        add_check(
            results,
            "Adjudication source reconciliation",
            adjudication_count,
            source_adjudication_count,
        )

        adjudication_coding_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_item_adjudication_category_codings
            """
        )

        add_check(
            results,
            "Adjudication category coding count",
            adjudication_coding_count,
            adjudication_count,
        )

        adjudication_amount_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_item_adjudications
            WHERE amount_value IS NOT NULL
            """
        )

        missing_adjudication_amount_count = (
            adjudication_count - adjudication_amount_count
        )

        add_check(
            results,
            "Adjudication amount completeness",
            adjudication_amount_count,
            source_adjudication_count - missing_adjudication_amount_count,
        )

        invalid_adjudication_currency = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_item_adjudications
            WHERE amount_value IS NOT NULL
              AND amount_currency <> 'USD'
            """
        )

        add_check(
            results,
            "Invalid adjudication currency",
            invalid_adjudication_currency,
            0,
        )

        # ---------------------------------------------------------
        # 14. TOTALS
        # ---------------------------------------------------------

        total_count = run_query(
            connection,
            "SELECT COUNT(*) FROM stg_eob_totals"
        )

        total_coding_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_total_category_codings
            """
        )

        source_total_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        source.resource->'total',
                        '[]'::jsonb
                    )
                ) total
            WHERE source.resource_type = 'ExplanationOfBenefit'
            """
        )

        add_check(
            results,
            "Total source reconciliation",
            total_count,
            source_total_count,
        )

        add_check(
            results,
            "Total category coding count",
            total_coding_count,
            total_count,
        )

        invalid_total_currency = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_totals
            WHERE amount_currency <> 'USD'
            """
        )

        add_check(
            results,
            "Invalid total currency",
            invalid_total_currency,
            0,
        )

        # ---------------------------------------------------------
        # 15. INSURANCE AND CONTAINED RESOURCES
        # ---------------------------------------------------------

        insurance_count = run_query(
            connection,
            "SELECT COUNT(*) FROM stg_eob_insurance"
        )

        source_insurance_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        source.resource->'insurance',
                        '[]'::jsonb
                    )
                ) insurance
            WHERE source.resource_type = 'ExplanationOfBenefit'
            """
        )

        add_check(
            results,
            "Insurance source reconciliation",
            insurance_count,
            source_insurance_count,
        )

        contained_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_contained_resources
            """
        )

        source_contained_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources source
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        source.resource->'contained',
                        '[]'::jsonb
                    )
                ) contained
            WHERE source.resource_type = 'ExplanationOfBenefit'
            """
        )

        add_check(
            results,
            "Contained resource source reconciliation",
            contained_count,
            source_contained_count,
        )

        invalid_contained_json = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob_contained_resources
            WHERE contained_resource IS NULL
               OR jsonb_typeof(contained_resource) <> 'object'
            """
        )

        add_check(
            results,
            "Invalid contained resource JSON",
            invalid_contained_json,
            0,
        )

        # ---------------------------------------------------------
        # 16. PAYMENT
        # ---------------------------------------------------------

        payment_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob
            WHERE payment_value IS NOT NULL
            """
        )

        source_payment_count = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'ExplanationOfBenefit'
              AND resource->'payment'->'amount'->>'value' IS NOT NULL
            """
        )

        add_check(
            results,
            "Payment amount source reconciliation",
            payment_count,
            source_payment_count,
        )

        invalid_payment_currency = run_query(
            connection,
            """
            SELECT COUNT(*)
            FROM stg_eob
            WHERE payment_value IS NOT NULL
              AND payment_currency <> 'USD'
            """
        )

        add_check(
            results,
            "Invalid payment currency",
            invalid_payment_currency,
            0,
        )

        # ---------------------------------------------------------
        # 17. PARENT-CHILD RELATIONSHIPS
        # ---------------------------------------------------------

        orphan_checks = {

            "Identifier to EOB": """
                SELECT COUNT(*)
                FROM stg_eob_identifiers c
                LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
                WHERE p.eob_id IS NULL
            """,

            "Type coding to EOB": """
                SELECT COUNT(*)
                FROM stg_eob_type_codings c
                LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
                WHERE p.eob_id IS NULL
            """,

            "Care team to EOB": """
                SELECT COUNT(*)
                FROM stg_eob_care_team c
                LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
                WHERE p.eob_id IS NULL
            """,

            "Role coding to care team": """
                SELECT COUNT(*)
                FROM stg_eob_care_team_role_codings c
                LEFT JOIN stg_eob_care_team p
                    ON c.care_team_id = p.care_team_id
                WHERE p.care_team_id IS NULL
            """,

            "Diagnosis to EOB": """
                SELECT COUNT(*)
                FROM stg_eob_diagnoses c
                LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
                WHERE p.eob_id IS NULL
            """,

            "Diagnosis coding to diagnosis": """
                SELECT COUNT(*)
                FROM stg_eob_diagnosis_type_codings c
                LEFT JOIN stg_eob_diagnoses p
                    ON c.diagnosis_id = p.diagnosis_id
                WHERE p.diagnosis_id IS NULL
            """,

            "Item to EOB": """
                SELECT COUNT(*)
                FROM stg_eob_items c
                LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
                WHERE p.eob_id IS NULL
            """,

            "Item category coding to item": """
                SELECT COUNT(*)
                FROM stg_eob_item_category_codings c
                LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
                WHERE p.item_id IS NULL
            """,

            "Item product coding to item": """
                SELECT COUNT(*)
                FROM stg_eob_item_product_codings c
                LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
                WHERE p.item_id IS NULL
            """,

            "Item location coding to item": """
                SELECT COUNT(*)
                FROM stg_eob_item_location_codings c
                LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
                WHERE p.item_id IS NULL
            """,

            "Encounter to item": """
                SELECT COUNT(*)
                FROM stg_eob_item_encounters c
                LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
                WHERE p.item_id IS NULL
            """,

            "Information sequence to item": """
                SELECT COUNT(*)
                FROM stg_eob_item_information_sequences c
                LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
                WHERE p.item_id IS NULL
            """,

            "Diagnosis sequence to item": """
                SELECT COUNT(*)
                FROM stg_eob_item_diagnosis_sequences c
                LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
                WHERE p.item_id IS NULL
            """,

            "Adjudication to item": """
                SELECT COUNT(*)
                FROM stg_eob_item_adjudications c
                LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
                WHERE p.item_id IS NULL
            """,

            "Adjudication coding to adjudication": """
                SELECT COUNT(*)
                FROM stg_eob_item_adjudication_category_codings c
                LEFT JOIN stg_eob_item_adjudications p
                    ON c.adjudication_id = p.adjudication_id
                WHERE p.adjudication_id IS NULL
            """,

            "Total to EOB": """
                SELECT COUNT(*)
                FROM stg_eob_totals c
                LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
                WHERE p.eob_id IS NULL
            """,

            "Total coding to total": """
                SELECT COUNT(*)
                FROM stg_eob_total_category_codings c
                LEFT JOIN stg_eob_totals p ON c.total_id = p.total_id
                WHERE p.total_id IS NULL
            """,

            "Insurance to EOB": """
                SELECT COUNT(*)
                FROM stg_eob_insurance c
                LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
                WHERE p.eob_id IS NULL
            """,

            "Contained resource to EOB": """
                SELECT COUNT(*)
                FROM stg_eob_contained_resources c
                LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
                WHERE p.eob_id IS NULL
            """,
        }

        for label, query in orphan_checks.items():

            orphan_count = run_query(connection, query)

            add_check(
                results,
                f"Orphan check: {label}",
                orphan_count,
                0,
            )

    # -------------------------------------------------------------
    # FINAL REPORT
    # -------------------------------------------------------------

    passed = sum(
        1 for result in results
        if result["status"] == "PASS"
    )

    failed = len(results) - passed

    print("\n" + "=" * 75)
    print("EXPLANATION OF BENEFIT STAGING DATA QUALITY REPORT")
    print("=" * 75)

    for index, result in enumerate(results, start=1):

        print(
            f"{index:02d}. {result['status']}: "
            f"{result['check']}"
        )

        if result["status"] == "FAIL":
            print(
                f"    Actual: {result['actual']} | "
                f"Expected: {result['expected']}"
            )

    print("\n" + "=" * 75)
    print("FINAL SUMMARY")
    print("=" * 75)

    print(f"Total checks: {len(results)}")
    print(f"Passed:       {passed}")
    print(f"Failed:       {failed}")

    overall_status = "PASS" if failed == 0 else "FAIL"

    print(f"Overall:      {overall_status}")

    return {
        "resource_type": RESOURCE_TYPE,
        "status": overall_status,
        "total_checks": len(results),
        "passed": passed,
        "failed": failed,
        "checks": results,
    }


if __name__ == "__main__":
    check_eob_staging_validation()
