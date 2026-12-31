
import json

from sqlalchemy import text

from ingestion.database import engine


def extract_practitioner_roles():

    counters = {
        "practitioner_roles": 0,
        "codes": 0,
        "specialties": 0,
        "locations": 0,
        "telecom": 0,
        "telecom_extensions": 0,
        "practitioners": 0,
        "organizations": 0,
    }

    failed = []

    with engine.connect() as connection:

        source_records = connection.execute(text("""
            SELECT id, resource
            FROM fhir_resources
            WHERE resource_type = 'PractitionerRole'
            ORDER BY id
        """)).fetchall()

    print("\nPRACTITIONER ROLE EXTRACTION")
    print("=" * 65)
    print(f"Source PractitionerRole records: {len(source_records)}")

    with engine.begin() as connection:

        for source_record in source_records:

            source_id = source_record.id
            resource = source_record.resource

            if isinstance(resource, str):
                resource = json.loads(resource)

            role_id = resource.get("id")

            try:
                with connection.begin_nested():

                    # Remove previous staged record.
                    # Cascading deletes remove all child records.
                    connection.execute(text("""
                        DELETE FROM stg_practitioner_role
                        WHERE source_resource_id = :source_id
                    """), {"source_id": source_id})

                    # 1. Main PractitionerRole record
                    connection.execute(text("""
                        INSERT INTO stg_practitioner_role (
                            source_resource_id,
                            practitioner_role_id,
                            resource
                        )
                        VALUES (
                            :source_id,
                            :role_id,
                            CAST(:resource AS JSONB)
                        )
                    """), {
                        "source_id": source_id,
                        "role_id": role_id,
                        "resource": json.dumps(resource),
                    })

                    counters["practitioner_roles"] += 1

                    # 2. Role classifications
                    for code_index, code_item in enumerate(
                        resource.get("code", [])
                    ):

                        for coding_index, coding in enumerate(
                            code_item.get("coding", [])
                        ):

                            connection.execute(text("""
                                INSERT INTO stg_practitioner_role_codes (
                                    practitioner_role_id,
                                    code_sequence,
                                    coding_sequence,
                                    code,
                                    display,
                                    system,
                                    concept_text
                                )
                                VALUES (
                                    :role_id,
                                    :code_sequence,
                                    :coding_sequence,
                                    :code,
                                    :display,
                                    :system,
                                    :concept_text
                                )
                            """), {
                                "role_id": role_id,
                                "code_sequence": code_index,
                                "coding_sequence": coding_index,
                                "code": coding.get("code"),
                                "display": coding.get("display"),
                                "system": coding.get("system"),
                                "concept_text": code_item.get("text"),
                            })

                            counters["codes"] += 1

                    # 3. Specialty classifications
                    for specialty_index, specialty_item in enumerate(
                        resource.get("specialty", [])
                    ):

                        for coding_index, coding in enumerate(
                            specialty_item.get("coding", [])
                        ):

                            connection.execute(text("""
                                INSERT INTO stg_practitioner_role_specialties (
                                    practitioner_role_id,
                                    specialty_sequence,
                                    coding_sequence,
                                    code,
                                    display,
                                    system,
                                    concept_text
                                )
                                VALUES (
                                    :role_id,
                                    :specialty_sequence,
                                    :coding_sequence,
                                    :code,
                                    :display,
                                    :system,
                                    :concept_text
                                )
                            """), {
                                "role_id": role_id,
                                "specialty_sequence": specialty_index,
                                "coding_sequence": coding_index,
                                "code": coding.get("code"),
                                "display": coding.get("display"),
                                "system": coding.get("system"),
                                "concept_text": specialty_item.get("text"),
                            })

                            counters["specialties"] += 1

                    # 4. Location references
                    for location_index, location in enumerate(
                        resource.get("location", [])
                    ):

                        identifier = location.get("identifier", {})

                        connection.execute(text("""
                            INSERT INTO stg_practitioner_role_locations (
                                practitioner_role_id,
                                location_sequence,
                                reference_system,
                                reference_value,
                                display
                            )
                            VALUES (
                                :role_id,
                                :sequence,
                                :system,
                                :value,
                                :display
                            )
                        """), {
                            "role_id": role_id,
                            "sequence": location_index,
                            "system": identifier.get("system"),
                            "value": identifier.get("value"),
                            "display": location.get("display"),
                        })

                        counters["locations"] += 1

                    # 5. Telecom entries and nested extensions
                    for telecom_index, telecom in enumerate(
                        resource.get("telecom", [])
                    ):

                        telecom_result = connection.execute(text("""
                            INSERT INTO stg_practitioner_role_telecom (
                                practitioner_role_id,
                                telecom_sequence,
                                system,
                                value,
                                telecom_use
                            )
                            VALUES (
                                :role_id,
                                :sequence,
                                :system,
                                :value,
                                :telecom_use
                            )
                            RETURNING id
                        """), {
                            "role_id": role_id,
                            "sequence": telecom_index,
                            "system": telecom.get("system"),
                            "value": telecom.get("value"),
                            "telecom_use": telecom.get("use"),
                        })

                        telecom_id = telecom_result.scalar_one()
                        counters["telecom"] += 1

                        for extension_index, extension in enumerate(
                            telecom.get("extension", [])
                        ):

                            connection.execute(text("""
                                INSERT INTO stg_practitioner_role_telecom_extensions (
                                    telecom_id,
                                    extension_sequence,
                                    extension_url,
                                    value_boolean
                                )
                                VALUES (
                                    :telecom_id,
                                    :sequence,
                                    :url,
                                    :value_boolean
                                )
                            """), {
                                "telecom_id": telecom_id,
                                "sequence": extension_index,
                                "url": extension.get("url"),
                                "value_boolean": extension.get("valueBoolean"),
                            })

                            counters["telecom_extensions"] += 1

                    # 6. Practitioner identifier reference
                    practitioner = resource.get("practitioner", {})
                    practitioner_identifier = practitioner.get(
                        "identifier", {}
                    )

                    if practitioner_identifier:
                        connection.execute(text("""
                            INSERT INTO stg_practitioner_role_practitioners (
                                practitioner_role_id,
                                reference_system,
                                reference_value,
                                display
                            )
                            VALUES (
                                :role_id,
                                :system,
                                :value,
                                :display
                            )
                        """), {
                            "role_id": role_id,
                            "system": practitioner_identifier.get("system"),
                            "value": practitioner_identifier.get("value"),
                            "display": practitioner.get("display"),
                        })

                        counters["practitioners"] += 1

                    # 7. Organization identifier reference
                    organization = resource.get("organization", {})
                    organization_identifier = organization.get(
                        "identifier", {}
                    )

                    if organization_identifier:
                        connection.execute(text("""
                            INSERT INTO stg_practitioner_role_organizations (
                                practitioner_role_id,
                                reference_system,
                                reference_value,
                                display
                            )
                            VALUES (
                                :role_id,
                                :system,
                                :value,
                                :display
                            )
                        """), {
                            "role_id": role_id,
                            "system": organization_identifier.get("system"),
                            "value": organization_identifier.get("value"),
                            "display": organization.get("display"),
                        })

                        counters["organizations"] += 1

            except Exception as error:
                failed.append((source_id, str(error)))

    print("\nPRACTITIONER ROLE EXTRACTION SUMMARY")
    print("=" * 65)

    labels = {
        "practitioner_roles": "Processed PractitionerRoles",
        "codes": "Staged role codings",
        "specialties": "Staged specialty codings",
        "locations": "Staged location references",
        "telecom": "Staged telecom entries",
        "telecom_extensions": "Staged telecom extensions",
        "practitioners": "Staged Practitioner references",
        "organizations": "Staged Organization references",
    }

    for key, label in labels.items():
        print(f"{label}: {counters[key]}")

    print(f"Failed PractitionerRoles: {len(failed)}")

    if failed:
        print("\nFAILED RECORDS")
        print("-" * 65)

        for source_id, error in failed:
            print(f"Source ID {source_id}: {error}")

    # Reconciliation
    with engine.connect() as connection:

        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'PractitionerRole'
        """)).scalar_one()

        staged_count = connection.execute(text("""
            SELECT COUNT(*) FROM stg_practitioner_role
        """)).scalar_one()

    print("\nRECONCILIATION")
    print("-" * 65)
    print(f"Source records: {source_count}")
    print(f"Staged records: {staged_count}")

    if source_count == staged_count and not failed:
        print("PASS")
    else:
        print("FAIL")


if __name__ == "__main__":
    extract_practitioner_roles()
