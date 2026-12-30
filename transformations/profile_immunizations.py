from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def get_nested_value(resource, *keys):
    """Safely retrieve a nested value from a FHIR resource."""
    value = resource

    for key in keys:
        if not isinstance(value, dict):
            return None

        value = value.get(key)

    return value


def is_populated(value):
    """Check whether a field contains a meaningful value."""
    return value is not None and value != "" and value != []


def profile_immunizations():

    query = text("""
        SELECT resource
        FROM fhir_resources
        WHERE resource_type = 'Immunization'
        ORDER BY resource_id
    """)

    with engine.connect() as connection:
        resources = connection.execute(query).scalars().all()

    total = len(resources)

    if total == 0:
        print("No Immunization resources found.")
        return

    print("\nIMMUNIZATION RESOURCE PROFILE")
    print("=" * 60)
    print(f"Total Immunization records: {total}")

    # --------------------------------------------------
    # FIELD COMPLETENESS
    # --------------------------------------------------

    fields = {
        "immunization_id": lambda r: r.get("id"),
        "status": lambda r: r.get("status"),
        "patient_reference": lambda r: get_nested_value(
            r, "patient", "reference"
        ),
        "encounter_reference": lambda r: get_nested_value(
            r, "encounter", "reference"
        ),
        "vaccine_code_text": lambda r: get_nested_value(
            r, "vaccineCode", "text"
        ),
        "vaccine_coding": lambda r: get_nested_value(
            r, "vaccineCode", "coding"
        ),
        "occurrence": lambda r: (
            r.get("occurrenceDateTime")
            or r.get("occurrenceString")
            or r.get("occurrencePeriod")
        ),
        "primary_source": lambda r: r.get("primarySource"),
        "location_reference": lambda r: get_nested_value(
            r, "location", "reference"
        ),
        "location_display": lambda r: get_nested_value(
            r, "location", "display"
        ),
        "recorded": lambda r: r.get("recorded"),
        "manufacturer": lambda r: r.get("manufacturer"),
        "lot_number": lambda r: r.get("lotNumber"),
        "expiration_date": lambda r: r.get("expirationDate"),
        "site": lambda r: r.get("site"),
        "route": lambda r: r.get("route"),
        "dose_quantity": lambda r: r.get("doseQuantity"),
        "performer": lambda r: r.get("performer"),
        "protocol_applied": lambda r: r.get("protocolApplied"),
    }

    print("\nFIELD COMPLETENESS")
    print("-" * 60)

    for field_name, getter in fields.items():
        populated = sum(
            is_populated(getter(resource))
            for resource in resources
        )

        missing = total - populated

        print(
            f"{field_name}: "
            f"{populated} populated, {missing} missing"
        )

    # --------------------------------------------------
    # STATUS DISTRIBUTION
    # --------------------------------------------------

    print("\nIMMUNIZATION STATUS")
    print("-" * 60)

    status_counts = Counter(
        resource.get("status", "missing")
        for resource in resources
    )

    for status, count in status_counts.most_common():
        print(f"{status}: {count}")

    # --------------------------------------------------
    # VACCINE CODING
    # --------------------------------------------------

    print("\nVACCINE CODING SYSTEMS")
    print("-" * 60)

    coding_systems = Counter()
    vaccine_codes = Counter()
    vaccine_displays = Counter()
    coding_counts = Counter()

    for resource in resources:

        codings = get_nested_value(
            resource, "vaccineCode", "coding"
        ) or []

        coding_counts[len(codings)] += 1

        for coding in codings:
            coding_systems[
                coding.get("system", "missing")
            ] += 1

            vaccine_codes[
                (
                    coding.get("code", "missing"),
                    coding.get("system", "missing"),
                )
            ] += 1

            vaccine_displays[
                coding.get("display", "missing")
            ] += 1

    for system, count in coding_systems.most_common():
        print(f"{system}: {count}")

    print("\nCODINGS PER IMMUNIZATION")
    for count, records in sorted(coding_counts.items()):
        print(f"{count} coding(s): {records} records")

    print("\nTOP VACCINE CODES")

    for (code, system), count in vaccine_codes.most_common(15):
        print(
            f"Code: {code} | "
            f"System: {system} | "
            f"Records: {count}"
        )

    # --------------------------------------------------
    # OCCURRENCE DATE REPRESENTATION
    # --------------------------------------------------

    print("\nOCCURRENCE DATE REPRESENTATION")
    print("-" * 60)

    occurrence_counts = Counter()

    for resource in resources:

        if "occurrenceDateTime" in resource:
            occurrence_counts["occurrenceDateTime"] += 1

        elif "occurrenceString" in resource:
            occurrence_counts["occurrenceString"] += 1

        elif "occurrencePeriod" in resource:
            occurrence_counts["occurrencePeriod"] += 1

        else:
            occurrence_counts["missing"] += 1

    for occurrence_type, count in occurrence_counts.items():
        print(f"{occurrence_type}: {count}")

    # --------------------------------------------------
    # PRIMARY SOURCE DISTRIBUTION
    # --------------------------------------------------

    print("\nPRIMARY SOURCE DISTRIBUTION")
    print("-" * 60)

    primary_source_counts = Counter(
        str(resource.get("primarySource", "missing"))
        for resource in resources
    )

    for value, count in primary_source_counts.items():
        print(f"{value}: {count}")

    # --------------------------------------------------
    # OPTIONAL CLINICAL FIELD DISTRIBUTION
    # --------------------------------------------------

    print("\nOPTIONAL FIELD COMPLETENESS")
    print("-" * 60)

    optional_fields = [
        "recorded",
        "manufacturer",
        "lotNumber",
        "expirationDate",
        "site",
        "route",
        "doseQuantity",
        "performer",
        "protocolApplied",
    ]

    for field_name in optional_fields:

        populated = sum(
            is_populated(resource.get(field_name))
            for resource in resources
        )

        print(f"{field_name}: {populated}")

    # --------------------------------------------------
    # LOCATION REFERENCE PROFILE
    # --------------------------------------------------

    print("\nLOCATION REFERENCE DISTRIBUTION")
    print("-" * 60)

    location_types = Counter()

    for resource in resources:

        location = resource.get("location") or {}
        reference = location.get("reference")

        if not reference:
            location_types["missing"] += 1

        elif reference.startswith("Location?identifier="):
            location_types["identifier-based"] += 1

        elif reference.startswith("urn:uuid:"):
            location_types["UUID"] += 1

        elif reference.startswith("Location/"):
            location_types["relative"] += 1

        else:
            location_types["other"] += 1

    for reference_type, count in location_types.items():
        print(f"{reference_type}: {count}")

    print("\n" + "=" * 60)
    print("IMMUNIZATION PROFILING COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    profile_immunizations()