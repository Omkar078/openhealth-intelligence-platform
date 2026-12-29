
from sqlalchemy import text

from ingestion.database import engine


EXTRACT_PATIENTS = text("""
    INSERT INTO stg_patient (
        source_resource_id,
        patient_id,
        gender,
        birth_date,
        deceased,
        resource
    )
    SELECT
        id,
        resource->>'id',
        resource->>'gender',
        NULLIF(resource->>'birthDate', '')::DATE,

        CASE
            WHEN resource ? 'deceasedBoolean'
                THEN (resource->>'deceasedBoolean')::BOOLEAN

            WHEN resource ? 'deceasedDateTime'
                THEN TRUE

            ELSE NULL
        END,

        resource

    FROM fhir_resources
    WHERE resource_type = 'Patient'

    ON CONFLICT (source_resource_id)
    DO UPDATE SET
        patient_id = EXCLUDED.patient_id,
        gender = EXCLUDED.gender,
        birth_date = EXCLUDED.birth_date,
        deceased = EXCLUDED.deceased,
        resource = EXCLUDED.resource;
""")


def extract_patients():

    print("\nFHIR PATIENT EXTRACTION")
    print("-----------------------")

    with engine.begin() as connection:

        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Patient';
        """)).scalar_one()

        connection.execute(EXTRACT_PATIENTS)

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_patient;
        """)).scalar_one()

    print(f"Source Patient resources: {source_count}")
    print(f"Staged Patient records:   {staged_count}")

    if source_count == staged_count:
        print("Status: PASS")
    else:
        print("Status: FAIL")


if __name__ == "__main__":
    extract_patients()
