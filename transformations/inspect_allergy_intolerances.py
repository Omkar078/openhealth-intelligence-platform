
from sqlalchemy import text

from ingestion.database import engine


def inspect_allergy_intolerances():

    query = text("""
        SELECT
            resource
        FROM fhir_resources
        WHERE resource_type = 'AllergyIntolerance'
        ORDER BY id
        LIMIT 10
    """)

    with engine.connect() as connection:
        records = connection.execute(query).fetchall()

    print("\nALLERGY INTOLERANCE RESOURCE INSPECTION")
    print("---------------------------------------")
    print(f"Sample records inspected: {len(records)}")

    for index, record in enumerate(records, start=1):
        resource = record.resource

        print(f"\nRECORD {index}")
        print("-" * 40)

        print(f"ID: {resource.get('id')}")
        print(f"Clinical Status: {resource.get('clinicalStatus')}")
        print(f"Verification Status: {resource.get('verificationStatus')}")
        print(f"Type: {resource.get('type')}")
        print(f"Category: {resource.get('category')}")
        print(f"Criticality: {resource.get('criticality')}")
        print(f"Code: {resource.get('code')}")
        print(f"Patient: {resource.get('patient')}")
        print(f"Encounter: {resource.get('encounter')}")
        print(f"Onset: {resource.get('onsetDateTime')}")
        print(f"Recorded Date: {resource.get('recordedDate')}")
        print(f"Reaction: {resource.get('reaction')}")


if __name__ == "__main__":
    inspect_allergy_intolerances()
