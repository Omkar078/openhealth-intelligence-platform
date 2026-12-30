from sqlalchemy import text

from ingestion.database import engine


def inspect_medication_administrations():

    count_query = text("""
        SELECT COUNT(*)
        FROM fhir_resources
        WHERE resource_type = 'MedicationAdministration';
    """)

    sample_query = text("""
        SELECT
            resource_id,
            resource
        FROM fhir_resources
        WHERE resource_type = 'MedicationAdministration'
        ORDER BY resource_id
        LIMIT 10;
    """)

    with engine.connect() as connection:

        total = connection.execute(
            count_query
        ).scalar_one()

        records = connection.execute(
            sample_query
        ).mappings().all()

    print("\nMEDICATION ADMINISTRATION RESOURCE INSPECTION")
    print("=" * 65)
    print(f"Total MedicationAdministration records: {total}")

    for index, record in enumerate(records, start=1):

        resource = record["resource"]

        print(f"\nSAMPLE {index}")
        print("-" * 65)

        print(f"ID: {resource.get('id')}")
        print(f"Status: {resource.get('status')}")

        print(
            f"Medication Reference: "
            f"{resource.get('medicationReference')}"
        )

        print(
            f"Medication CodeableConcept: "
            f"{resource.get('medicationCodeableConcept')}"
        )

        print(f"Subject: {resource.get('subject')}")
        print(f"Context: {resource.get('context')}")
        print(f"Effective: {resource.get('effectiveDateTime')}")
        print(f"Effective Period: {resource.get('effectivePeriod')}")
        print(f"Performer: {resource.get('performer')}")
        print(f"Dosage: {resource.get('dosage')}")
        print(f"Reason Code: {resource.get('reasonCode')}")
        print(f"Device: {resource.get('device')}")
        print(f"Note: {resource.get('note')}")

        print("\nAVAILABLE FIELDS:")
        for field in resource.keys():
            print(f"- {field}")

    print("\n" + "=" * 65)
    print("MEDICATION ADMINISTRATION INSPECTION COMPLETED")


if __name__ == "__main__":
    inspect_medication_administrations()