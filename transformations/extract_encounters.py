
from sqlalchemy import text

from ingestion.database import engine


EXTRACT_ENCOUNTERS = text("""
    INSERT INTO stg_encounter (
        source_resource_id,
        encounter_id,
        patient_reference,
        status,
        encounter_class,
        start_datetime,
        end_datetime,
        resource
    )
    SELECT
        id,
        resource->>'id',
        resource->'subject'->>'reference',
        resource->>'status',
        resource->'class'->>'code',
        NULLIF(resource->'period'->>'start', '')::TIMESTAMPTZ,
        NULLIF(resource->'period'->>'end', '')::TIMESTAMPTZ,
        resource

    FROM fhir_resources
    WHERE resource_type = 'Encounter'

    ON CONFLICT (source_resource_id)
    DO UPDATE SET
        encounter_id = EXCLUDED.encounter_id,
        patient_reference = EXCLUDED.patient_reference,
        status = EXCLUDED.status,
        encounter_class = EXCLUDED.encounter_class,
        start_datetime = EXCLUDED.start_datetime,
        end_datetime = EXCLUDED.end_datetime,
        resource = EXCLUDED.resource;
""")


def extract_encounters():

    print("\nFHIR ENCOUNTER EXTRACTION")
    print("-------------------------")

    with engine.begin() as connection:

        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Encounter';
        """)).scalar_one()

        connection.execute(EXTRACT_ENCOUNTERS)

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_encounter;
        """)).scalar_one()

    print(f"Source Encounter resources: {source_count}")
    print(f"Staged Encounter records:   {staged_count}")

    if source_count == staged_count:
        print("Status: PASS")
    else:
        print("Status: FAIL")


if __name__ == "__main__":
    extract_encounters()
