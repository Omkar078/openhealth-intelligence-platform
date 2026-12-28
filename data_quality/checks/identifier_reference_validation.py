
from collections import defaultdict
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import text

from ingestion.database import engine


RESOURCE_QUERY = text("""
    SELECT id, resource_type, resource
    FROM fhir_resources
    ORDER BY id;
""")

IDENTIFIER_QUERY = text("""
    SELECT
        resource_type,
        identifier.value->>'system' AS system,
        identifier.value->>'value' AS value
    FROM fhir_resources AS source
    CROSS JOIN LATERAL
        jsonb_path_query(
            source.resource,
            '$.**.identifier[*]'
        ) AS identifier(value)
    WHERE identifier.value->>'system' IS NOT NULL
      AND identifier.value->>'value' IS NOT NULL;
""")


def extract_identifier_references(data):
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


def parse_identifier_reference(reference):
    try:
        parsed = urlsplit(reference)
        resource_type = parsed.path.rstrip("/").split("/")[-1]

        parameters = parse_qs(
            parsed.query,
            keep_blank_values=True
        )

        identifier_values = parameters.get("identifier", [])

        if not resource_type or len(identifier_values) != 1:
            return None

        identifier = identifier_values[0]

        if "|" not in identifier:
            return None

        system, value = identifier.split("|", 1)

        if not system or not value:
            return None

        return resource_type, system, value

    except (ValueError, AttributeError):
        return None


def validate_identifier_references():

    print("\nBuilding identifier index...")

    identifier_index = defaultdict(int)

    with engine.connect() as connection:
        result = connection.execution_options(
            stream_results=True
        ).execute(IDENTIFIER_QUERY)

        while True:
            rows = result.fetchmany(5000)

            if not rows:
                break

            for row in rows:
                key = (
                    row.resource_type,
                    row.system,
                    row.value
                )

                identifier_index[key] += 1

    print(f"Unique identifier keys: {len(identifier_index):,}")

    total_references = 0
    resolved_references = 0
    unresolved_references = 0
    malformed_references = 0

    unresolved_examples = []

    print("\nValidating identifier-based references...")

    with engine.connect() as connection:
        result = connection.execution_options(
            stream_results=True
        ).execute(RESOURCE_QUERY)

        while True:
            rows = result.fetchmany(1000)

            if not rows:
                break

            for row in rows:
                references = extract_identifier_references(
                    row.resource
                )

                for reference in references:
                    total_references += 1

                    parsed = parse_identifier_reference(
                        reference
                    )

                    if parsed is None:
                        malformed_references += 1
                        continue

                    if parsed in identifier_index:
                        resolved_references += 1
                    else:
                        unresolved_references += 1

                        if len(unresolved_examples) < 20:
                            unresolved_examples.append({
                                "resource_type": parsed[0],
                                "system": parsed[1],
                                "value": parsed[2]
                            })

    status = (
        "PASS"
        if unresolved_references == 0
        and malformed_references == 0
        else "FAIL"
    )

    print("\nIDENTIFIER REFERENCE VALIDATION")
    print("--------------------------------")
    print(f"Total identifier references: {total_references:,}")
    print(f"Resolved references:         {resolved_references:,}")
    print(f"Unresolved references:       {unresolved_references:,}")
    print(f"Malformed references:        {malformed_references:,}")
    print(f"Status: {status}")

    if unresolved_examples:
        print("\nUNRESOLVED REFERENCE EXAMPLES")
        print("-----------------------------")

        for example in unresolved_examples:
            print(example)

    return {
        "name": "Identifier Reference Validation",
        "status": status,
        "total_references": total_references,
        "resolved_references": resolved_references,
        "unresolved_references": unresolved_references,
        "malformed_references": malformed_references
    }


if __name__ == "__main__":
    validate_identifier_references()
