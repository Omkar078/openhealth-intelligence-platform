import json

from sqlalchemy import text

from ingestion.database import engine


def extract_devices():
    source_query = text("""
        SELECT id, resource
        FROM fhir_resources
        WHERE resource_type = 'Device'
        ORDER BY id;
    """)

    upsert_query = text("""
        INSERT INTO stg_device (
            source_resource_id,
            device_id,
            patient_reference,
            status,
            device_type_code,
            device_type_display,
            device_type_system,
            device_name,
            serial_number,
            lot_number,
            distinct_identifier,
            manufacture_date,
            expiration_date,
            udi_carrier,
            manufacturer,
            model_number,
            owner_reference,
            location_reference,
            version,
            resource
        )
        VALUES (
            :source_resource_id,
            :device_id,
            :patient_reference,
            :status,
            :device_type_code,
            :device_type_display,
            :device_type_system,
            :device_name,
            :serial_number,
            :lot_number,
            :distinct_identifier,
            CAST(:manufacture_date AS TIMESTAMPTZ),
            CAST(:expiration_date AS TIMESTAMPTZ),
            CAST(:udi_carrier AS JSONB),
            :manufacturer,
            :model_number,
            :owner_reference,
            :location_reference,
            CAST(:version AS JSONB),
            CAST(:resource AS JSONB)
        )
        ON CONFLICT (device_id)
        DO UPDATE SET
            source_resource_id = EXCLUDED.source_resource_id,
            patient_reference = EXCLUDED.patient_reference,
            status = EXCLUDED.status,
            device_type_code = EXCLUDED.device_type_code,
            device_type_display = EXCLUDED.device_type_display,
            device_type_system = EXCLUDED.device_type_system,
            device_name = EXCLUDED.device_name,
            serial_number = EXCLUDED.serial_number,
            lot_number = EXCLUDED.lot_number,
            distinct_identifier = EXCLUDED.distinct_identifier,
            manufacture_date = EXCLUDED.manufacture_date,
            expiration_date = EXCLUDED.expiration_date,
            udi_carrier = EXCLUDED.udi_carrier,
            manufacturer = EXCLUDED.manufacturer,
            model_number = EXCLUDED.model_number,
            owner_reference = EXCLUDED.owner_reference,
            location_reference = EXCLUDED.location_reference,
            version = EXCLUDED.version,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP;
    """)

    processed = 0
    failed = []

    with engine.connect() as connection:
        records = connection.execute(source_query).mappings().all()

    print(f"Source Device records: {len(records)}")

    with engine.begin() as connection:
        for record in records:
            try:
                resource = record["resource"]

                device_type = resource.get("type") or {}
                codings = device_type.get("coding") or []

                if not codings:
                    raise ValueError("Missing Device type coding")

                coding = codings[0]

                patient = resource.get("patient") or {}
                device_names = resource.get("deviceName") or []
                device_name = (
                    device_names[0].get("name")
                    if device_names else None
                )

                if not device_name:
                    raise ValueError("Missing Device name")

                manufacturer = resource.get("manufacturer")

                owner = resource.get("owner") or {}
                location = resource.get("location") or {}

                parameters = {
                    "source_resource_id": record["id"],
                    "device_id": resource["id"],
                    "patient_reference": patient.get("reference"),
                    "status": resource.get("status"),
                    "device_type_code": coding.get("code"),
                    "device_type_display": (
                        coding.get("display") or device_type.get("text")
                    ),
                    "device_type_system": coding.get("system"),
                    "device_name": device_name,
                    "serial_number": resource.get("serialNumber"),
                    "lot_number": resource.get("lotNumber"),
                    "distinct_identifier": resource.get(
                        "distinctIdentifier"
                    ),
                    "manufacture_date": resource.get("manufactureDate"),
                    "expiration_date": resource.get("expirationDate"),
                    "udi_carrier": json.dumps(resource.get("udiCarrier") or []),
                    "manufacturer": manufacturer,
                    "model_number": resource.get("modelNumber"),
                    "owner_reference": owner.get("reference"),
                    "location_reference": location.get("reference"),
                    "version": (
                        json.dumps(resource.get("version"))
                        if resource.get("version") is not None
                        else None
                    ),
                    "resource": json.dumps(resource),
                }

                required_fields = [
                    "device_id",
                    "patient_reference",
                    "status",
                    "device_type_code",
                    "device_type_display",
                    "device_type_system",
                    "device_name",
                    "serial_number",
                    "lot_number",
                    "distinct_identifier",
                    "manufacture_date",
                    "expiration_date",
                ]

                missing = [
                    field for field in required_fields
                    if parameters[field] is None
                ]

                if missing:
                    raise ValueError(
                        f"Missing required fields: {missing}"
                    )

                with connection.begin_nested():
                    connection.execute(upsert_query, parameters)

                processed += 1

            except Exception as error:
                failed.append((record["id"], str(error)))

    with engine.connect() as connection:
        staged_count = connection.execute(
            text("SELECT COUNT(*) FROM stg_device")
        ).scalar_one()

    print("\nDEVICE EXTRACTION SUMMARY")
    print("=" * 60)
    print(f"Source records: {len(records)}")
    print(f"Processed records: {processed}")
    print(f"Failed records: {len(failed)}")
    print(f"Total staged records: {staged_count}")

    if failed:
        print("\nFAILED RECORDS")
        for source_id, error in failed:
            print(f"Source ID {source_id}: {error}")

    if len(records) == processed and staged_count == len(records):
        print("\nReconciliation: PASS")
    else:
        print("\nReconciliation: REVIEW")


if __name__ == "__main__":
    extract_devices()
