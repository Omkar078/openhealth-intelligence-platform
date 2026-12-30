
from sqlalchemy import text

from ingestion.database import engine


def validate_medication_staging():

    print("\nMEDICATION STAGING DATA VALIDATION")
    print("=" * 60)

    checks = {}

    queries = {
        "source_count": """
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Medication';
        """,
        "staged_count": """
            SELECT COUNT(*)
            FROM stg_medication;
        """,
        "missing_medication_ids": """
            SELECT COUNT(*)
            FROM stg_medication
            WHERE medication_id IS NULL OR medication_id = '';
        """,
        "missing_status": """
            SELECT COUNT(*)
            FROM stg_medication
            WHERE status IS NULL OR status = '';
        """,
        "missing_medication_codes": """
            SELECT COUNT(*)
            FROM stg_medication
            WHERE medication_code IS NULL OR medication_code = '';
        """,
        "missing_medication_displays": """
            SELECT COUNT(*)
            FROM stg_medication
            WHERE medication_display IS NULL OR medication_display = '';
        """,
        "missing_medication_systems": """
            SELECT COUNT(*)
            FROM stg_medication
            WHERE medication_system IS NULL OR medication_system = '';
        """,
        "duplicate_medication_ids": """
            SELECT COUNT(*)
            FROM (
                SELECT medication_id
                FROM stg_medication
                GROUP BY medication_id
                HAVING COUNT(*) > 1
            ) duplicates;
        """,
        "invalid_source_links": """
            SELECT COUNT(*)
            FROM stg_medication sm
            LEFT JOIN fhir_resources fr
                ON sm.source_resource_id = fr.id
            WHERE fr.id IS NULL
               OR fr.resource_type <> 'Medication';
        """,
        "raw_resource_mismatches": """
            SELECT COUNT(*)
            FROM stg_medication sm
            JOIN fhir_resources fr
                ON sm.source_resource_id = fr.id
            WHERE sm.resource IS DISTINCT FROM fr.resource;
        """,
        "invalid_status": """
            SELECT COUNT(*)
            FROM stg_medication
            WHERE status NOT IN (
                'active',
                'inactive',
                'entered-in-error'
            );
        """,
        "non_rxnorm_systems": """
            SELECT COUNT(*)
            FROM stg_medication
            WHERE medication_system <>
                'http://www.nlm.nih.gov/research/umls/rxnorm';
        """,
        "medication_reference_count": """
            SELECT COUNT(*)
            FROM stg_medication_request
            WHERE medication_reference IS NOT NULL;
        """,
        "unresolved_medication_references": """
            SELECT COUNT(*)
            FROM stg_medication_request mr
            LEFT JOIN fhir_resources fr
                ON mr.medication_reference = fr.full_url
            LEFT JOIN stg_medication sm
                ON sm.source_resource_id = fr.id
            WHERE mr.medication_reference IS NOT NULL
              AND sm.id IS NULL;
        """,
    }

    with engine.connect() as connection:

        for name, query in queries.items():
            checks[name] = connection.execute(
                text(query)
            ).scalar_one()

    print("\nRECORD RECONCILIATION")
    print("-" * 60)
    print(f"Source Medication records: {checks['source_count']}")
    print(f"Staged Medication records: {checks['staged_count']}")

    print("\nFIELD VALIDATION")
    print("-" * 60)

    validation_labels = {
        "missing_medication_ids": "Missing medication IDs",
        "missing_status": "Missing statuses",
        "missing_medication_codes": "Missing medication codes",
        "missing_medication_displays": "Missing medication displays",
        "missing_medication_systems": "Missing medication systems",
        "duplicate_medication_ids": "Duplicate medication IDs",
        "invalid_source_links": "Invalid source links",
        "raw_resource_mismatches": "Raw resource mismatches",
        "invalid_status": "Invalid medication statuses",
        "non_rxnorm_systems": "Non-RxNorm coding systems",
    }

    for key, label in validation_labels.items():
        print(f"{label}: {checks[key]}")

    print("\nMEDICATION REQUEST REFERENCE VALIDATION")
    print("-" * 60)
    print(
        f"MedicationReference records: "
        f"{checks['medication_reference_count']}"
    )
    print(
        f"Unresolved Medication references: "
        f"{checks['unresolved_medication_references']}"
    )

    required_zero_checks = [
        key for key in checks
        if key not in (
            "source_count",
            "staged_count",
            "medication_reference_count",
        )
    ]

    failures = [
        key for key in required_zero_checks
        if checks[key] != 0
    ]

    if checks["source_count"] != checks["staged_count"]:
        failures.append("record_count_mismatch")

    passed = len(failures) == 0
    status = "PASS" if passed else "FAIL"

    print("\nOVERALL VALIDATION STATUS")
    print("-" * 60)
    print(status)

    if failures:
        print("Failed checks:")
        for failure in failures:
            print(f"- {failure}")

    return {
        "check_name": "medication_staging_validation",
        "status": status,
        "source_records": checks["source_count"],
        "staged_records": checks["staged_count"],
        "unresolved_medication_references": checks[
            "unresolved_medication_references"
        ],
        "failed_checks": failures,
        "passed": passed,
    }


if __name__ == "__main__":
    validate_medication_staging()
