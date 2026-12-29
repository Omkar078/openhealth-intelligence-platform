
from sqlalchemy import text

from ingestion.database import engine


EXTRACT_MEDICATION_REQUESTS = text("""
    INSERT INTO stg_medication_request (
        source_resource_id,
        medication_request_id,
        patient_reference,
        status,
        intent,
        medication_reference,
        medication_code,
        medication_display,
        medication_system,
        encounter_reference,
        requester_reference,
        category,
        authored_on,
        resource
    )
    SELECT
        mr.id,
        mr.resource->>'id',
        mr.resource->'subject'->>'reference',
        mr.resource->>'status',
        mr.resource->>'intent',

        mr.resource->'medicationReference'->>'reference',

        COALESCE(
            medication.resource->'code'->'coding'->0->>'code',
            mr.resource->'medicationCodeableConcept'->'coding'->0->>'code'
        ),

        COALESCE(
            medication.resource->'code'->'coding'->0->>'display',
            medication.resource->'code'->>'text',
            mr.resource->'medicationCodeableConcept'->'coding'->0->>'display',
            mr.resource->'medicationCodeableConcept'->>'text'
        ),

        COALESCE(
            medication.resource->'code'->'coding'->0->>'system',
            mr.resource->'medicationCodeableConcept'->'coding'->0->>'system'
        ),

        mr.resource->'encounter'->>'reference',
        mr.resource->'requester'->>'reference',
        mr.resource->'category'->0->'coding'->0->>'code',

        NULLIF(
            mr.resource->>'authoredOn', ''
        )::TIMESTAMPTZ,

        mr.resource

    FROM fhir_resources mr

    LEFT JOIN fhir_resources medication
        ON medication.resource_type = 'Medication'
        AND medication.full_url =
            mr.resource->'medicationReference'->>'reference'

    WHERE mr.resource_type = 'MedicationRequest'

    ON CONFLICT (source_resource_id)
    DO UPDATE SET
        medication_request_id = EXCLUDED.medication_request_id,
        patient_reference = EXCLUDED.patient_reference,
        status = EXCLUDED.status,
        intent = EXCLUDED.intent,
        medication_reference = EXCLUDED.medication_reference,
        medication_code = EXCLUDED.medication_code,
        medication_display = EXCLUDED.medication_display,
        medication_system = EXCLUDED.medication_system,
        encounter_reference = EXCLUDED.encounter_reference,
        requester_reference = EXCLUDED.requester_reference,
        category = EXCLUDED.category,
        authored_on = EXCLUDED.authored_on,
        resource = EXCLUDED.resource;
""")


def extract_medication_requests():

    print("\nFHIR MEDICATION REQUEST EXTRACTION")
    print("----------------------------------")

    with engine.begin() as connection:

        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'MedicationRequest';
        """)).scalar_one()

        connection.execute(EXTRACT_MEDICATION_REQUESTS)

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_request;
        """)).scalar_one()

        resolved_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_request
            WHERE medication_code IS NOT NULL;
        """)).scalar_one()

        unresolved_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_request
            WHERE medication_code IS NULL;
        """)).scalar_one()

        reference_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_request
            WHERE medication_reference IS NOT NULL;
        """)).scalar_one()

        codeable_concept_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_request
            WHERE resource ? 'medicationCodeableConcept';
        """)).scalar_one()

    print(f"Source MedicationRequest records: {source_count}")
    print(f"Staged MedicationRequest records: {staged_count}")
    print(f"Resolved medication codes:        {resolved_count}")
    print(f"Missing medication codes:         {unresolved_count}")
    print(f"MedicationReference records:      {reference_count}")
    print(f"CodeableConcept records:           {codeable_concept_count}")

    if source_count == staged_count and unresolved_count == 0:
        print("Status: PASS")
    else:
        print("Status: FAIL")


if __name__ == "__main__":
    extract_medication_requests()
