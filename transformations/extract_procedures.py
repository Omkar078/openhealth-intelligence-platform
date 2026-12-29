
from sqlalchemy import text

from ingestion.database import engine


EXTRACT_PROCEDURES = text("""
    INSERT INTO stg_procedure (
        source_resource_id,
        procedure_id,
        patient_reference,
        status,
        procedure_code,
        procedure_display,
        procedure_system,
        encounter_reference,
        performed_start,
        performed_end,
        reason_code,
        reason_display,
        reason_system,
        location_reference,
        resource
    )
    SELECT
        p.id,

        p.resource->>'id',

        p.resource->'subject'->>'reference',

        p.resource->>'status',

        p.resource->'code'->'coding'->0->>'code',

        COALESCE(
            p.resource->'code'->'coding'->0->>'display',
            p.resource->'code'->>'text'
        ),

        p.resource->'code'->'coding'->0->>'system',

        p.resource->'encounter'->>'reference',

        NULLIF(
            p.resource->'performedPeriod'->>'start', ''
        )::TIMESTAMPTZ,

        NULLIF(
            p.resource->'performedPeriod'->>'end', ''
        )::TIMESTAMPTZ,

        p.resource->'reasonCode'->0->'coding'->0->>'code',

        COALESCE(
            p.resource->'reasonCode'->0->'coding'->0->>'display',
            p.resource->'reasonCode'->0->>'text'
        ),

        p.resource->'reasonCode'->0->'coding'->0->>'system',

        p.resource->'location'->>'reference',

        p.resource

    FROM fhir_resources p

    WHERE p.resource_type = 'Procedure'

    ON CONFLICT (source_resource_id)
    DO UPDATE SET
        procedure_id = EXCLUDED.procedure_id,
        patient_reference = EXCLUDED.patient_reference,
        status = EXCLUDED.status,
        procedure_code = EXCLUDED.procedure_code,
        procedure_display = EXCLUDED.procedure_display,
        procedure_system = EXCLUDED.procedure_system,
        encounter_reference = EXCLUDED.encounter_reference,
        performed_start = EXCLUDED.performed_start,
        performed_end = EXCLUDED.performed_end,
        reason_code = EXCLUDED.reason_code,
        reason_display = EXCLUDED.reason_display,
        reason_system = EXCLUDED.reason_system,
        location_reference = EXCLUDED.location_reference,
        resource = EXCLUDED.resource,
        staged_at = CURRENT_TIMESTAMP;
""")


def extract_procedures():

    print("\nFHIR PROCEDURE EXTRACTION")
    print("-------------------------")

    with engine.begin() as connection:

        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Procedure';
        """)).scalar_one()

        connection.execute(EXTRACT_PROCEDURES)

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure;
        """)).scalar_one()

        populated_codes = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE procedure_code IS NOT NULL;
        """)).scalar_one()

        missing_dates = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE performed_start IS NULL
               OR performed_end IS NULL;
        """)).scalar_one()

        reason_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE reason_code IS NOT NULL;
        """)).scalar_one()

    print(f"Source Procedure records: {source_count}")
    print(f"Staged Procedure records: {staged_count}")
    print(f"Populated procedure codes: {populated_codes}")
    print(f"Records with missing performed dates: {missing_dates}")
    print(f"Records with reason codes: {reason_count}")

    if source_count == staged_count:
        print("Status: PASS")
    else:
        print("Status: FAIL")


if __name__ == "__main__":
    extract_procedures()
