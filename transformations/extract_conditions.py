
from sqlalchemy import text

from ingestion.database import engine


EXTRACT_CONDITIONS = text("""
    INSERT INTO stg_condition (
        source_resource_id,
        condition_id,
        patient_reference,
        clinical_status,
        verification_status,
        condition_code,
        condition_display,
        onset_datetime,
        resource
    )
    SELECT
        id,
        resource->>'id',
        resource->'subject'->>'reference',
        resource->'clinicalStatus'->'coding'->0->>'code',
        resource->'verificationStatus'->'coding'->0->>'code',
        resource->'code'->'coding'->0->>'code',
        COALESCE(
            resource->'code'->'coding'->0->>'display',
            resource->'code'->>'text'
        ),
        COALESCE(
            NULLIF(resource->>'onsetDateTime', '')::TIMESTAMPTZ,
            NULLIF(resource->>'onsetDate', '')::TIMESTAMPTZ
        ),
        resource

    FROM fhir_resources
    WHERE resource_type = 'Condition'

    ON CONFLICT (source_resource_id)
    DO UPDATE SET
        condition_id = EXCLUDED.condition_id,
        patient_reference = EXCLUDED.patient_reference,
        clinical_status = EXCLUDED.clinical_status,
        verification_status = EXCLUDED.verification_status,
        condition_code = EXCLUDED.condition_code,
        condition_display = EXCLUDED.condition_display,
        onset_datetime = EXCLUDED.onset_datetime,
        resource = EXCLUDED.resource;
""")


def extract_conditions():

    print("\nFHIR CONDITION EXTRACTION")
    print("-------------------------")

    with engine.begin() as connection:

        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Condition';
        """)).scalar_one()

        connection.execute(EXTRACT_CONDITIONS)

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_condition;
        """)).scalar_one()

    print(f"Source Condition resources: {source_count}")
    print(f"Staged Condition records:   {staged_count}")

    if source_count == staged_count:
        print("Status: PASS")
    else:
        print("Status: FAIL")


if __name__ == "__main__":
    extract_conditions()
