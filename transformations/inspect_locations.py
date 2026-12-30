from sqlalchemy import text

from ingestion.database import engine


def inspect_locations():

    query = text("""
        SELECT
            id AS source_resource_id,
            resource
        FROM fhir_resources
        WHERE resource_type = 'Location'
        ORDER BY id
        LIMIT 10
    """)

    with engine.connect() as connection:
        records = connection.execute(query).fetchall()

    print("\nLOCATION RESOURCE INSPECTION")
    print("=" * 70)
    print(f"Sample records inspected: {len(records)}")

    for index, row in enumerate(records, start=1):

        resource = row.resource

        print(f"\nSAMPLE {index}")
        print("-" * 70)

        print(f"Source resource ID: {row.source_resource_id}")
        print(f"Location ID: {resource.get('id')}")
        print(f"Resource type: {resource.get('resourceType')}")

        print("\nRESOURCE KEYS")
        print(list(resource.keys()))

        print("\nFIELD VALUES")

        for field in [
            "status",
            "operationalStatus",
            "name",
            "alias",
            "description",
            "mode",
            "type",
            "physicalType",
            "position",
            "managingOrganization",
            "partOf",
            "hoursOfOperation",
            "availabilityExceptions",
            "address",
            "identifier",
            "telecom",
        ]:
            print(f"{field}: {resource.get(field)}")

        print("\nRAW RESOURCE")
        print(resource)


if __name__ == "__main__":
    inspect_locations()