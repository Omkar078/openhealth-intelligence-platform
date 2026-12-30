
from sqlalchemy import text

from ingestion.database import engine


def validate_medication_administration_staging():
    checks = {}

    queries = {
        "source_count": """
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'MedicationAdministration';
        """,

        "staged_count": """
            SELECT COUNT(*)
            FROM stg_medication_administration;
        """,

        "missing_ids": """
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE medication_administration_id IS NULL
               OR medication_administration_id = '';
        """,

        "missing_patient_references": """
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE patient_reference IS NULL
               OR patient_reference = '';
        """,

        "missing_context_references": """
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE context_reference IS NULL
               OR context_reference = '';
        """,

        "missing_status": """
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE status IS NULL OR status = '';
        """,

        "missing_medication_codes": """
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE medication_code IS NULL
               OR medication_code = '';
        """,

        "missing_medication_displays": """
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE medication_display IS NULL
               OR medication_display = '';
        """,

        "missing_medication_systems": """
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE medication_system IS NULL
               OR medication_system = '';
        """,

        "missing_effective_dates": """
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE effective_datetime IS NULL;
        """,

        "duplicate_administration_ids": """
            SELECT COUNT(*)
            FROM (
                SELECT medication_administration_id
                FROM stg_medication_administration
                GROUP BY medication_administration_id
                HAVING COUNT(*) > 1
            ) duplicates;
        """,

        "invalid_statuses": """
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE status NOT IN (
                'in-progress',
                'not-done',
                'on-hold',
                'completed',
                'entered-in-error',
                'stopped',
                'unknown'
            );
        """,

        "invalid_medication_systems": """
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE medication_system !=
                'http://www.nlm.nih.gov/research/umls/rxnorm';
        """,

        "invalid_source_links": """
            SELECT COUNT(*)
            FROM stg_medication_administration staged
            LEFT JOIN fhir_resources source
                ON source.id = staged.source_resource_id
            WHERE source.id IS NULL
               OR source.resource_type != 'MedicationAdministration';
        """,

        "raw_resource_mismatches": """
            SELECT COUNT(*)
            FROM stg_medication_administration staged
            JOIN fhir_resources source
                ON source.id = staged.source_resource_id
            WHERE staged.resource IS DISTINCT FROM source.resource;
        """,

        "invalid_patient_references": """
            SELECT COUNT(*)
            FROM stg_medication_administration staged
            JOIN fhir_resources source
                ON source.id = staged.source_resource_id
            WHERE NOT EXISTS (
                SELECT 1
                FROM fhir_resources target
                WHERE target.bundle_id = source.bundle_id
                  AND target.full_url = staged.patient_reference
                  AND target.resource_type = 'Patient'
            );
        """,

        "invalid_context_references": """
            SELECT COUNT(*)
            FROM stg_medication_administration staged
            JOIN fhir_resources source
                ON source.id = staged.source_resource_id
            WHERE NOT EXISTS (
                SELECT 1
                FROM fhir_resources target
                WHERE target.bundle_id = source.bundle_id
                  AND target.full_url = staged.context_reference
                  AND target.resource_type = 'Encounter'
            );
        """,

        "extraction_mismatches": """
            SELECT COUNT(*)
            FROM stg_medication_administration staged
            JOIN fhir_resources source
                ON source.id = staged.source_resource_id
            WHERE
                staged.medication_administration_id
                    IS DISTINCT FROM source.resource->>'id'
                OR staged.patient_reference
                    IS DISTINCT FROM
                    source.resource->'subject'->>'reference'
                OR staged.context_reference
                    IS DISTINCT FROM
                    source.resource->'context'->>'reference'
                OR staged.status
                    IS DISTINCT FROM source.resource->>'status'
                OR staged.medication_code
                    IS DISTINCT FROM
                    source.resource->'medicationCodeableConcept'
                        ->'coding'->0->>'code'
                OR staged.medication_display
                    IS DISTINCT FROM
                    source.resource->'medicationCodeableConcept'
                        ->'coding'->0->>'display'
                OR staged.medication_system
                    IS DISTINCT FROM
                    source.resource->'medicationCodeableConcept'
                        ->'coding'->0->>'system'
                OR staged.effective_datetime
                    IS DISTINCT FROM
                    (source.resource->>'effectiveDateTime')::TIMESTAMPTZ
                OR staged.reason_reference
                    IS DISTINCT FROM
                    source.resource->'reasonReference'
                        ->0->>'reference'
                OR staged.reason_code
                    IS DISTINCT FROM
                    source.resource->'reasonCode'
                        ->0->'coding'->0->>'code'
                OR staged.reason_display
                    IS DISTINCT FROM
                    source.resource->'reasonCode'
                        ->0->'coding'->0->>'display';
        """
    }

    with engine.connect() as connection:
        for check_name, query in queries.items():
            checks[check_name] = connection.execute(
                text(query)
            ).scalar_one()

        reason_reference_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE reason_reference IS NOT NULL;
        """)).scalar_one()

        reason_code_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_administration
            WHERE reason_code IS NOT NULL;
        """)).scalar_one()

        dosage_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'MedicationAdministration'
              AND resource ? 'dosage';
        """)).scalar_one()

    failures = []

    for check_name, value in checks.items():
        if check_name in ("source_count", "staged_count"):
            continue

        if value > 0:
            failures.append(check_name)

    if checks["source_count"] != checks["staged_count"]:
        failures.append("record_count_reconciliation")

    status = "FAIL" if failures else "PASS"

    print("\nMEDICATION ADMINISTRATION STAGING VALIDATION")
    print("=" * 65)

    print("\nRECORD RECONCILIATION")
    print("-" * 65)
    print(f"Source records: {checks['source_count']}")
    print(f"Staged records: {checks['staged_count']}")

    print("\nFIELD VALIDATION")
    print("-" * 65)

    validation_labels = {
        "missing_ids": "Missing administration IDs",
        "missing_patient_references": "Missing patient references",
        "missing_context_references": "Missing context references",
        "missing_status": "Missing statuses",
        "missing_medication_codes": "Missing medication codes",
        "missing_medication_displays": "Missing medication displays",
        "missing_medication_systems": "Missing medication systems",
        "missing_effective_dates": "Missing effective dates",
        "duplicate_administration_ids": "Duplicate administration IDs",
        "invalid_statuses": "Invalid statuses",
        "invalid_medication_systems": "Invalid medication systems",
        "invalid_source_links": "Invalid source links",
        "raw_resource_mismatches": "Raw resource mismatches",
        "invalid_patient_references": "Invalid patient references",
        "invalid_context_references": "Invalid context references",
        "extraction_mismatches": "Extraction mismatches",
    }

    for check_name, label in validation_labels.items():
        print(f"{label}: {checks[check_name]}")

    print("\nOPTIONAL FIELD PROFILE")
    print("-" * 65)
    print(f"Records with reason references: {reason_reference_count}")
    print(f"Records with reason codes: {reason_code_count}")
    print(f"Source records with dosage: {dosage_count}")

    print("\nOVERALL VALIDATION STATUS")
    print("-" * 65)
    print(f"Status: {status}")

    if failures:
        print("\nFAILED CHECKS")
        for failure in failures:
            print(f"- {failure}")
    else:
        print("All validation checks passed.")

    return {
        "check_name": "medication_administration_staging_validation",
        "status": status,
        "source_records": checks["source_count"],
        "staged_records": checks["staged_count"],
        "failed_checks": failures,
        "passed": not failures,
    }


if __name__ == "__main__":
    validate_medication_administration_staging()
