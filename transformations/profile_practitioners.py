
from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def profile_practitioners():
    query = text("""
        SELECT resource
        FROM fhir_resources
        WHERE resource_type = 'Practitioner'
        ORDER BY id
    """)

    with engine.connect() as connection:
        records = connection.execute(query).scalars().all()

    print("\nPRACTITIONER RESOURCE PROFILE")
    print("=" * 70)
    print(f"Total Practitioner records: {len(records)}")

    name_fields = Counter()
    address_fields = Counter()
    telecom_fields = Counter()
    extension_fields = Counter()
    name_prefixes = Counter()
    address_types = Counter()
    telecom_systems = Counter()
    telecom_uses = Counter()
    identifier_values = []
    identifier_systems = Counter()
    extension_urls = Counter()

    for resource in records:
        for name in resource.get("name", []):
            name_fields.update(name.keys())
            for prefix in name.get("prefix", []):
                name_prefixes[prefix] += 1

        for address in resource.get("address", []):
            address_fields.update(address.keys())
            address_types[address.get("type", "MISSING")] += 1

        for telecom in resource.get("telecom", []):
            telecom_fields.update(telecom.keys())
            telecom_systems[telecom.get("system", "MISSING")] += 1
            telecom_uses[telecom.get("use", "MISSING")] += 1

        for identifier in resource.get("identifier", []):
            identifier_systems[identifier.get("system", "MISSING")] += 1
            identifier_values.append(
                (
                    identifier.get("system"),
                    identifier.get("value"),
                )
            )

        for extension in resource.get("extension", []):
            extension_fields.update(extension.keys())
            extension_urls[extension.get("url", "MISSING")] += 1

    print("\nNAME FIELD PROFILE")
    print("-" * 70)
    print(f"Name fields: {dict(name_fields)}")
    print(f"Name prefixes: {dict(name_prefixes)}")

    print("\nADDRESS FIELD PROFILE")
    print("-" * 70)
    print(f"Address fields: {dict(address_fields)}")
    print(f"Address types: {dict(address_types)}")

    print("\nTELECOM FIELD PROFILE")
    print("-" * 70)
    print(f"Telecom fields: {dict(telecom_fields)}")
    print(f"Telecom systems: {dict(telecom_systems)}")
    print(f"Telecom uses: {dict(telecom_uses)}")

    print("\nIDENTIFIER PROFILE")
    print("-" * 70)
    print(f"Identifier systems: {dict(identifier_systems)}")
    print(f"Total identifier values: {len(identifier_values)}")
    print(f"Unique identifier values: {len(set(identifier_values))}")
    print(
        f"Duplicate identifier values: "
        f"{len(identifier_values) - len(set(identifier_values))}"
    )

    print("\nEXTENSION PROFILE")
    print("-" * 70)
    print(f"Extension fields: {dict(extension_fields)}")
    print(f"Extension URLs: {dict(extension_urls)}")

    print("\nSAMPLE NESTED RECORDS")
    print("=" * 70)

    for index, resource in enumerate(records[:5], start=1):
        print(f"\nSAMPLE {index}")
        print("-" * 70)
        print(f"Name: {resource.get('name')}")
        print(f"Address: {resource.get('address')}")
        print(f"Telecom: {resource.get('telecom')}")
        print(f"Extension: {resource.get('extension')}")
        print(f"Identifier: {resource.get('identifier')}")

    print("\nPRACTITIONER PROFILING COMPLETE")


if __name__ == "__main__":
    profile_practitioners()
