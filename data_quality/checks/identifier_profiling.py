
from collections import Counter, defaultdict

from sqlalchemy import text

from ingestion.database import engine


def extract_identifier_objects(data):
    """Find FHIR Identifier objects recursively."""

    identifiers = []

    if isinstance(data, dict):
        for key, value in data.items():

            if key == "identifier":
                if isinstance(value, dict):
                    identifiers.append(value)

                elif isinstance(value, list):
                    identifiers.extend(
                        item for item in value
                        if isinstance(item, dict)
                    )

            else:
                identifiers.extend(
                    extract_identifier_objects(value)
                )

    elif isinstance(data, list):
        for item in data:
            identifiers.extend(
                extract_identifier_objects(item)
            )

    return identifiers


def extract_identifier_references(data):
    """Find identifier-based references recursively."""

    references = []

    if isinstance(data, dict):
        for key, value in data.items():

            if key == "reference" and isinstance(value, str):
                if "?identifier=" in value:
                    references.append(value)

            else:
                references.extend(
                    extract_identifier_references(value)
                )

    elif isinstance(data, list):
        for item in data:
            references.extend(
                extract_identifier_references(item)
            )

    return references


def profile_identifiers():

    query = text("""
        SELECT resource_type, resource
        FROM fhir_resources
        ORDER BY id;
    """)

    identifier_counts = Counter()
    system_counts = Counter()
    reference_counts = Counter()

    identifier_examples = defaultdict(list)
    reference_examples = []

    total_resources = 0
    total_identifiers = 0
    total_identifier_references = 0

    with engine.connect() as connection:

        result = connection.execution_options(
            stream_results=True
        ).execute(query)

        while True:

            rows = result.fetchmany(1000)

            if not rows:
                break

            for row in rows:

                total_resources += 1

                identifiers = extract_identifier_objects(
                    row.resource
                )

                for identifier in identifiers:

                    system = identifier.get("system")
                    value = identifier.get("value")

                    identifier_counts[row.resource_type] += 1
                    total_identifiers += 1

                    if system:
                        system_counts[system] += 1

                    if len(identifier_examples[row.resource_type]) < 3:
                        identifier_examples[row.resource_type].append({
                            "system": system,
                            "value": value
                        })

                references = extract_identifier_references(
                    row.resource
                )

                for reference in references:

                    total_identifier_references += 1

                    reference_counts[row.resource_type] += 1

                    if len(reference_examples) < 15:
                        reference_examples.append(reference)

    print("\nFHIR IDENTIFIER PROFILING")
    print("-------------------------")
    print(f"Resources scanned: {total_resources:,}")
    print(f"Identifier objects: {total_identifiers:,}")
    print(
        f"Identifier-based references: "
        f"{total_identifier_references:,}"
    )

    print("\nIDENTIFIERS BY RESOURCE TYPE")
    print("----------------------------")

    for resource_type, count in identifier_counts.most_common():
        print(f"{resource_type:<30} {count:>10,}")

    print("\nTOP IDENTIFIER SYSTEMS")
    print("----------------------")

    for system, count in system_counts.most_common(15):
        print(f"{system:<65} {count:>10,}")

    print("\nIDENTIFIER EXAMPLES")
    print("-------------------")

    for resource_type, examples in identifier_examples.items():

        print(f"\n{resource_type}")

        for example in examples:
            print(f"  {example}")

    print("\nIDENTIFIER-BASED REFERENCE EXAMPLES")
    print("----------------------------------")

    for reference in reference_examples:
        print(f"  {reference}")

    return {
        "resources_scanned": total_resources,
        "total_identifiers": total_identifiers,
        "identifier_references": total_identifier_references,
        "identifier_counts": dict(identifier_counts),
        "system_counts": dict(system_counts)
    }


if __name__ == "__main__":
    profile_identifiers()
