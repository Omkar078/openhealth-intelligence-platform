
import json
from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def profile_practitioner_roles():
    with engine.connect() as connection:
        rows = connection.execute(text("""
            SELECT id, resource
            FROM fhir_resources
            WHERE resource_type = 'PractitionerRole'
            ORDER BY id
        """)).fetchall()

    total = len(rows)

    field_counts = Counter()
    nested_counts = Counter()

    coding_systems = Counter()
    role_codes = Counter()
    specialty_codes = Counter()

    reference_systems = Counter()
    telecom_systems = Counter()
    telecom_uses = Counter()
    telecom_extension_urls = Counter()

    reference_fields = {
        "practitioner": Counter(),
        "organization": Counter(),
        "location": Counter(),
    }

    records_with_multiple_locations = 0
    records_with_multiple_telecom = 0

    for row in rows:
        resource = row.resource

        if isinstance(resource, str):
            resource = json.loads(resource)

        for field in resource:
            field_counts[field] += 1

        for field in ["code", "specialty", "location", "telecom"]:
            values = resource.get(field, [])
            if isinstance(values, list):
                nested_counts[field] += len(values)

        if len(resource.get("location", [])) > 1:
            records_with_multiple_locations += 1

        if len(resource.get("telecom", [])) > 1:
            records_with_multiple_telecom += 1

        # Role and specialty codings
        for field in ["code", "specialty"]:
            for item in resource.get(field, []):
                for coding in item.get("coding", []):
                    system = coding.get("system")
                    code = coding.get("code")
                    display = coding.get("display")

                    if system:
                        coding_systems[system] += 1

                    if field == "code" and code:
                        role_codes[(code, display)] += 1

                    if field == "specialty" and code:
                        specialty_codes[(code, display)] += 1

        # Identifier-based references
        for field in ["practitioner", "organization"]:
            reference = resource.get(field, {})
            identifier = reference.get("identifier", {})

            if identifier:
                reference_fields[field][
                    (
                        identifier.get("system"),
                        identifier.get("value"),
                    )
                ] += 1

                if identifier.get("system"):
                    reference_systems[identifier["system"]] += 1

        # Location references
        for location in resource.get("location", []):
            identifier = location.get("identifier", {})

            if identifier:
                reference_fields["location"][
                    (
                        identifier.get("system"),
                        identifier.get("value"),
                    )
                ] += 1

                if identifier.get("system"):
                    reference_systems[identifier["system"]] += 1

        # Telecom profiling
        for telecom in resource.get("telecom", []):
            if telecom.get("system"):
                telecom_systems[telecom["system"]] += 1

            if telecom.get("use"):
                telecom_uses[telecom["use"]] += 1

            for extension in telecom.get("extension", []):
                if extension.get("url"):
                    telecom_extension_urls[extension["url"]] += 1

    print("\nPRACTITIONER ROLE DATA PROFILE")
    print("=" * 70)
    print(f"Total PractitionerRole records: {total}")

    print("\nFIELD COMPLETENESS")
    print("-" * 70)

    for field in sorted(field_counts):
        count = field_counts[field]
        print(
            f"{field}: {count} populated, "
            f"{total - count} missing"
        )

    print("\nNESTED RECORD COUNTS")
    print("-" * 70)

    for field, count in nested_counts.items():
        print(f"{field}: {count}")

    print("\nCODING SYSTEM DISTRIBUTION")
    print("-" * 70)

    for system, count in coding_systems.most_common():
        print(f"{system}: {count}")

    print("\nROLE CODE DISTRIBUTION")
    print("-" * 70)

    for (code, display), count in role_codes.most_common():
        print(f"{code} | {display}: {count}")

    print("\nSPECIALTY CODE DISTRIBUTION")
    print("-" * 70)

    for (code, display), count in specialty_codes.most_common():
        print(f"{code} | {display}: {count}")

    print("\nREFERENCE SYSTEM DISTRIBUTION")
    print("-" * 70)

    for system, count in reference_systems.most_common():
        print(f"{system}: {count}")

    print("\nREFERENCE DETAILS")
    print("-" * 70)

    for field, references in reference_fields.items():
        unique_values = len(references)
        total_references = sum(references.values())

        print(
            f"{field}: {total_references} references, "
            f"{unique_values} unique identifier combinations"
        )

    print("\nTELECOM SYSTEM DISTRIBUTION")
    print("-" * 70)

    for system, count in telecom_systems.most_common():
        print(f"{system}: {count}")

    print("\nTELECOM USE DISTRIBUTION")
    print("-" * 70)

    for use, count in telecom_uses.most_common():
        print(f"{use}: {count}")

    print("\nTELECOM EXTENSION DISTRIBUTION")
    print("-" * 70)

    for url, count in telecom_extension_urls.most_common():
        print(f"{url}: {count}")

    print("\nMULTIPLE ENTRY PROFILE")
    print("-" * 70)
    print(
        f"Records with multiple locations: "
        f"{records_with_multiple_locations}"
    )
    print(
        f"Records with multiple telecom entries: "
        f"{records_with_multiple_telecom}"
    )


if __name__ == "__main__":
    profile_practitioner_roles()
