
from sqlalchemy import text

from ingestion.database import engine


def inspect_devices():
    query = text("""
        SELECT
            id AS source_resource_id,
            resource
        FROM fhir_resources
        WHERE resource_type = 'Device'
        ORDER BY id
        LIMIT 10;
    """)

    count_query = text("""
        SELECT COUNT(*)
        FROM fhir_resources
        WHERE resource_type = 'Device';
    """)

    with engine.connect() as connection:
        total = connection.execute(count_query).scalar_one()
        records = connection.execute(query).mappings().all()

    print("\nDEVICE RESOURCE INSPECTION")
    print("=" * 65)
    print(f"Total Device records: {total}")

    for index, record in enumerate(records, start=1):
        resource = record["resource"]

        print(f"\nSAMPLE {index}")
        print("-" * 65)
        print(f"Source resource ID: {record['source_resource_id']}")
        print(f"Device ID: {resource.get('id')}")
        print(f"Resource type: {resource.get('resourceType')}")

        print("\nRESOURCE KEYS")
        print(list(resource.keys()))

        print("\nDEVICE DETAILS")
        print(f"Status: {resource.get('status')}")
        print(f"Distinct Identifier: {resource.get('distinctIdentifier')}")
        print(f"Manufacturer: {resource.get('manufacturer')}")
        print(f"Manufacture Date: {resource.get('manufactureDate')}")
        print(f"Expiration Date: {resource.get('expirationDate')}")
        print(f"Lot Number: {resource.get('lotNumber')}")
        print(f"Serial Number: {resource.get('serialNumber')}")
        print(f"Model Number: {resource.get('modelNumber')}")
        print(f"Type: {resource.get('type')}")
        print(f"Patient: {resource.get('patient')}")
        print(f"Owner: {resource.get('owner')}")
        print(f"Location: {resource.get('location')}")
        print(f"Device Name: {resource.get('deviceName')}")
        print(f"Version: {resource.get('version')}")


if __name__ == "__main__":
    inspect_devices()

