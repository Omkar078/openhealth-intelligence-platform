
from sqlalchemy import text

from ingestion.database import engine


def inspect_supply_deliveries():
    query = text("""
        SELECT
            id AS source_resource_id,
            resource
        FROM fhir_resources
        WHERE resource_type = 'SupplyDelivery'
        ORDER BY id
        LIMIT 10;
    """)

    with engine.connect() as connection:
        total_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'SupplyDelivery';
        """)).scalar_one()

        records = connection.execute(query).mappings().all()

    print("\nSUPPLY DELIVERY RESOURCE INSPECTION")
    print("=" * 65)
    print(f"Total SupplyDelivery records: {total_count}")
    print(f"Samples displayed: {len(records)}")

    for index, record in enumerate(records, start=1):
        resource = record["resource"]

        print(f"\nSAMPLE {index}")
        print("-" * 65)
        print(f"Source resource ID: {record['source_resource_id']}")
        print(f"Resource ID: {resource.get('id')}")
        print(f"Status: {resource.get('status')}")

        print("\nResource fields:")
        for field, value in resource.items():
            print(f"{field}: {value}")

        print("\n" + "-" * 65)


if __name__ == "__main__":
    inspect_supply_deliveries()
