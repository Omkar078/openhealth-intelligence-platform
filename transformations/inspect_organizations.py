
import json
from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def parse_resource(resource):
    return json.loads(resource) if isinstance(resource, str) else resource


def inspect_organizations():

    with engine.connect() as connection:
        records = connection.execute(text("""
            SELECT id, resource
            FROM fhir_resources
            WHERE resource_type = 'Organization'
            ORDER BY id
        """)).fetchall()

    print("\nORGANIZATION RESOURCE INSPECTION")
    print("=" * 70)
    print(f"Total Organization records: {len(records)}")

    if not records:
        print("No Organization records found.")
        return

    resources = [
        (record.id, parse_resource(record.resource))
        for record in records
    ]

    # Field completeness
    print("\nFIELD COMPLETENESS")
    print("-" * 70)

    field_counts = Counter()

    for _, resource in resources:
        for key, value in resource.items():
            if value is not None and value != "" and value != []:
                field_counts[key] += 1

    all_fields = sorted({
        key
        for _, resource in resources
        for key in resource.keys()
    })

    for field in all_fields:
        populated = field_counts[field]
        missing = len(resources) - populated
        print(
            f"{field}: {populated} populated, "
            f"{missing} missing"
        )

    # Resource type distribution
    resource_types = Counter(
        resource.get("resourceType")
        for _, resource in resources
    )

    print("\nRESOURCE TYPE DISTRIBUTION")
    print("-" * 70)

    for resource_type, count in resource_types.items():
        print(f"{resource_type}: {count}")

    # Nested structures
    print("\nNESTED RECORD COUNTS")
    print("-" * 70)

    nested_fields = [
        "identifier",
        "type",
        "name",
        "alias",
        "telecom",
        "address",
        "contact",
        "endpoint",
        "qualification",
        "extension",
    ]

    for field in nested_fields:
        total = sum(
            len(resource.get(field, []))
            if isinstance(resource.get(field), list)
            else int(bool(resource.get(field)))
            for _, resource in resources
        )

        print(f"{field}: {total}")

    # Coding systems
    coding_systems = Counter()
    coding_details = Counter()

    for _, resource in resources:
        for type_item in resource.get("type", []):
            for coding in type_item.get("coding", []):
                system = coding.get("system", "Missing system")
                code = coding.get("code", "Missing code")
                display = coding.get("display", "Missing display")

                coding_systems[system] += 1
                coding_details[(code, display)] += 1

    print("\nORGANIZATION TYPE CODING SYSTEMS")
    print("-" * 70)

    for system, count in coding_systems.items():
        print(f"{system}: {count}")

    print("\nORGANIZATION TYPE CODES")
    print("-" * 70)

    for (code, display), count in coding_details.most_common():
        print(f"{code} | {display}: {count}")

    # Identifier systems
    identifier_systems = Counter()

    for _, resource in resources:
        for identifier in resource.get("identifier", []):
            identifier_systems[
                identifier.get("system", "Missing system")
            ] += 1

    print("\nIDENTIFIER SYSTEMS")
    print("-" * 70)

    for system, count in identifier_systems.items():
        print(f"{system}: {count}")

    # Telecom systems
    telecom_systems = Counter()

    for _, resource in resources:
        for telecom in resource.get("telecom", []):
            telecom_systems[
                telecom.get("system", "Missing system")
            ] += 1

    print("\nTELECOM SYSTEMS")
    print("-" * 70)

    for system, count in telecom_systems.items():
        print(f"{system}: {count}")

    # Address profiles
    address_types = Counter()

    for _, resource in resources:
        for address in resource.get("address", []):
            address_types[
                address.get("type", "Missing type")
            ] += 1

    print("\nADDRESS TYPE DISTRIBUTION")
    print("-" * 70)

    for address_type, count in address_types.items():
        print(f"{address_type}: {count}")

    # Sample records
    print("\nSAMPLE ORGANIZATION RECORDS")
    print("=" * 70)

    for index, (source_id, resource) in enumerate(resources[:3], start=1):

        print(f"\nSAMPLE {index}")
        print("-" * 70)
        print(f"Source resource ID: {source_id}")
        print(f"Organization ID: {resource.get('id')}")

        print("\nRESOURCE FIELDS")
        print(list(resource.keys()))

        print("\nCOMPLETE RESOURCE")
        print(json.dumps(resource, indent=4))


if __name__ == "__main__":
    inspect_organizations()
