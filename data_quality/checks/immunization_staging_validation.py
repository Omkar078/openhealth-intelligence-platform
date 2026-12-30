from sqlalchemy import text

from ingestion.database import engine


def validate_immunization_staging():

    print("\nIMMUNIZATION STAGING DATA VALIDATION")
    print("=" * 60)

    validation_query = text("""
        SELECT
            (
                SELECT COUNT(*)
                FROM fhir_resources
                WHERE resource_type = 'Immunization'
            ) AS source_count,

            COUNT(*) AS staged_count,

            COUNT(*) FILTER (
                WHERE immunization_id IS NULL
                   OR immunization_id = ''
            ) AS missing_immunization_ids,

            COUNT(*) FILTER (
                WHERE patient_reference IS NULL
                   OR patient_reference = ''
            ) AS missing_patient_references,

            COUNT(*) FILTER (
                WHERE encounter_reference IS NULL
                   OR encounter_reference = ''
            ) AS missing_encounter_references,

            COUNT(*) FILTER (
                WHERE status IS NULL OR status = ''
            ) AS missing_statuses,

            COUNT(*) FILTER (
                WHERE vaccine_code IS NULL OR vaccine_code = ''
            ) AS missing_vaccine_codes,

            COUNT(*) FILTER (
                WHERE vaccine_display IS NULL OR vaccine_display = ''
            ) AS missing_vaccine_displays,

            COUNT(*) FILTER (
                WHERE vaccine_system IS NULL OR vaccine_system = ''
            ) AS missing_vaccine_systems,

            COUNT(*) FILTER (
                WHERE occurrence_datetime IS NULL
            ) AS missing_occurrence_dates,

            COUNT(*) FILTER (
                WHERE primary_source IS NULL
            ) AS missing_primary_source,

            COUNT(*) FILTER (
                WHERE location_reference IS NULL
                   OR location_reference = ''
            ) AS missing_location_references,

            COUNT(*) FILTER (
                WHERE location_display IS NULL
                   OR location_display = ''
            ) AS missing_location_displays,

            COUNT(*) - COUNT(DISTINCT immunization_id)
                AS duplicate_immunization_ids,

            COUNT(*) FILTER (
                WHERE status NOT IN (
                    'completed',
                    'entered-in-error',
                    'not-done'
                )
            ) AS invalid_statuses,

            COUNT(*) FILTER (
                WHERE vaccine_system <> 'http://hl7.org/fhir/sid/cvx'
            ) AS unexpected_vaccine_systems,

            COUNT(*) FILTER (
                WHERE primary_source IS NOT TRUE
            ) AS non_primary_source_records

        FROM stg_immunization;
    """)

    source_link_query = text("""
        SELECT COUNT(*)
        FROM stg_immunization s
        LEFT JOIN fhir_resources f
            ON s.source_resource_id = f.id
        WHERE f.id IS NULL
           OR f.resource_type <> 'Immunization';
    """)

    resource_consistency_query = text("""
        SELECT COUNT(*)
        FROM stg_immunization
        WHERE resource->>'id' IS DISTINCT FROM immunization_id
           OR resource->>'status' IS DISTINCT FROM status
           OR resource->'patient'->>'reference'
                IS DISTINCT FROM patient_reference
           OR resource->'encounter'->>'reference'
                IS DISTINCT FROM encounter_reference
           OR resource->'vaccineCode'->'coding'->0->>'code'
                IS DISTINCT FROM vaccine_code
           OR resource->'vaccineCode'->'coding'->0->>'system'
                IS DISTINCT FROM vaccine_system;
    """)

    with engine.connect() as connection:

        result = connection.execute(
            validation_query
        ).mappings().one()

        invalid_source_links = connection.execute(
            source_link_query
        ).scalar_one()

        inconsistent_resources = connection.execute(
            resource_consistency_query
        ).scalar_one()

    print("\nRECORD RECONCILIATION")
    print("-" * 60)
    print(f"Source records: {result['source_count']}")
    print(f"Staged records: {result['staged_count']}")

    print("\nFIELD VALIDATION")
    print("-" * 60)

    validation_fields = [
        "missing_immunization_ids",
        "missing_patient_references",
        "missing_encounter_references",
        "missing_statuses",
        "missing_vaccine_codes",
        "missing_vaccine_displays",
        "missing_vaccine_systems",
        "missing_occurrence_dates",
        "missing_primary_source",
        "missing_location_references",
        "missing_location_displays",
        "duplicate_immunization_ids",
        "invalid_statuses",
        "unexpected_vaccine_systems",
        "non_primary_source_records",
    ]

    for field in validation_fields:
        print(f"{field}: {result[field]}")

    print("\nSOURCE LINK VALIDATION")
    print("-" * 60)
    print(f"Invalid source links: {invalid_source_links}")

    print("\nRAW RESOURCE CONSISTENCY")
    print("-" * 60)
    print(f"Inconsistent resource records: {inconsistent_resources}")

    passed = (
        result["source_count"] == result["staged_count"]
        and all(result[field] == 0 for field in validation_fields)
        and invalid_source_links == 0
        and inconsistent_resources == 0
    )

    status = "PASS" if passed else "FAIL"

    print("\nOVERALL VALIDATION STATUS")
    print("=" * 60)
    print(status)

    return {
        "check_name": "immunization_staging_validation",
        "status": status,
        "source_records": result["source_count"],
        "staged_records": result["staged_count"],
        "invalid_source_links": invalid_source_links,
        "inconsistent_resources": inconsistent_resources,
        "passed": passed,
    }


if __name__ == "__main__":
    validate_immunization_staging()