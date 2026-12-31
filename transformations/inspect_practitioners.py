
from sqlalchemy import text

from ingestion.database import engine


def inspect_practitioners():
    query = text("""
        SELECT
            id,
            resource
        FROM fhir_resources
        WHERE resource_type = 'Practitioner'
        ORDER BY id
    """)

    with engine.connect() as connection:
        records = connection.execute(query).mappings().all()

    print("\nPRACTITIONER RESOURCE INSPECTION")
    print("=" * 70)
    print(f"Total Practitioner records: {len(records)}")

    if not records:
        print("No Practitioner resources found.")
        return

    field_counts = {}
    coding_systems = {}
    identifier_systems = {}
    gender_distribution = {}
    active_distribution = {}
    qualification_count = 0
    communication_count = 0
    address_count = 0
    telecom_count = 0

    for record in records:
        resource = record["resource"]

        for key in resource:
            field_counts[key] = field_counts.get(key, 0) + 1

        gender = resource.get("gender", "MISSING")
        gender_distribution[gender] = (
            gender_distribution.get(gender, 0) + 1
        )

        active = resource.get("active", "MISSING")
        active_distribution[str(active)] = (
            active_distribution.get(str(active), 0) + 1
        )

        qualifications = resource.get("qualification", [])
        qualification_count += len(qualifications)

        communications = resource.get("communication", [])
        communication_count += len(communications)

        addresses = resource.get("address", [])
        address_count += len(addresses)

        telecoms = resource.get("telecom", [])
        telecom_count += len(telecoms)

        for identifier in resource.get("identifier", []):
            system = identifier.get("system", "MISSING")
            identifier_systems[system] = (
                identifier_systems.get(system, 0) + 1
            )

        for qualification in qualifications:
            code = qualification.get("code", {})
            for coding in code.get("coding", []):
                system = coding.get("system", "MISSING")
                coding_systems[system] = (
                    coding_systems.get(system, 0) + 1
                )

    print("\nFIELD COMPLETENESS")
    print("-" * 70)

    for field, count in sorted(field_counts.items()):
        print(
            f"{field}: {count} populated, "
            f"{len(records) - count} missing"
        )

    print("\nGENDER DISTRIBUTION")
    print("-" * 70)
    for value, count in sorted(gender_distribution.items()):
        print(f"{value}: {count}")

    print("\nACTIVE STATUS DISTRIBUTION")
    print("-" * 70)
    for value, count in sorted(active_distribution.items()):
        print(f"{value}: {count}")

    print("\nIDENTIFIER SYSTEM DISTRIBUTION")
    print("-" * 70)
    for system, count in sorted(identifier_systems.items()):
        print(f"{system}: {count}")

    print("\nQUALIFICATION CODING SYSTEMS")
    print("-" * 70)
    for system, count in sorted(coding_systems.items()):
        print(f"{system}: {count}")

    print("\nNESTED RESOURCE COUNTS")
    print("-" * 70)
    print(f"Total qualifications: {qualification_count}")
    print(f"Total communication entries: {communication_count}")
    print(f"Total address entries: {address_count}")
    print(f"Total telecom entries: {telecom_count}")

    print("\nSAMPLE PRACTITIONER RECORDS")
    print("=" * 70)

    for index, record in enumerate(records[:5], start=1):
        resource = record["resource"]

        print(f"\nSAMPLE {index}")
        print("-" * 70)
        print(f"Source resource ID: {record['id']}")
        print(f"Practitioner ID: {resource.get('id')}")
        print(f"Resource type: {resource.get('resourceType')}")
        print(f"Fields: {list(resource.keys())}")
        print(f"Name: {resource.get('name')}")
        print(f"Gender: {resource.get('gender')}")
        print(f"Identifiers: {resource.get('identifier')}")
        print(f"Qualifications: {resource.get('qualification')}")
        print(f"Communication: {resource.get('communication')}")

    print("\nINSPECTION COMPLETE")


if __name__ == "__main__":
    inspect_practitioners()
