
from sqlalchemy import text

from ingestion.database import engine


def extract_medication_administrations():
    extraction_query = text("""
        SELECT
            fr.id AS source_resource_id,
            fr.resource->>'id' AS medication_administration_id,

            fr.resource->'subject'->>'reference'
                AS patient_reference,

            fr.resource->'context'->>'reference'
                AS context_reference,

            fr.resource->>'status' AS status,

            fr.resource->'medicationCodeableConcept'
                ->'coding'->0->>'code' AS medication_code,

            fr.resource->'medicationCodeableConcept'
                ->'coding'->0->>'display' AS medication_display,

            fr.resource->'medicationCodeableConcept'
                ->'coding'->0->>'system' AS medication_system,

            (fr.resource->>'effectiveDateTime')::TIMESTAMPTZ
                AS effective_datetime,

            fr.resource->'reasonReference'->0->>'reference'
                AS reason_reference,

            fr.resource->'reasonCode'->0->'coding'->0->>'code'
                AS reason_code,

            fr.resource->'reasonCode'->0->'coding'->0->>'display'
                AS reason_display,

            fr.resource AS resource

        FROM fhir_resources fr
        WHERE fr.resource_type = 'MedicationAdministration'
        ORDER BY fr.id;
    """)

    upsert_query = text("""
        INSERT INTO stg_medication_administration (
            source_resource_id,
            medication_administration_id,
            patient_reference,
            context_reference,
            status,
            medication_code,
            medication_display,
            medication_system,
            effective_datetime,
            reason_reference,
            reason_code,
            reason_display,
            resource
        )
        VALUES (
            :source_resource_id,
            :medication_administration_id,
            :patient_reference,
            :context_reference,
            :status,
            :medication_code,
            :medication_display,
            :medication_system,
            :effective_datetime,
            :reason_reference,
            :reason_code,
            :reason_display,
            :resource
        )
        ON CONFLICT (medication_administration_id)
        DO UPDATE SET
            source_resource_id = EXCLUDED.source_resource_id,
            patient_reference = EXCLUDED.patient_reference,
            context_reference = EXCLUDED.context_reference,
            status = EXCLUDED.status,
            medication_code = EXCLUDED.medication_code,
            medication_display = EXCLUDED.medication_display,
            medication_system = EXCLUDED.medication_system,
            effective_datetime = EXCLUDED.effective_datetime,
            reason_reference = EXCLUDED.reason_reference,
            reason_code = EXCLUDED.reason_code,
            reason_display = EXCLUDED.reason_display,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP;
    """)

    with engine.begin() as connection:
        source_records = connection.execute(
            extraction_query
        ).mappings().all()

        if not source_records:
            raise ValueError(
                "No MedicationAdministration resources found."
            )

        print(
            f"Source MedicationAdministration records: "
            f"{len(source_records)}"
        )

        connection.execute(
            upsert_query,
            source_records
        )

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_administration;
        """)).scalar_one()

        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'MedicationAdministration';
        """)).scalar_one()

        print(
            f"Staged MedicationAdministration records: "
            f"{staged_count}"
        )

        print("\nRECONCILIATION")
        print("-" * 50)
        print(f"Source records: {source_count}")
        print(f"Staged records: {staged_count}")

        if source_count == staged_count:
            print("Reconciliation: PASS")
        else:
            print("Reconciliation: FAIL")


if __name__ == "__main__":
    extract_medication_administrations()
