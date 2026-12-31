
import json

from sqlalchemy import text

from ingestion.database import engine


def extract_practitioners():
    source_query = text("""
        SELECT id, resource
        FROM fhir_resources
        WHERE resource_type = 'Practitioner'
        ORDER BY id
    """)

    insert_practitioner = text("""
        INSERT INTO stg_practitioner (
            source_resource_id,
            practitioner_id,
            active,
            gender,
            resource
        )
        VALUES (
            :source_resource_id,
            :practitioner_id,
            :active,
            :gender,
            CAST(:resource AS JSONB)
        )
        ON CONFLICT (source_resource_id)
        DO UPDATE SET
            practitioner_id = EXCLUDED.practitioner_id,
            active = EXCLUDED.active,
            gender = EXCLUDED.gender,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP
        RETURNING id
    """)

    insert_name = text("""
        INSERT INTO stg_practitioner_names (
            practitioner_id,
            name_sequence,
            prefix,
            given,
            family
        )
        VALUES (
            :practitioner_id,
            :name_sequence,
            CAST(:prefix AS JSONB),
            CAST(:given AS JSONB),
            :family
        )
    """)

    insert_address = text("""
        INSERT INTO stg_practitioner_addresses (
            practitioner_id,
            address_sequence,
            address_lines,
            city,
            state,
            postal_code,
            country,
            address_type
        )
        VALUES (
            :practitioner_id,
            :address_sequence,
            CAST(:address_lines AS JSONB),
            :city,
            :state,
            :postal_code,
            :country,
            :address_type
        )
    """)

    insert_telecom = text("""
        INSERT INTO stg_practitioner_telecom (
            practitioner_id,
            telecom_sequence,
            system,
            value,
            "use"
        )
        VALUES (
            :practitioner_id,
            :telecom_sequence,
            :system,
            :value,
            :use
        )
        RETURNING id
    """)

    insert_identifier = text("""
        INSERT INTO stg_practitioner_identifiers (
            practitioner_id,
            identifier_sequence,
            identifier_system,
            identifier_value
        )
        VALUES (
            :practitioner_id,
            :identifier_sequence,
            :identifier_system,
            :identifier_value
        )
    """)

    insert_extension = text("""
        INSERT INTO stg_practitioner_extensions (
            practitioner_id,
            extension_sequence,
            extension_url,
            value_integer
        )
        VALUES (
            :practitioner_id,
            :extension_sequence,
            :extension_url,
            :value_integer
        )
    """)

    insert_telecom_extension = text("""
        INSERT INTO stg_practitioner_telecom_extensions (
            practitioner_telecom_id,
            extension_sequence,
            extension_url,
            value_boolean
        )
        VALUES (
            :practitioner_telecom_id,
            :extension_sequence,
            :extension_url,
            :value_boolean
        )
    """)

    processed = 0
    failed = []

    total_names = 0
    total_addresses = 0
    total_telecoms = 0
    total_identifiers = 0
    total_extensions = 0
    total_telecom_extensions = 0

    print("\nPRACTITIONER EXTRACTION")
    print("=" * 65)

    with engine.begin() as connection:
        records = connection.execute(
            source_query
        ).mappings().all()

        print(f"Source Practitioner records: {len(records)}")

        for record in records:
            resource = record["resource"]
            practitioner_id = resource["id"]

            try:
                with connection.begin_nested():
                    connection.execute(
                        text("""
                            DELETE FROM stg_practitioner
                            WHERE source_resource_id = :source_id
                        """),
                        {"source_id": record["id"]},
                    )

                    connection.execute(
                        insert_practitioner,
                        {
                            "source_resource_id": record["id"],
                            "practitioner_id": practitioner_id,
                            "active": resource["active"],
                            "gender": resource["gender"],
                            "resource": json.dumps(resource),
                        },
                    )

                    for sequence, name in enumerate(
                        resource.get("name", []), start=1
                    ):
                        connection.execute(
                            insert_name,
                            {
                                "practitioner_id": practitioner_id,
                                "name_sequence": sequence,
                                "prefix": json.dumps(
                                    name.get("prefix", [])
                                ),
                                "given": json.dumps(
                                    name.get("given", [])
                                ),
                                "family": name.get("family"),
                            },
                        )
                        total_names += 1

                    for sequence, address in enumerate(
                        resource.get("address", []), start=1
                    ):
                        connection.execute(
                            insert_address,
                            {
                                "practitioner_id": practitioner_id,
                                "address_sequence": sequence,
                                "address_lines": json.dumps(
                                    address.get("line", [])
                                ),
                                "city": address.get("city"),
                                "state": address.get("state"),
                                "postal_code": address.get("postalCode"),
                                "country": address.get("country"),
                                "address_type": address.get("type"),
                            },
                        )
                        total_addresses += 1

                    for sequence, telecom in enumerate(
                        resource.get("telecom", []), start=1
                    ):
                        result = connection.execute(
                            insert_telecom,
                            {
                                "practitioner_id": practitioner_id,
                                "telecom_sequence": sequence,
                                "system": telecom.get("system"),
                                "value": telecom.get("value"),
                                "use": telecom.get("use"),
                            },
                        )

                        telecom_id = result.scalar_one()
                        total_telecoms += 1

                        for ext_sequence, extension in enumerate(
                            telecom.get("extension", []), start=1
                        ):
                            connection.execute(
                                insert_telecom_extension,
                                {
                                    "practitioner_telecom_id": telecom_id,
                                    "extension_sequence": ext_sequence,
                                    "extension_url": extension["url"],
                                    "value_boolean": extension.get(
                                        "valueBoolean"
                                    ),
                                },
                            )
                            total_telecom_extensions += 1

                    for sequence, identifier in enumerate(
                        resource.get("identifier", []), start=1
                    ):
                        connection.execute(
                            insert_identifier,
                            {
                                "practitioner_id": practitioner_id,
                                "identifier_sequence": sequence,
                                "identifier_system": identifier.get(
                                    "system"
                                ),
                                "identifier_value": identifier["value"],
                            },
                        )
                        total_identifiers += 1

                    for sequence, extension in enumerate(
                        resource.get("extension", []), start=1
                    ):
                        connection.execute(
                            insert_extension,
                            {
                                "practitioner_id": practitioner_id,
                                "extension_sequence": sequence,
                                "extension_url": extension["url"],
                                "value_integer": extension.get(
                                    "valueInteger"
                                ),
                            },
                        )
                        total_extensions += 1

                processed += 1

            except Exception as error:
                failed.append(
                    {
                        "practitioner_id": practitioner_id,
                        "error": str(error),
                    }
                )

    with engine.connect() as connection:
        staged_count = connection.execute(
            text("SELECT COUNT(*) FROM stg_practitioner")
        ).scalar_one()

    print("\nPRACTITIONER EXTRACTION SUMMARY")
    print("=" * 65)
    print(f"Processed Practitioners: {processed}")
    print(f"Staged Practitioners: {staged_count}")
    print(f"Staged names: {total_names}")
    print(f"Staged addresses: {total_addresses}")
    print(f"Staged telecom entries: {total_telecoms}")
    print(f"Staged identifiers: {total_identifiers}")
    print(f"Staged extensions: {total_extensions}")
    print(
        f"Staged telecom extensions: {total_telecom_extensions}"
    )
    print(f"Failed Practitioners: {len(failed)}")

    if failed:
        print("\nFAILED RECORDS")
        for item in failed:
            print(item)

    print("\nRECONCILIATION")
    if processed == len(records) and not failed and staged_count == len(records):
        print("PASS")
    else:
        print("FAIL")


if __name__ == "__main__":
    extract_practitioners()
