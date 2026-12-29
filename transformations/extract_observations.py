
from sqlalchemy import text

from ingestion.database import engine


EXTRACT_OBSERVATIONS = text("""
    INSERT INTO stg_observation (
        source_resource_id,
        observation_id,
        patient_reference,
        status,
        category,
        observation_code,
        observation_display,
        value_quantity,
        value_unit,
        value_string,
        effective_datetime,
        resource
    )
    SELECT
        id,
        resource->>'id',
        resource->'subject'->>'reference',
        resource->>'status',
        resource->'category'->0->'coding'->0->>'code',
        resource->'code'->'coding'->0->>'code',
        COALESCE(
            resource->'code'->'coding'->0->>'display',
            resource->'code'->>'text'
        ),
        NULLIF(
            resource->'valueQuantity'->>'value', ''
        )::NUMERIC,
        resource->'valueQuantity'->>'unit',
        COALESCE(
            resource->>'valueString',
            resource->'valueCodeableConcept'->>'text',
            resource->>'valueBoolean',
            resource->>'valueInteger'
        ),
        COALESCE(
            NULLIF(resource->>'effectiveDateTime', '')::TIMESTAMPTZ,
            NULLIF(
                resource->'effectivePeriod'->>'start', ''
            )::TIMESTAMPTZ
        ),
        resource

    FROM fhir_resources
    WHERE resource_type = 'Observation'

    ON CONFLICT (source_resource_id)
    DO UPDATE SET
        observation_id = EXCLUDED.observation_id,
        patient_reference = EXCLUDED.patient_reference,
        status = EXCLUDED.status,
        category = EXCLUDED.category,
        observation_code = EXCLUDED.observation_code,
        observation_display = EXCLUDED.observation_display,
        value_quantity = EXCLUDED.value_quantity,
        value_unit = EXCLUDED.value_unit,
        value_string = EXCLUDED.value_string,
        effective_datetime = EXCLUDED.effective_datetime,
        resource = EXCLUDED.resource;
""")


def extract_observations():

    print("\nFHIR OBSERVATION EXTRACTION")
    print("---------------------------")

    with engine.begin() as connection:

        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Observation';
        """)).scalar_one()

        connection.execute(EXTRACT_OBSERVATIONS)

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_observation;
        """)).scalar_one()

    print(f"Source Observation resources: {source_count}")
    print(f"Staged Observation records:   {staged_count}")

    if source_count == staged_count:
        print("Status: PASS")
    else:
        print("Status: FAIL")


if __name__ == "__main__":
    extract_observations()
