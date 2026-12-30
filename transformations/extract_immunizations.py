from sqlalchemy import text

from ingestion.database import engine


def extract_immunizations():

    print("\nIMMUNIZATION DATA EXTRACTION")
    print("=" * 60)

    extraction_query = text("""
        INSERT INTO stg_immunization (
            source_resource_id,
            immunization_id,
            patient_reference,
            encounter_reference,
            status,
            vaccine_code,
            vaccine_display,
            vaccine_system,
            occurrence_datetime,
            primary_source,
            location_reference,
            location_display,
            resource
        )

        SELECT
            fr.id,
            fr.resource->>'id',
            fr.resource->'patient'->>'reference',
            fr.resource->'encounter'->>'reference',
            fr.resource->>'status',
            fr.resource->'vaccineCode'->'coding'->0->>'code',
            COALESCE(
                fr.resource->'vaccineCode'->'coding'->0->>'display',
                fr.resource->'vaccineCode'->>'text'
            ),
            fr.resource->'vaccineCode'->'coding'->0->>'system',
            (fr.resource->>'occurrenceDateTime')::TIMESTAMPTZ,
            (fr.resource->>'primarySource')::BOOLEAN,
            fr.resource->'location'->>'reference',
            fr.resource->'location'->>'display',
            fr.resource

        FROM fhir_resources fr

        WHERE fr.resource_type = 'Immunization'

        ON CONFLICT (source_resource_id)
        DO UPDATE SET
            immunization_id = EXCLUDED.immunization_id,
            patient_reference = EXCLUDED.patient_reference,
            encounter_reference = EXCLUDED.encounter_reference,
            status = EXCLUDED.status,
            vaccine_code = EXCLUDED.vaccine_code,
            vaccine_display = EXCLUDED.vaccine_display,
            vaccine_system = EXCLUDED.vaccine_system,
            occurrence_datetime = EXCLUDED.occurrence_datetime,
            primary_source = EXCLUDED.primary_source,
            location_reference = EXCLUDED.location_reference,
            location_display = EXCLUDED.location_display,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP;
    """)

    count_query = text("""
        SELECT
            COUNT(*) FILTER (
                WHERE resource_type = 'Immunization'
            ) AS source_count
        FROM fhir_resources;
    """)

    staged_count_query = text("""
        SELECT COUNT(*)
        FROM stg_immunization;
    """)

    with engine.begin() as connection:

        source_count = connection.execute(
            count_query
        ).scalar_one()

        connection.execute(extraction_query)

        staged_count = connection.execute(
            staged_count_query
        ).scalar_one()

    print(f"Source Immunization records: {source_count}")
    print(f"Staged Immunization records: {staged_count}")

    if source_count == staged_count:
        print("Reconciliation: PASS")
        print("Immunization extraction completed successfully.")
    else:
        print("Reconciliation: FAIL")
        raise RuntimeError(
            "Source and staged Immunization counts do not match."
        )


if __name__ == "__main__":
    extract_immunizations()