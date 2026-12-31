
import json
from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def parse_resource(resource):
    return json.loads(resource) if isinstance(resource, str) else resource


def profile_organizations():

    with engine.connect() as connection:
        records = connection.execute(text("""
            SELECT id, resource
            FROM fhir_resources
            WHERE resource_type = 'Organization'
            ORDER BY id
        """)).fetchall()

    resources = [
        (record.id, parse_resource(record.resource))
        for record in records
    ]

    total = len(resources)

    print("\nORGANIZATION RESOURCE PROFILE")
    print("=" * 70)
    print(f"Total Organization records: {total}")

    # 1. Field completeness
    print("\nFIELD COMPLETENESS")
    print("-" * 70)

    fields = [
        "id",
        "active",
        "name",
        "type",
        "identifier",
        "address",
        "telecom",
        "extension",
        "meta",
    ]

    for field in fields:
        populated = sum(
            resource.get(field) not in (None, "", [])
            for _, resource in resources
        )

        print(
            f"{field}: {populated} populated, "
            f"{total - populated} missing"
        )

    # 2. Organization identifiers
    identifier_systems = Counter()
    identifier_values = Counter()
    identifier_combinations = Counter()

    for _, resource in resources:
        for identifier in resource.get("identifier", []):
            system = identifier.get("system")
            value = identifier.get("value")

            identifier_systems[system] += 1
            identifier_values[value] += 1
            identifier_combinations[(system, value)] += 1

    print("\nIDENTIFIER PROFILE")
    print("-" * 70)

    for system, count in identifier_systems.items():
        print(f"System: {system} | Count: {count}")

    print(f"Total identifiers: {sum(identifier_systems.values())}")
    print(f"Unique identifier values: {len(identifier_values)}")

    duplicate_identifiers = sum(
        count > 1 for count in identifier_combinations.values()
    )

    missing_identifiers = sum(
        not identifier.get("system") or not identifier.get("value")
        for _, resource in resources
        for identifier in resource.get("identifier", [])
    )

    print(f"Duplicate identifier combinations: {duplicate_identifiers}")
    print(f"Missing identifier fields: {missing_identifiers}")

    # 3. Organization type coding profile
    coding_systems = Counter()
    coding_details = Counter()
    missing_type_codings = 0

    for _, resource in resources:
        for type_item in resource.get("type", []):
            codings = type_item.get("coding", [])

            if not codings:
                missing_type_codings += 1

            for coding in codings:
                coding_systems[coding.get("system")] += 1

                coding_details[
                    (
                        coding.get("code"),
                        coding.get("display"),
                    )
                ] += 1

    print("\nORGANIZATION TYPE CODING PROFILE")
    print("-" * 70)

    for system, count in coding_systems.items():
        print(f"{system}: {count}")

    for (code, display), count in coding_details.items():
        print(f"{code} | {display}: {count}")

    print(f"Type entries without codings: {missing_type_codings}")

    # 4. Active status
    active_status = Counter(
        str(resource.get("active"))
        for _, resource in resources
    )

    print("\nACTIVE STATUS DISTRIBUTION")
    print("-" * 70)

    for status, count in active_status.items():
        print(f"{status}: {count}")

    # 5. Address completeness
    address_fields = [
        "line",
        "city",
        "state",
        "postalCode",
        "country",
    ]

    address_completeness = Counter()
    address_types = Counter()

    for _, resource in resources:
        for address in resource.get("address", []):

            for field in address_fields:
                value = address.get(field)

                if value not in (None, "", []):
                    address_completeness[field] += 1

            address_types[
                address.get("type", "Missing type")
            ] += 1

    print("\nADDRESS FIELD COMPLETENESS")
    print("-" * 70)

    for field in address_fields:
        populated = address_completeness[field]

        print(
            f"{field}: {populated} populated, "
            f"{sum(len(r.get('address', [])) for _, r in resources) - populated} missing"
        )

    print("\nADDRESS TYPE DISTRIBUTION")
    print("-" * 70)

    for address_type, count in address_types.items():
        print(f"{address_type}: {count}")

    # 6. Telecom profile
    telecom_systems = Counter()
    telecom_uses = Counter()
    missing_telecom_values = 0

    for _, resource in resources:
        for telecom in resource.get("telecom", []):

            telecom_systems[
                telecom.get("system", "Missing system")
            ] += 1

            telecom_uses[
                telecom.get("use", "Missing use")
            ] += 1

            if not telecom.get("value"):
                missing_telecom_values += 1

    print("\nTELECOM PROFILE")
    print("-" * 70)

    for system, count in telecom_systems.items():
        print(f"System {system}: {count}")

    for use, count in telecom_uses.items():
        print(f"Use {use}: {count}")

    print(f"Missing telecom values: {missing_telecom_values}")

    # 7. Extension profile
    extension_urls = Counter()
    extension_value_types = Counter()
    extension_values = Counter()
    missing_extension_urls = 0

    for _, resource in resources:
        for extension in resource.get("extension", []):

            url = extension.get("url")

            if not url:
                missing_extension_urls += 1
                url = "Missing URL"

            extension_urls[url] += 1

            value_fields = [
                key for key in extension
                if key.startswith("value")
            ]

            if not value_fields:
                extension_value_types["No value[x]"] += 1
                continue

            for value_field in value_fields:
                extension_value_types[value_field] += 1
                extension_values[url] += 1

    print("\nEXTENSION URL DISTRIBUTION")
    print("-" * 70)

    for url, count in extension_urls.items():
        print(f"{url}: {count}")

    print("\nEXTENSION VALUE TYPES")
    print("-" * 70)

    for value_type, count in extension_value_types.items():
        print(f"{value_type}: {count}")

    print(f"Missing extension URLs: {missing_extension_urls}")

    # 8. Extension value summaries
    print("\nEXTENSION VALUE SUMMARY")
    print("-" * 70)

    numeric_extensions = Counter()

    for _, resource in resources:
        for extension in resource.get("extension", []):

            url = extension.get("url", "Missing URL")

            for key, value in extension.items():

                if key == "valueInteger" and isinstance(value, int):
                    numeric_extensions[url] += value

    for url, total_value in numeric_extensions.items():
        print(f"{url}: total value = {total_value}")

    # 9. Multiple nested entries
    print("\nMULTIPLE ENTRY PROFILE")
    print("-" * 70)

    multiple_identifiers = 0
    multiple_types = 0
    multiple_addresses = 0
    multiple_telecom = 0
    multiple_extensions = 0

    for _, resource in resources:

        multiple_identifiers += len(resource.get("identifier", [])) > 1
        multiple_types += len(resource.get("type", [])) > 1
        multiple_addresses += len(resource.get("address", [])) > 1
        multiple_telecom += len(resource.get("telecom", [])) > 1
        multiple_extensions += len(resource.get("extension", [])) > 4

    print(f"Organizations with multiple identifiers: {multiple_identifiers}")
    print(f"Organizations with multiple types: {multiple_types}")
    print(f"Organizations with multiple addresses: {multiple_addresses}")
    print(f"Organizations with multiple telecom entries: {multiple_telecom}")
    print(f"Organizations with more than 4 extensions: {multiple_extensions}")

    # 10. Resource profile summary
    print("\nORGANIZATION PROFILE SUMMARY")
    print("=" * 70)
    print(f"Total organizations: {total}")
    print(f"Total extensions: {sum(extension_urls.values())}")
    print(f"Unique extension URLs: {len(extension_urls)}")
    print(f"Duplicate identifier combinations: {duplicate_identifiers}")
    print(f"Missing identifier fields: {missing_identifiers}")
    print(f"Missing extension URLs: {missing_extension_urls}")


if __name__ == "__main__":
    profile_organizations()
