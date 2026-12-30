
from sqlalchemy import text

from ingestion.database import engine


def extract_supply_deliveries():
    source_query = text("""
        SELECT
            id AS source_resource_id,
            resource
        FROM fhir_resources
        WHERE resource_type = 'SupplyDelivery'
        ORDER BY id;
    """)

    insert_query = text("""
        INSERT INTO stg_supply_delivery (
            source_resource_id,
            supply_delivery_id,
            patient_reference,
            status,
            supply_type_code,
            supply_type_display,
            supply_type_system,
            item_code,
            item_display,
            item_system,
            quantity_value,
            quantity_unit,
            quantity_system,
            quantity_code,
            occurrence_datetime,
            resource
        )
        VALUES (
            :source_resource_id,
            :supply_delivery_id,
            :patient_reference,
            :status,
            :supply_type_code,
            :supply_type_display,
            :supply_type_system,
            :item_code,
            :item_display,
            :item_system,
            :quantity_value,
            :quantity_unit,
            :quantity_system,
            :quantity_code,
            CAST(:occurrence_datetime AS TIMESTAMPTZ),
            CAST(:resource AS JSONB)
        )
        ON CONFLICT (supply_delivery_id)
        DO UPDATE SET
            source_resource_id = EXCLUDED.source_resource_id,
            patient_reference = EXCLUDED.patient_reference,
            status = EXCLUDED.status,
            supply_type_code = EXCLUDED.supply_type_code,
            supply_type_display = EXCLUDED.supply_type_display,
            supply_type_system = EXCLUDED.supply_type_system,
            item_code = EXCLUDED.item_code,
            item_display = EXCLUDED.item_display,
            item_system = EXCLUDED.item_system,
            quantity_value = EXCLUDED.quantity_value,
            quantity_unit = EXCLUDED.quantity_unit,
            quantity_system = EXCLUDED.quantity_system,
            quantity_code = EXCLUDED.quantity_code,
            occurrence_datetime = EXCLUDED.occurrence_datetime,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP;
    """)

    staged_count = 0
    failed_records = []

    print("Starting SupplyDelivery extraction...\n")

    with engine.begin() as connection:
        source_records = connection.execute(source_query).mappings().all()

        for record in source_records:
            resource = record["resource"]

            try:
                supply_type = resource.get("type", {})
                type_coding = supply_type.get("coding", [{}])[0]

                supplied_item = resource.get("suppliedItem", {})
                item_concept = supplied_item.get(
                    "itemCodeableConcept", {}
                )
                item_coding = item_concept.get("coding", [{}])[0]

                quantity = supplied_item.get("quantity", {})

                patient_reference = (
                    resource.get("patient", {}).get("reference")
                )

                occurrence_datetime = resource.get(
                    "occurrenceDateTime"
                )

                values = {
                    "source_resource_id": record["source_resource_id"],
                    "supply_delivery_id": resource.get("id"),
                    "patient_reference": patient_reference,
                    "status": resource.get("status"),
                    "supply_type_code": type_coding.get("code"),
                    "supply_type_display": type_coding.get("display"),
                    "supply_type_system": type_coding.get("system"),
                    "item_code": item_coding.get("code"),
                    "item_display": item_concept.get("text"),
                    "item_system": item_coding.get("system"),
                    "quantity_value": quantity.get("value"),
                    "quantity_unit": quantity.get("unit"),
                    "quantity_system": quantity.get("system"),
                    "quantity_code": quantity.get("code"),
                    "occurrence_datetime": occurrence_datetime,
                    "resource": __import__("json").dumps(resource),
                }

                required_fields = [
                    "supply_delivery_id",
                    "patient_reference",
                    "status",
                    "supply_type_code",
                    "supply_type_display",
                    "supply_type_system",
                    "item_code",
                    "item_display",
                    "item_system",
                    "quantity_value",
                    "occurrence_datetime",
                ]

                missing_fields = [
                    field
                    for field in required_fields
                    if values[field] is None
                ]

                if missing_fields:
                    raise ValueError(
                        f"Missing required fields: {missing_fields}"
                    )

                connection.execute(insert_query, values)
                staged_count += 1

            except Exception as error:
                failed_records.append({
                    "source_resource_id": record["source_resource_id"],
                    "supply_delivery_id": resource.get("id"),
                    "error": str(error),
                })

        final_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery;
        """)).scalar_one()

        source_count = len(source_records)

        print("SUPPLY DELIVERY EXTRACTION SUMMARY")
        print("=" * 65)
        print(f"Source records: {source_count}")
        print(f"Processed records: {staged_count}")
        print(f"Failed records: {len(failed_records)}")
        print(f"Total staged records: {final_count}")

        if source_count == staged_count == final_count:
            print("\nReconciliation: PASS")
        else:
            print("\nReconciliation: FAIL")

        if failed_records:
            print("\nFAILED RECORDS")
            print("-" * 65)

            for failure in failed_records[:20]:
                print(failure)


if __name__ == "__main__":
    extract_supply_deliveries()
