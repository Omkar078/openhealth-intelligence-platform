
from collections import Counter
from sqlalchemy import text

from ingestion.database import engine


def profile_medication_administrations():
    query = text("""
        SELECT resource
        FROM fhir_resources
        WHERE resource_type = 'MedicationAdministration'
    """)

    with engine.connect() as connection:
        resources = [
            row.resource
            for row in connection.execute(query)
        ]

    print("\nMEDICATION ADMINISTRATION PROFILE")
    print("=" * 65)
    print(f"Total MedicationAdministration records: {len(resources)}")

    fields = [
        "id",
        "status",
        "subject",
        "context",
        "encounter",
        "effectiveDateTime",
        "effectivePeriod",
        "medicationCodeableConcept",
        "medicationReference",
        "reasonReference",
        "reasonCode",
        "performer",
        "dosage",
        "device",
        "note",
    ]

    print("\nFIELD COMPLETENESS")
    print("-" * 65)

    for field in fields:
        populated = sum(
            1 for resource in resources
            if resource.get(field) not in (None, "", [], {})
        )
        missing = len(resources) - populated

        print(
            f"{field}: {populated} populated, "
            f"{missing} missing"
        )

    print("\nSTATUS DISTRIBUTION")
    print("-" * 65)
    for status, count in Counter(
        resource.get("status", "MISSING")
        for resource in resources
    ).items():
        print(f"{status}: {count}")

    print("\nREFERENCE PROFILE")
    print("-" * 65)

    reference_fields = [
        ("subject", "patient"),
        ("context", "context"),
        ("encounter", "encounter"),
        ("medicationReference", "medication"),
    ]

    for field, label in reference_fields:
        references = [
            resource.get(field, {}).get("reference")
            for resource in resources
            if isinstance(resource.get(field), dict)
        ]

        references = [ref for ref in references if ref]

        print(f"{label} references: {len(references)}")

        if references:
            print("  Sample:", references[0])

    print("\nEFFECTIVE DATE PROFILE")
    print("-" * 65)

    effective_types = Counter()

    for resource in resources:
        if resource.get("effectiveDateTime"):
            effective_types["effectiveDateTime"] += 1
        elif resource.get("effectivePeriod"):
            effective_types["effectivePeriod"] += 1
        else:
            effective_types["missing"] += 1

    for field, count in effective_types.items():
        print(f"{field}: {count}")

    print("\nMEDICATION CODING PROFILE")
    print("-" * 65)

    coding_counts = Counter()
    coding_systems = Counter()
    coding_codes = Counter()
    missing_medication_text = 0
    missing_codings = 0

    for resource in resources:
        medication = resource.get("medicationCodeableConcept") or {}

        if not medication.get("text"):
            missing_medication_text += 1

        codings = medication.get("coding", [])

        if not codings:
            missing_codings += 1

        coding_counts[len(codings)] += 1

        for coding in codings:
            coding_systems[coding.get("system", "MISSING")] += 1
            coding_codes[
                (
                    coding.get("system", "MISSING"),
                    coding.get("code", "MISSING"),
                )
            ] += 1

    print("Coding count per record:")
    for count, records in sorted(coding_counts.items()):
        print(f"  {count} coding(s): {records} records")

    print("\nCoding systems:")
    for system, count in coding_systems.items():
        print(f"  {system}: {count}")

    print(f"\nMissing medication text: {missing_medication_text}")
    print(f"Missing codings: {missing_codings}")
    print(f"Unique system/code combinations: {len(coding_codes)}")

    print("\nTOP MEDICATION CODES")
    print("-" * 65)

    for (system, code), count in coding_codes.most_common(10):
        print(f"{system} | {code}: {count}")

    print("\nADDITIONAL RESOURCE FIELDS")
    print("-" * 65)

    all_keys = Counter(
        key
        for resource in resources
        for key in resource.keys()
    )

    for field, count in sorted(all_keys.items()):
        print(f"{field}: {count}")

    print("\nPROFILE COMPLETED")


if __name__ == "__main__":
    profile_medication_administrations()
