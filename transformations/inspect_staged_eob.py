
from sqlalchemy import text

from ingestion.database import engine


TABLES = [
    "stg_eob",
    "stg_eob_identifiers",
    "stg_eob_type_codings",
    "stg_eob_care_team",
    "stg_eob_care_team_role_codings",
    "stg_eob_diagnoses",
    "stg_eob_diagnosis_type_codings",
    "stg_eob_insurance",
    "stg_eob_item_adjudication_category_codings",
    "stg_eob_item_adjudications",
    "stg_eob_item_category_codings",
    "stg_eob_item_diagnosis_sequences",
    "stg_eob_item_encounters",
    "stg_eob_item_information_sequences",
    "stg_eob_item_location_codings",
    "stg_eob_item_product_codings",
    "stg_eob_items",
    "stg_eob_total_category_codings",
    "stg_eob_totals",
    "stg_eob_contained_resources",
]


ORPHAN_CHECKS = {
    "Identifiers": """
        SELECT COUNT(*)
        FROM stg_eob_identifiers c
        LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
        WHERE p.eob_id IS NULL
    """,
    "Type codings": """
        SELECT COUNT(*)
        FROM stg_eob_type_codings c
        LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
        WHERE p.eob_id IS NULL
    """,
    "Care teams": """
        SELECT COUNT(*)
        FROM stg_eob_care_team c
        LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
        WHERE p.eob_id IS NULL
    """,
    "Care team role codings": """
        SELECT COUNT(*)
        FROM stg_eob_care_team_role_codings c
        LEFT JOIN stg_eob_care_team p
            ON c.care_team_id = p.care_team_id
        WHERE p.care_team_id IS NULL
    """,
    "Diagnoses": """
        SELECT COUNT(*)
        FROM stg_eob_diagnoses c
        LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
        WHERE p.eob_id IS NULL
    """,
    "Diagnosis type codings": """
        SELECT COUNT(*)
        FROM stg_eob_diagnosis_type_codings c
        LEFT JOIN stg_eob_diagnoses p
            ON c.diagnosis_id = p.diagnosis_id
        WHERE p.diagnosis_id IS NULL
    """,
    "Items": """
        SELECT COUNT(*)
        FROM stg_eob_items c
        LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
        WHERE p.eob_id IS NULL
    """,
    "Item category codings": """
        SELECT COUNT(*)
        FROM stg_eob_item_category_codings c
        LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
        WHERE p.item_id IS NULL
    """,
    "Item product codings": """
        SELECT COUNT(*)
        FROM stg_eob_item_product_codings c
        LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
        WHERE p.item_id IS NULL
    """,
    "Item location codings": """
        SELECT COUNT(*)
        FROM stg_eob_item_location_codings c
        LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
        WHERE p.item_id IS NULL
    """,
    "Item encounters": """
        SELECT COUNT(*)
        FROM stg_eob_item_encounters c
        LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
        WHERE p.item_id IS NULL
    """,
    "Information sequences": """
        SELECT COUNT(*)
        FROM stg_eob_item_information_sequences c
        LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
        WHERE p.item_id IS NULL
    """,
    "Diagnosis sequences": """
        SELECT COUNT(*)
        FROM stg_eob_item_diagnosis_sequences c
        LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
        WHERE p.item_id IS NULL
    """,
    "Adjudications": """
        SELECT COUNT(*)
        FROM stg_eob_item_adjudications c
        LEFT JOIN stg_eob_items p ON c.item_id = p.item_id
        WHERE p.item_id IS NULL
    """,
    "Adjudication category codings": """
        SELECT COUNT(*)
        FROM stg_eob_item_adjudication_category_codings c
        LEFT JOIN stg_eob_item_adjudications p
            ON c.adjudication_id = p.adjudication_id
        WHERE p.adjudication_id IS NULL
    """,
    "Totals": """
        SELECT COUNT(*)
        FROM stg_eob_totals c
        LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
        WHERE p.eob_id IS NULL
    """,
    "Total category codings": """
        SELECT COUNT(*)
        FROM stg_eob_total_category_codings c
        LEFT JOIN stg_eob_totals p ON c.total_id = p.total_id
        WHERE p.total_id IS NULL
    """,
    "Insurance": """
        SELECT COUNT(*)
        FROM stg_eob_insurance c
        LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
        WHERE p.eob_id IS NULL
    """,
    "Contained resources": """
        SELECT COUNT(*)
        FROM stg_eob_contained_resources c
        LEFT JOIN stg_eob p ON c.eob_id = p.eob_id
        WHERE p.eob_id IS NULL
    """,
}


