
import json

from sqlalchemy import text

from ingestion.database import engine


SOURCE_QUERY = """
    SELECT id, resource
    FROM fhir_resources
    WHERE resource_type = 'Organization'
    ORDER BY id
"""


def parse_resource(resource):
    return json.loads(resource) if isinstance(resource, str) else resource


def extract_organizations():

    with engine.connect() as connection:
        source_records = connection.execute(
            text(SOURCE_QUERY)
        ).fetchall()

    print("\nORGANIZATION EXTRACTION")
    print("=" * 65)
    print(f"Source Organization records: {len(source_records)}")

    counts = {
        "organizations": 0,
        "identifiers": 0,
        "type_codings": 0,
        "addresses": 0,
        "telecom": 0,
        "extensions": 0,
    }

    failed = []

    with engine.begin() as connection:

        for record in source_records:

            try:
                resource = parse_resource(record.resource)

                organization_id = resource.get("id")

                if not organization_id:
                    raise ValueError("Missing Organization resource ID")

                # Main Organization record
                connection.execute(
                    text("""
                        INSERT INTO stg_organization (
                            organization_id,
                            source_resource_id,
                            active,
                            name,
                            source_resource
                        )
                        VALUES (
                            :organization_id,
                            :source_resource_id,
                            :active,
                            :name,
                            CAST(:source_resource AS JSONB)
                        )
                        ON CONFLICT (organization_id)
                        DO UPDATE SET
                            source_resource_id = EXCLUDED.source_resource_id,
                            active = EXCLUDED.active,
                            name = EXCLUDED.name,
                            source_resource = EXCLUDED.source_resource
                    """),
                    {
                        "organization_id": organization_id,
                        "source_resource_id": record.id,
                        "active": resource.get("active"),
                        "name": resource.get("name"),
                        "source_resource": json.dumps(resource),
                    }
                )

                counts["organizations"] += 1

                # Identifiers
                for identifier in resource.get("identifier", []):

                    connection.execute(
                        text("""
                            INSERT INTO stg_organization_identifiers (
                                organization_id,
                                identifier_system,
                                identifier_value
                            )
                            VALUES (
                                :organization_id,
                                :system,
                                :value
                            )
                            ON CONFLICT DO NOTHING
                        """),
                        {
                            "organization_id": organization_id,
                            "system": identifier.get("system"),
                            "value": identifier.get("value"),
                        }
                    )

                    counts["identifiers"] += 1

                # Organization type codings
                for type_item in resource.get("type", []):

                    for coding in type_item.get("coding", []):

                        connection.execute(
                            text("""
                                INSERT INTO stg_organization_type_codings (
                                    organization_id,
                                    coding_system,
                                    coding_code,
                                    coding_display
                                )
                                VALUES (
                                    :organization_id,
                                    :system,
                                    :code,
                                    :display
                                )
                            """),
                            {
                                "organization_id": organization_id,
                                "system": coding.get("system"),
                                "code": coding.get("code"),
                                "display": coding.get("display"),
                            }
                        )

                        counts["type_codings"] += 1

                # Addresses
                for address in resource.get("address", []):

                    connection.execute(
                        text("""
                            INSERT INTO stg_organization_addresses (
                                organization_id,
                                address_use,
                                address_type,
                                address_text,
                                address_lines,
                                city,
                                district,
                                state,
                                postal_code,
                                country
                            )
                            VALUES (
                                :organization_id,
                                :use,
                                :type,
                                :text,
                                CAST(:lines AS JSONB),
                                :city,
                                :district,
                                :state,
                                :postal_code,
                                :country
                            )
                        """),
                        {
                            "organization_id": organization_id,
                            "use": address.get("use"),
                            "type": address.get("type"),
                            "text": address.get("text"),
                            "lines": json.dumps(address.get("line", [])),
                            "city": address.get("city"),
                            "district": address.get("district"),
                            "state": address.get("state"),
                            "postal_code": address.get("postalCode"),
                            "country": address.get("country"),
                        }
                    )

                    counts["addresses"] += 1

                # Telecom entries
                for telecom in resource.get("telecom", []):

                    connection.execute(
                        text("""
                            INSERT INTO stg_organization_telecom (
                                organization_id,
                                telecom_system,
                                telecom_value,
                                telecom_use,
                                rank
                            )
                            VALUES (
                                :organization_id,
                                :system,
                                :value,
                                :use,
                                :rank
                            )
                        """),
                        {
                            "organization_id": organization_id,
                            "system": telecom.get("system"),
                            "value": telecom.get("value"),
                            "use": telecom.get("use"),
                            "rank": telecom.get("rank"),
                        }
                    )

                    counts["telecom"] += 1

                # Extensions
                for extension in resource.get("extension", []):

                    value_fields = [
                        key for key in extension
                        if key.startswith("value")
                    ]

                    value_type = (
                        value_fields[0].replace("value", "")
                        if value_fields else None
                    )

                    value = (
                        extension.get(value_fields[0])
                        if value_fields else None
                    )

                    connection.execute(
                        text("""
                            INSERT INTO stg_organization_extensions (
                                organization_id,
                                extension_url,
                                value_type,
                                value_integer,
                                value_string,
                                value_boolean,
                                value_decimal,
                                value_code,
                                value_date,
                                value_datetime,
                                source_extension
                            )
                            VALUES (
                                :organization_id,
                                :url,
                                :value_type,
                                :value_integer,
                                :value_string,
                                :value_boolean,
                                :value_decimal,
                                :value_code,
                                :value_date,
                                :value_datetime,
                                CAST(:source_extension AS JSONB)
                            )
                        """),
                        {
                            "organization_id": organization_id,
                            "url": extension.get("url"),
                            "value_type": value_type,
                            "value_integer": value if value_type == "Integer" else None,
                            "value_string": value if value_type == "String" else None,
                            "value_boolean": value if value_type == "Boolean" else None,
                            "value_decimal": value if value_type == "Decimal" else None,
                            "value_code": value if value_type == "Code" else None,
                            "value_date": value if value_type == "Date" else None,
                            "value_datetime": value if value_type == "DateTime" else None,
                            "source_extension": json.dumps(extension),
                        }
                    )

                    counts["extensions"] += 1

            except Exception as error:
                failed.append((record.id, str(error)))

                # A failed source record must not leave partial child rows.
                # The outer transaction will be rolled back below.
                raise RuntimeError(
                    f"Organization extraction failed for source row "
                    f"{record.id}: {error}"
                ) from error

    # Database reconciliation
    table_names = {
        "organizations": "stg_organization",
        "identifiers": "stg_organization_identifiers",
        "type_codings": "stg_organization_type_codings",
        "addresses": "stg_organization_addresses",
        "telecom": "stg_organization_telecom",
        "extensions": "stg_organization_extensions",
    }

    database_counts = {}

    with engine.connect() as connection:
        for key, table in table_names.items():
            database_counts[key] = connection.execute(
                text(f"SELECT COUNT(*) FROM {table}")
            ).scalar_one()

    print("\nORGANIZATION EXTRACTION SUMMARY")
    print("=" * 65)

    for key, count in counts.items():
        print(f"Processed {key}: {count}")

    print("\nDATABASE TABLE COUNTS")
    print("-" * 65)

    for key, count in database_counts.items():
        print(f"{table_names[key]}: {count}")

    print("\nRECONCILIATION")
    print("-" * 65)

    reconciliation_passed = True

    for key, expected in counts.items():
        actual = database_counts[key]

        # Existing rows from a previous successful run may be present.
        # Compare with the current source-derived expected counts.
        if actual != expected:
            reconciliation_passed = False

        print(
            f"{key}: expected {expected}, "
            f"database total {actual}"
        )

    if failed or not reconciliation_passed:
        raise RuntimeError("Organization extraction reconciliation failed.")

    print("\nStatus: PASS")


if __name__ == "__main__":
    extract_organizations()
