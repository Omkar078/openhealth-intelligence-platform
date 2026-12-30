from sqlalchemy import text

from ingestion.database import engine


def inspect_medications():

    query = text("""
        SELECT
            id,
            resource_id,
            resource
        FROM fhir_resources
        WHERE resource_type = 'Medication'
        ORDER BY resource_id
        LIMIT 10;
    """)

    count_query = text("""
        SELECT COUNT(*)
        FROM fhir_resources
        WHERE resource_type = 'Medication';
    """)

    with engine.connect() as connection:

        total = connection.execute(
            count_query
        ).scalar_one()

        records = connection.execute(
            query
        ).mappings().all()

    print("\nMEDICATION RESOURCE INSPECTION")
    print("=" * 60)
    print(f"Total Medication resources: {total}")

    for index, record in enumerate(records, start=1):

        resource = record["resource"]

        print(f"\nMEDICATION SAMPLE {index}")
        print("-" * 60)

        print(f"Database ID: {record['id']}")
        print(f"FHIR ID: {resource.get('id')}")
        print(f"Status: {resource.get('status')}")

        print("\nCODE")
        print(f"Text: {resource.get('code', {}).get('text')}")

        codings = resource.get("code", {}).get("coding", [])

        for coding_index, coding in enumerate(codings, start=1):

            print(f"\nCoding {coding_index}")
            print(f"System: {coding.get('system')}")
            print(f"Code: {coding.get('code')}")
            print(f"Display: {coding.get('display')}")

        print("\nADDITIONAL FIELDS")

        optional_fields = [
            "form",
            "manufacturer",
            "amount",
            "ingredient",
            "batch",
            "extension",
        ]

        for field in optional_fields:
            print(f"{field}: {resource.get(field)}")

        print("\nFULL RESOURCE")
        print(resource)


if __name__ == "__main__":
    inspect_medications()