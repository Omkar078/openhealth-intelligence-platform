
from collections import Counter
from sqlalchemy import text

from ingestion.database import engine


def profile_allergy_intolerances():

    query = text("""
        SELECT resource
        FROM fhir_resources
        WHERE resource_type = 'AllergyIntolerance'
    """)

    with engine.connect() as connection:
        records = connection.execute(query).fetchall()

    total = len(records)

    field_counts = Counter()
    category_counts = Counter()
    criticality_counts = Counter()
    clinical_status_counts = Counter()
    verification_status_counts = Counter()
    allergy_type_counts = Counter()
    coding_system_counts = Counter()
    reaction_counts = Counter()
    reaction_severity_counts = Counter()
    manifestation_counts = Counter()

    for record in records:
        resource = record.resource

        # Field completeness
        fields = {
            "allergy_id": resource.get("id"),
            "patient": resource.get("patient", {}).get("reference"),
            "encounter": resource.get("encounter", {}).get("reference"),
            "code_text": resource.get("code", {}).get("text"),
            "recorded_date": resource.get("recordedDate"),
            "onset_date": (
                resource.get("onsetDateTime")
                or resource.get("onsetPeriod")
                or resource.get("onsetAge")
                or resource.get("onsetRange")
            ),
        }

        for field, value in fields.items():
            if value:
                field_counts[field] += 1

        # Clinical status
        for coding in resource.get("clinicalStatus", {}).get("coding", []):
            if coding.get("code"):
                clinical_status_counts[coding["code"]] += 1

        # Verification status
        for coding in resource.get("verificationStatus", {}).get("coding", []):
            if coding.get("code"):
                verification_status_counts[coding["code"]] += 1

        # Allergy type
        allergy_type_counts[resource.get("type", "missing")] += 1

        # Category
        for category in resource.get("category", []):
            category_counts[category] += 1

        # Criticality
        criticality_counts[resource.get("criticality", "missing")] += 1

        # Allergen coding systems
        for coding in resource.get("code", {}).get("coding", []):
            if coding.get("system"):
                coding_system_counts[coding["system"]] += 1

        # Reactions and manifestations
        reactions = resource.get("reaction", [])
        reaction_counts[len(reactions)] += 1

        for reaction in reactions:
            if reaction.get("severity"):
                reaction_severity_counts[reaction["severity"]] += 1

            for manifestation in reaction.get("manifestation", []):
                for coding in manifestation.get("coding", []):
                    display = coding.get("display")

                    if display:
                        manifestation_counts[display] += 1

    print("\nALLERGY INTOLERANCE DATA PROFILE")
    print("=" * 55)

    print(f"Total AllergyIntolerance records: {total}")

    print("\nFIELD COMPLETENESS")
    print("-" * 55)

    for field, count in field_counts.items():
        missing = total - count
        percentage = (count / total * 100) if total else 0

        print(
            f"{field}: {count} populated, "
            f"{missing} missing ({percentage:.2f}% populated)"
        )

    print("\nCLINICAL STATUS DISTRIBUTION")
    print("-" * 55)
    for value, count in clinical_status_counts.most_common():
        print(f"{value}: {count}")

    print("\nVERIFICATION STATUS DISTRIBUTION")
    print("-" * 55)
    for value, count in verification_status_counts.most_common():
        print(f"{value}: {count}")

    print("\nALLERGY TYPE DISTRIBUTION")
    print("-" * 55)
    for value, count in allergy_type_counts.most_common():
        print(f"{value}: {count}")

    print("\nCATEGORY DISTRIBUTION")
    print("-" * 55)
    for value, count in category_counts.most_common():
        print(f"{value}: {count}")

    print("\nCRITICALITY DISTRIBUTION")
    print("-" * 55)
    for value, count in criticality_counts.most_common():
        print(f"{value}: {count}")

    print("\nALLERGEN CODING SYSTEM DISTRIBUTION")
    print("-" * 55)
    for value, count in coding_system_counts.most_common():
        print(f"{value}: {count}")

    print("\nREACTION COUNT DISTRIBUTION")
    print("-" * 55)
    for value, count in sorted(reaction_counts.items()):
        print(f"{value} reactions: {count} records")

    print("\nREACTION SEVERITY DISTRIBUTION")
    print("-" * 55)
    for value, count in reaction_severity_counts.most_common():
        print(f"{value}: {count}")

    print("\nCOMMON REACTION MANIFESTATIONS")
    print("-" * 55)
    for value, count in manifestation_counts.most_common(15):
        print(f"{value}: {count}")

    print("\nPROFILE COMPLETED")
    print("=" * 55)


if __name__ == "__main__":
    profile_allergy_intolerances()
