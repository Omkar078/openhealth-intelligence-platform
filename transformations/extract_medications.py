from sqlalchemy import text

from ingestion.database import engine


def extract_medications():

    print("\nMEDICATION EXTRACTION")
    print("=" * 60)

    source_query = text("""
        SELECT
            id AS source_resource_id,
            resource_id AS medication_id,
            resource
        FROM fhir_resources
        WHERE resource_type = 'Medication'
        ORDER BY resource_id;
    """)

    insert_query = text("""
        INSERT INTO stg_medication (
            source_resource_id,
            medication_id,
            status,
            medication_code,
            medication_display,
            medication_system,
            resource
        )
        VALUES (
            :source_resource_id,
            :medication_id,
            :status,
            :medication_code,
            :medication_display,
            :medication_system,
            CAST(:resource AS JSONB)
        )
        ON CONFLICT (medication_id)
        DO UPDATE SET
            source_resource_id = EXCLUDED.source_resource_id,
            status = EXCLUDED.status,
            medication_code = EXCLUDED.medication_code,
            medication_display = EXCLUDED.medication_display,
            medication_system = EXCLUDED.medication_system,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP;
    """)

    with engine.begin() as connection:

        source_records = connection.execute(
            source_query
        ).mappings().all()

        print(f"Source Medication records: {len(source_records)}")

        staged_records = []

        for record in source_records:

            resource = record["resource"]

            codings = (
                resource.get("code", {}).get("coding", [])
            )

            if not codings:
                raise ValueError(
                    f"Missing coding for Medication: {record['medication_id']}"
                )

            if len(codings) != 1:
                raise ValueError(
                    f"Unexpected coding count for Medication: "
                    f"{record['medication_id']}"
                )

            coding = codings[0]

            staged_records.append({
                "source_resource_id": record["source_resource_id"],
                "medication_id": record["medication_id"],
                "status": resource.get("status"),
                "medication_code": coding.get("code"),
                "medication_display": coding.get("display"),
                "medication_system": coding.get("system"),
                "resource": __import__("json").dumps(resource),
            })

        if any(
            not item["status"]
            or not item["medication_code"]
            or not item["medication_display"]
            or not item["medication_system"]
            for item in staged_records
        ):
            raise ValueError(
                "One or more Medication records have missing required fields."
            )

        if staged_records:
            connection.execute(insert_query, staged_records)

        source_count = len(source_records)

        staged_count = connection.execute(
            text("SELECT COUNT(*) FROM stg_medication")
        ).scalar_one()

        print(f"Staged Medication records: {staged_count}")

        if source_count != staged_count:
            raise ValueError(
                f"Record count mismatch. Source: {source_count}, "
                f"Staged: {staged_count}"
            )

    print("\nEXTRACTION SUMMARY")
    print("-" * 60)
    print(f"Source records: {source_count}")
    print(f"Staged records: {staged_count}")
    print("Reconciliation: PASS")


if __name__ == "__main__":
    extract_medications()