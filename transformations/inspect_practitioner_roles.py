
import json

from sqlalchemy import text

from ingestion.database import engine


def inspect_practitioner_roles():
    with engine.connect() as connection:
        total = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'PractitionerRole'
        """)).scalar_one()

        print("\nPRACTITIONER ROLE RESOURCE INSPECTION")
        print("=" * 70)
        print(f"Total PractitionerRole records: {total}")

        if total == 0:
            print("No PractitionerRole records found.")
            return

        resources = connection.execute(text("""
            SELECT resource
            FROM fhir_resources
            WHERE resource_type = 'PractitionerRole'
            ORDER BY id
            LIMIT 10
        """)).scalars().all()

        field_counts = {}
        nested_counts = {
            "identifier": 0,
            "code": 0,
            "specialty": 0,
            "location": 0,
            "healthcareService": 0,
            "telecom": 0,
            "extension": 0,
            "availableTime": 0,
            "notAvailable": 0,
        }

        for resource in resources:
            if isinstance(resource, str):
                resource = json.loads(resource)

            for field in resource:
                field_counts[field] = field_counts.get(field, 0) + 1

            for field in nested_counts:
                value = resource.get(field, [])

                if isinstance(value, list):
                    nested_counts[field] += len(value)

        print("\nFIELD COMPLETENESS")
        print("-" * 70)

        for field, count in sorted(field_counts.items()):
            print(f"{field}: present in {count} of 10 inspected records")

        print("\nNESTED ARRAY COUNTS IN SAMPLE")
        print("-" * 70)

        for field, count in nested_counts.items():
            print(f"{field}: {count}")

        print("\nSAMPLE PRACTITIONER ROLE")
        print("-" * 70)

        sample = resources[0]

        if isinstance(sample, str):
            sample = json.loads(sample)

        print(json.dumps(sample, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    inspect_practitioner_roles()
