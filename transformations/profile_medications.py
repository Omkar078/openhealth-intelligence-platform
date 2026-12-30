from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def profile_medications():

    query = text("""
        SELECT resource
        FROM fhir_resources
        WHERE resource_type = 'Medication'
        ORDER BY resource_id;
    """)

    with engine.connect() as connection:
        resources = connection.execute(query).scalars().all()

    total = len(resources)

    if total == 0:
        print("No Medication resources found.")
        return

    print("\nMEDICATION RESOURCE PROFILE")
    print("=" * 60)
    print(f"Total Medication records: {total}")

    # --------------------------------------------------
    # FIELD COMPLETENESS
    # --------------------------------------------------

    fields = {
        "medication_id": lambda r: r.get("id"),
        "status": lambda r: r.get("status"),
        "code_text": lambda r: r.get("code", {}).get("text"),
        "coding": lambda r: r.get("code", {}).get("coding"),
        "form": lambda r: r.get("form"),
        "manufacturer": lambda r: r.get("manufacturer"),
        "amount": lambda r: r.get("amount"),
        "ingredient": lambda r: r.get("ingredient"),
        "batch": lambda r: r.get("batch"),
    }

    print("\nFIELD COMPLETENESS")
    print("-" * 60)

    for field_name, getter in fields.items():

        populated = sum(
            getter(resource) is not None
            and getter(resource) != ""
            and getter(resource) != []
            for resource in resources
        )

        print(
            f"{field_name}: "
            f"{populated} populated, {total - populated} missing"
        )

    # --------------------------------------------------
    # STATUS DISTRIBUTION
    # --------------------------------------------------

    print("\nMEDICATION STATUS DISTRIBUTION")
    print("-" * 60)

    status_counts = Counter(
        resource.get("status", "missing")
        for resource in resources
    )

    for status, count in status_counts.most_common():
        print(f"{status}: {count}")

    # --------------------------------------------------
    # CODING PROFILE
    # --------------------------------------------------

    coding_systems = Counter()
    coding_counts = Counter()
    medication_codes = Counter()
    medication_displays = Counter()

    for resource in resources:

        codings = resource.get("code", {}).get("coding", []) or []

        coding_counts[len(codings)] += 1

        for coding in codings:

            coding_systems[
                coding.get("system", "missing")
            ] += 1

            medication_codes[
                (
                    coding.get("code", "missing"),
                    coding.get("system", "missing"),
                )
            ] += 1

            medication_displays[
                coding.get("display", "missing")
            ] += 1

    print("\nCODING SYSTEM DISTRIBUTION")
    print("-" * 60)

    for system, count in coding_systems.most_common():
        print(f"{system}: {count}")

    print("\nCODINGS PER MEDICATION")

    for count, records in sorted(coding_counts.items()):
        print(f"{count} coding(s): {records} records")

    print("\nTOP 15 MEDICATION CODES")

    for (code, system), count in medication_codes.most_common(15):
        print(
            f"Code: {code} | "
            f"System: {system} | "
            f"Records: {count}"
        )

    # --------------------------------------------------
    # DUPLICATE CLINICAL CODES
    # --------------------------------------------------

    duplicate_codes = sum(
        1 for count in medication_codes.values()
        if count > 1
    )

    unique_codes = len(medication_codes)

    print("\nMEDICATION CODE PROFILE")
    print("-" * 60)
    print(f"Unique code-system combinations: {unique_codes}")
    print(f"Codes used by multiple resources: {duplicate_codes}")

    # --------------------------------------------------
    # OPTIONAL FIELD COMPLETENESS
    # --------------------------------------------------

    print("\nOPTIONAL FIELD COMPLETENESS")
    print("-" * 60)

    optional_fields = [
        "form",
        "manufacturer",
        "amount",
        "ingredient",
        "batch",
    ]

    for field in optional_fields:

        populated = sum(
            resource.get(field) is not None
            and resource.get(field) != {}
            and resource.get(field) != []
            for resource in resources
        )

        print(f"{field}: {populated}")

    print("\n" + "=" * 60)
    print("MEDICATION PROFILING COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    profile_medications()