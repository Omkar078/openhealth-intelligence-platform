
from sqlalchemy import text

from ingestion.database import engine


def inspect_immunizations():

    print("\nIMMUNIZATION RESOURCE INSPECTION")
    print("=" * 65)

    with engine.connect() as connection:

        total = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Immunization';
        """)).scalar_one()

        print(f"\nTotal Immunization resources: {total}")

        samples = connection.execute(text("""
            SELECT
                id,
                full_url,
                resource
            FROM fhir_resources
            WHERE resource_type = 'Immunization'
            ORDER BY id
            LIMIT 10;
        """)).mappings().all()

        for index, record in enumerate(samples, start=1):

            resource = record["resource"]

            print(f"\nSAMPLE {index}")
            print("-" * 65)

            print(f"Database ID: {record['id']}")
            print(f"FHIR ID: {resource.get('id')}")
            print(f"Status: {resource.get('status')}")
            print(f"Vaccine code: {resource.get('vaccineCode')}")
            print(f"Patient: {resource.get('patient')}")
            print(f"Encounter: {resource.get('encounter')}")
            print(f"Occurrence: {resource.get('occurrenceDateTime')}")
            print(f"Recorded: {resource.get('recorded')}")
            print(f"Primary source: {resource.get('primarySource')}")
            print(f"Report origin: {resource.get('reportOrigin')}")
            print(f"Manufacturer: {resource.get('manufacturer')}")
            print(f"Lot number: {resource.get('lotNumber')}")
            print(f"Expiration date: {resource.get('expirationDate')}")
            print(f"Site: {resource.get('site')}")
            print(f"Route: {resource.get('route')}")
            print(f"Dose quantity: {resource.get('doseQuantity')}")
            print(f"Performer: {resource.get('performer')}")
            print(f"Location: {resource.get('location')}")
            print(f"Protocol applied: {resource.get('protocolApplied')}")

            print("\nComplete FHIR resource:")
            print(resource)

    print("\nINSPECTION COMPLETED")


if __name__ == "__main__":
    inspect_immunizations()