def inspect_staged_eob():

    print("\n" + "=" * 75)
    print("STAGED EXPLANATION OF BENEFIT INSPECTION")
    print("=" * 75)

    with engine.connect() as connection:

        source_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM fhir_resources
                WHERE resource_type = 'ExplanationOfBenefit'
            """)
        ).scalar_one()

        staged_count = connection.execute(
            text("SELECT COUNT(*) FROM stg_eob")
        ).scalar_one()

        print("\nSOURCE VS STAGING")
        print("-" * 75)
        print(f"Source EOB records: {source_count:,}")
        print(f"Staged EOB records: {staged_count:,}")

        print("\nSTAGING TABLE RECORD COUNTS")
        print("-" * 75)

        for table in TABLES:
            count = connection.execute(
                text(f"SELECT COUNT(*) FROM {table}")
            ).scalar_one()

            print(f"{table:<55} {count:>12,}")

        print("\nPARENT-CHILD RELATIONSHIP CHECKS")
        print("-" * 75)

        failed_orphan_checks = 0

        for label, query in ORPHAN_CHECKS.items():

            orphan_count = connection.execute(
                text(query)
            ).scalar_one()

            status = "PASS" if orphan_count == 0 else "FAIL"

            if orphan_count > 0:
                failed_orphan_checks += 1

            print(
                f"{status}: {label:<40} "
                f"{orphan_count:,} orphan records"
            )

        print("\nSOURCE RESOURCE RECONCILIATION")
        print("-" * 75)

        missing = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM fhir_resources source
                LEFT JOIN stg_eob staged
                    ON source.id::TEXT = staged.source_resource_id
                WHERE source.resource_type = 'ExplanationOfBenefit'
                  AND staged.source_resource_id IS NULL
            """)
        ).scalar_one()

        extra = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_eob staged
                LEFT JOIN fhir_resources source
                    ON staged.source_resource_id = source.id::TEXT
                   AND source.resource_type = 'ExplanationOfBenefit'
                WHERE source.id IS NULL
            """)
        ).scalar_one()

        print(f"Missing staged records: {missing:,}")
        print(f"Extra staged records:   {extra:,}")

        print("\nJSONB VALIDATION")
        print("-" * 75)

        jsonb_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_eob
                WHERE source_resource IS NOT NULL
                  AND jsonb_typeof(source_resource) = 'object'
            """)
        ).scalar_one()

        null_json_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_eob
                WHERE source_resource IS NULL
                   OR jsonb_typeof(source_resource) <> 'object'
            """)
        ).scalar_one()

        print(f"Valid source JSON objects: {jsonb_count:,}")
        print(f"Missing or invalid JSON:   {null_json_count:,}")

        print("\nDUPLICATE EOB ID CHECK")
        print("-" * 75)

        duplicate_ids = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM (
                    SELECT eob_id
                    FROM stg_eob
                    GROUP BY eob_id
                    HAVING COUNT(*) > 1
                ) duplicates
            """)
        ).scalar_one()

        print(f"Duplicate EOB IDs: {duplicate_ids:,}")

        print("\n" + "=" * 75)
        print("INSPECTION SUMMARY")
        print("=" * 75)

        print(f"Source EOB records:       {source_count:,}")
        print(f"Staged EOB records:       {staged_count:,}")
        print(f"Parent-child checks:      {len(ORPHAN_CHECKS)}")
        print(f"Failed orphan checks:     {failed_orphan_checks}")
        print(f"Missing source records:   {missing:,}")
        print(f"Extra staged records:     {extra:,}")
        print(f"Valid JSON objects:       {jsonb_count:,}")
        print(f"Invalid JSON objects:     {null_json_count:,}")
        print(f"Duplicate EOB IDs:        {duplicate_ids:,}")

        passed = (
            source_count == staged_count
            and failed_orphan_checks == 0
            and missing == 0
            and extra == 0
            and null_json_count == 0
            and duplicate_ids == 0
        )

        print(
            "\nOVERALL RESULT: "
            + ("PASS" if passed else "REVIEW REQUIRED")
        )


if __name__ == "__main__":
    inspect_staged_eob()
