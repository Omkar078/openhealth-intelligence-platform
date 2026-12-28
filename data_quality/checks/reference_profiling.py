
from collections import Counter, defaultdict

from sqlalchemy import text

from ingestion.database import engine


def extract_references(data):
    """Recursively extract FHIR reference values from JSON."""

    references = []

    if isinstance(data, dict):
        for key, value in data.items():
            if key == "reference" and isinstance(value, str):
                references.append(value)
            else:
                references.extend(extract_references(value))

    elif isinstance(data, list):
        for item in data:
            references.extend(extract_references(item))

    return references


def classify_reference(reference):
    if reference.startswith("urn:uuid:"):
        return "UUID reference"

    if "?identifier=" in reference:
        return "Identifier-based reference"

    if "/" in reference:
        return "Relative or absolute reference"

    return "Other reference"


def profile_fhir_references():
    query = text("""
        SELECT resource_type, resource
        FROM fhir_resources
        ORDER BY id;
    """)

    reference_counts = Counter()
    resource_counts = Counter()
    reference_examples = defaultdict(list)

    total_resources = 0
    total_references = 0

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

                references = extract_references(row.resource)

                for reference in references:
                    reference_type = classify_reference(reference)

                    reference_counts[reference_type] += 1
                    resource_counts[row.resource_type] += 1
                    total_references += 1

                    if len(reference_examples[reference_type]) < 5:
                        reference_examples[reference_type].append(
                            reference
                        )

    print("\nFHIR REFERENCE PROFILING")
    print("------------------------")
    print(f"Resources scanned: {total_resources:,}")
    print(f"Total references: {total_references:,}")

    print("\nReference format distribution:")

    for reference_type, count in reference_counts.most_common():
        print(f"{reference_type:<35} {count:>10,}")

    print("\nREFERENCE EXAMPLES")
    print("------------------")

    for reference_type, examples in reference_examples.items():
        print(f"\n{reference_type}")

        for example in examples:
            print(f"  {example}")

    return {
        "total_resources_scanned": total_resources,
        "total_references": total_references,
        "reference_distribution": dict(reference_counts),
    }


if __name__ == "__main__":
    profile_fhir_references()
