
import json

from sqlalchemy import text

from ingestion.database import engine


def extract_locations():
    source_query = """
        SELECT id AS source_resource_id, resource
        FROM fhir_resources
        WHERE resource_type = 'Location'
        ORDER BY id;
    """

    insert_query = """
        INSERT INTO stg_location (
            source_resource_id,
            location_id,
            status,
            name,
            address_line,
            address_city,
            address_state,
            address_postal_code,
            address_country,
            latitude,
            longitude,
            managing_organization_reference,
            managing_organization_display,
            managing_organization_identifier_system,
            managing_organization_identifier_value,
            identifiers,
            telecom,
            resource
        )
        VALUES (
            :source_resource_id,
            :location_id,
            :status,
            :name,
            CAST(:address_line AS JSONB),
            :address_city,
            :address_state,
            :address_postal_code,
            :address_country,
            :latitude,
            :longitude,
            :managing_organization_reference,
            :managing_organization_display,
            :managing_organization_identifier_system,
            :managing_organization_identifier_value,
            CAST(:identifiers AS JSONB),
            CAST(:telecom AS JSONB),
            CAST(:resource AS JSONB)
        )
        ON CONFLICT (source_resource_id)
        DO UPDATE SET
            location_id = EXCLUDED.location_id,
            status = EXCLUDED.status,
            name = EXCLUDED.name,
            address_line = EXCLUDED.address_line,
            address_city = EXCLUDED.address_city,
            address_state = EXCLUDED.address_state,
            address_postal_code = EXCLUDED.address_postal_code,
            address_country = EXCLUDED.address_country,
            latitude = EXCLUDED.latitude,
            longitude = EXCLUDED.longitude,
            managing_organization_reference =
                EXCLUDED.managing_organization_reference,
            managing_organization_display =
                EXCLUDED.managing_organization_display,
            managing_organization_identifier_system =
                EXCLUDED.managing_organization_identifier_system,
            managing_organization_identifier_value =
                EXCLUDED.managing_organization_identifier_value,
            identifiers = EXCLUDED.identifiers,
            telecom = EXCLUDED.telecom,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP;
    """

    processed = 0
    failed = []

    with engine.begin() as connection:
        source_records = connection.execute(
            text(source_query)
        ).mappings().all()

        print(f"Source Location records: {len(source_records)}")

        for record in source_records:
            resource = record["resource"]

            try:
                address = resource.get("address") or {}
                position = resource.get("position") or {}
                managing_org = resource.get("managingOrganization") or {}
                managing_org_identifier = managing_org.get("identifier") or {}

                params = {
                    "source_resource_id": record["source_resource_id"],
                    "location_id": resource.get("id"),
                    "status": resource.get("status"),
                    "name": resource.get("name"),
                    "address_line": json.dumps(address.get("line")),
                    "address_city": address.get("city"),
                    "address_state": address.get("state"),
                    "address_postal_code": address.get("postalCode"),
                    "address_country": address.get("country"),
                    "latitude": position.get("latitude"),
                    "longitude": position.get("longitude"),
                    "managing_organization_reference": managing_org.get("reference"),
                    "managing_organization_display": managing_org.get("display"),
                    "managing_organization_identifier_system":
                        managing_org_identifier.get("system"),
                    "managing_organization_identifier_value":
                        managing_org_identifier.get("value"),
                    "identifiers": json.dumps(resource.get("identifier") or []),
                    "telecom": json.dumps(resource.get("telecom") or []),
                    "resource": json.dumps(resource),
                }

                if not params["location_id"]:
                    raise ValueError("Missing Location ID")

                if not params["status"]:
                    raise ValueError("Missing Location status")

                with connection.begin_nested():
                    connection.execute(text(insert_query), params)

                processed += 1

            except Exception as error:
                failed.append({
                    "source_resource_id": record["source_resource_id"],
                    "location_id": resource.get("id"),
                    "error": str(error),
                })

    with engine.connect() as connection:
        staged_count = connection.execute(
            text("SELECT COUNT(*) FROM stg_location")
        ).scalar_one()

    print("\nLOCATION EXTRACTION SUMMARY")
    print("=" * 65)
    print(f"Source records:       {len(source_records)}")
    print(f"Processed records:    {processed}")
    print(f"Failed records:       {len(failed)}")
    print(f"Total staged records: {staged_count}")

    if failed:
        print("\nFAILED RECORDS")
        for failure in failed:
            print(failure)

    print(
        "\nReconciliation: "
        + ("PASS" if len(source_records) == processed and not failed
           and staged_count == len(source_records) else "REVIEW")
    )


if __name__ == "__main__":
    extract_locations()
