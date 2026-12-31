
import json
from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def print_section(title):
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def print_json(label, data, max_length=8000):
    print(f"\n{label}")

    output = json.dumps(data, indent=2, default=str)

    if len(output) > max_length:
        output = output[:max_length] + "\n... OUTPUT TRUNCATED ..."

    print(output)


def summarize_fields(records, label):
    field_counts = Counter()

    for record in records:
        if isinstance(record, dict):
            for field in record:
                field_counts[field] += 1

    print(f"\n{label} FIELD DISTRIBUTION")

    for field, count in field_counts.most_common():
        print(f"{field:<35} {count:>10,}")


def summarize_codings(records, label):
    codings = Counter()

    for record in records:

        if not isinstance(record, dict):
            continue

        for coding in record.get("coding", []):

            codings[
                (
                    coding.get("system"),
                    coding.get("code"),
                    coding.get("display"),
                )
            ] += 1

    print(f"\n{label} CODING DISTRIBUTION")

    for coding, count in codings.most_common(30):
        print(f"{count:>8,} | {coding}")


def inspect_explanation_of_benefit_details():

    print_section("EXPLANATION OF BENEFIT NESTED STRUCTURE INSPECTION")

    with engine.connect() as connection:

        resources = connection.execute(
            text("""
                SELECT resource
                FROM fhir_resources
                WHERE resource_type = 'ExplanationOfBenefit'
                ORDER BY id
            """)
        ).scalars().all()

    print(f"\nTotal source records: {len(resources):,}")

    if not resources:
        print("No ExplanationOfBenefit records found.")
        return

    # ---------------------------------------------------------
    # 1. IDENTIFIERS
    # ---------------------------------------------------------

    print_section("1. IDENTIFIER STRUCTURE")

    identifiers = []

    for resource in resources:
        identifiers.extend(resource.get("identifier", []))

    summarize_fields(identifiers, "IDENTIFIER")

    identifier_systems = Counter(
        identifier.get("system")
        for identifier in identifiers
    )

    print("\nIdentifier systems:")

    for system, count in identifier_systems.most_common():
        print(f"{count:>8,} | {system}")

    print_json(
        "Sample identifiers:",
        identifiers[:5],
    )

    # ---------------------------------------------------------
    # 2. CARE TEAM
    # ---------------------------------------------------------

    print_section("2. CARE TEAM STRUCTURE")

    care_teams = []

    for resource in resources:
        care_teams.extend(resource.get("careTeam", []))

    summarize_fields(care_teams, "CARE TEAM")

    roles = [
        care_team.get("role", {})
        for care_team in care_teams
    ]

    summarize_codings(roles, "CARE TEAM ROLE")

    care_team_references = Counter()

    for care_team in care_teams:

        provider = care_team.get("provider", {})

        if isinstance(provider, dict):
            reference = provider.get("reference")

            if reference:
                care_team_references[reference] += 1

    print("\nCare team provider reference patterns:")

    for reference, count in care_team_references.most_common(10):
        print(f"{count:>8,} | {reference}")

    print_json(
        "Sample care team entry:",
        care_teams[0] if care_teams else {},
    )

    # ---------------------------------------------------------
    # 3. DIAGNOSES
    # ---------------------------------------------------------

    print_section("3. DIAGNOSIS STRUCTURE")

    diagnoses = []

    for resource in resources:
        diagnoses.extend(resource.get("diagnosis", []))

    summarize_fields(diagnoses, "DIAGNOSIS")

    diagnosis_types = [
        diagnosis.get("type", [])
        for diagnosis in diagnoses
    ]

    flattened_types = []

    for entry in diagnosis_types:
        if isinstance(entry, list):
            flattened_types.extend(entry)
        elif isinstance(entry, dict):
            flattened_types.append(entry)

    summarize_codings(flattened_types, "DIAGNOSIS TYPE")

    diagnosis_references = Counter()

    for diagnosis in diagnoses:

        reference = diagnosis.get("diagnosisReference", {})

        if isinstance(reference, dict):
            diagnosis_references[
                reference.get("reference")
            ] += 1

    print("\nDiagnosis reference patterns:")

    for reference, count in diagnosis_references.most_common(15):
        print(f"{count:>8,} | {reference}")

    print_json(
        "Sample diagnosis entry:",
        diagnoses[0] if diagnoses else {},
    )

    # ---------------------------------------------------------
    # 4. ITEM STRUCTURE
    # ---------------------------------------------------------

    print_section("4. ITEM STRUCTURE")

    items = []

    for resource in resources:
        items.extend(resource.get("item", []))

    print(f"\nTotal items: {len(items):,}")

    summarize_fields(items, "ITEM")

    # ---------------------------------------------------------
    # 5. ITEM CATEGORY
    # ---------------------------------------------------------

    print_section("5. ITEM CATEGORY CODINGS")

    categories = [
        item.get("category", {})
        for item in items
    ]

    summarize_codings(categories, "ITEM CATEGORY")

    print_json(
        "Sample item category:",
        categories[0] if categories else {},
    )

    # ---------------------------------------------------------
    # 6. PRODUCT OR SERVICE
    # ---------------------------------------------------------

    print_section("6. PRODUCT OR SERVICE")

    products = [
        item.get("productOrService", {})
        for item in items
    ]

    summarize_fields(products, "PRODUCT OR SERVICE")

    summarize_codings(products, "PRODUCT OR SERVICE")

    print_json(
        "Sample product or service:",
        products[0] if products else {},
    )

    # ---------------------------------------------------------
    # 7. LOCATION CODEABLE CONCEPT
    # ---------------------------------------------------------

    print_section("7. LOCATION CODINGS")

    locations = [
        item.get("locationCodeableConcept", {})
        for item in items
    ]

    summarize_codings(locations, "LOCATION")

    print_json(
        "Sample location:",
        locations[0] if locations else {},
    )

    # ---------------------------------------------------------
    # 8. ITEM ENCOUNTER REFERENCES
    # ---------------------------------------------------------

    print_section("8. ITEM ENCOUNTER REFERENCES")

    encounter_references = []

    for item in items:

        encounter_references.extend(
            item.get("encounter", [])
        )

    summarize_fields(
        encounter_references,
        "ITEM ENCOUNTER",
    )

    encounter_patterns = Counter()

    for entry in encounter_references:

        reference = entry.get("reference")

        if reference:

            if reference.startswith("urn:uuid:"):
                pattern = "UUID"

            elif "?identifier=" in reference:
                pattern = "Identifier"

            elif reference.startswith("#"):
                pattern = "Contained"

            else:
                pattern = "Other"

            encounter_patterns[pattern] += 1

    print("\nEncounter reference patterns:")
    print(encounter_patterns)

    print_json(
        "Sample encounter reference:",
        encounter_references[0] if encounter_references else {},
    )

    # ---------------------------------------------------------
    # 9. ITEM SEQUENCE ARRAYS
    # ---------------------------------------------------------

    print_section("9. ITEM SEQUENCE ARRAYS")

    sequence_fields = [
        "informationSequence",
        "diagnosisSequence",
    ]

    for field in sequence_fields:

        values = []

        for item in items:

            value = item.get(field)

            if isinstance(value, list):
                values.extend(value)

        print(f"\n{field}")
        print(f"Total sequence values: {len(values):,}")
        print(f"Unique sequence values: {len(set(values)):,}")

        print("Distribution:")
        print(Counter(values).most_common(20))

    # ---------------------------------------------------------
    # 10. ITEM SERVICED PERIOD
    # ---------------------------------------------------------

    print_section("10. ITEM SERVICED PERIOD")

    serviced_periods = [
        item.get("servicedPeriod", {})
        for item in items
    ]

    summarize_fields(
        serviced_periods,
        "SERVICED PERIOD",
    )

    print_json(
        "Sample serviced period:",
        serviced_periods[0] if serviced_periods else {},
    )

    # ---------------------------------------------------------
    # 11. ITEM NET AMOUNTS
    # ---------------------------------------------------------

    print_section("11. ITEM NET AMOUNTS")

    net_amounts = [
        item.get("net", {})
        for item in items
        if item.get("net") is not None
    ]

    summarize_fields(net_amounts, "ITEM NET")

    net_currencies = Counter(
        amount.get("currency")
        for amount in net_amounts
    )

    print("\nNet currency distribution:")
    print(net_currencies)

    print_json(
        "Sample net amount:",
        net_amounts[0] if net_amounts else {},
    )

    # ---------------------------------------------------------
    # 12. ADJUDICATION
    # ---------------------------------------------------------

    print_section("12. ITEM ADJUDICATION")

    adjudications = []

    for item in items:
        adjudications.extend(
            item.get("adjudication", [])
        )

    print(f"\nTotal adjudications: {len(adjudications):,}")

    summarize_fields(adjudications, "ADJUDICATION")

    adjudication_categories = [
        entry.get("category", {})
        for entry in adjudications
    ]

    summarize_codings(
        adjudication_categories,
        "ADJUDICATION CATEGORY",
    )

    adjudication_amounts = [
        entry.get("amount", {})
        for entry in adjudications
        if entry.get("amount") is not None
    ]

    summarize_fields(
        adjudication_amounts,
        "ADJUDICATION AMOUNT",
    )

    adjudication_currencies = Counter(
        amount.get("currency")
        for amount in adjudication_amounts
    )

    print("\nAdjudication currency distribution:")
    print(adjudication_currencies)

    print_json(
        "Sample adjudication:",
        adjudications[0] if adjudications else {},
    )

    # ---------------------------------------------------------
    # 13. TOTAL AMOUNTS
    # ---------------------------------------------------------

    print_section("13. TOTAL AMOUNTS")

    totals = []

    for resource in resources:
        totals.extend(resource.get("total", []))

    summarize_fields(totals, "TOTAL")

    total_categories = [
        entry.get("category", {})
        for entry in totals
    ]

    summarize_codings(
        total_categories,
        "TOTAL CATEGORY",
    )

    print_json(
        "Sample total:",
        totals[0] if totals else {},
    )

    # ---------------------------------------------------------
    # 14. PAYMENT
    # ---------------------------------------------------------

    print_section("14. PAYMENT STRUCTURE")

    payments = [
        resource.get("payment", {})
        for resource in resources
        if resource.get("payment") is not None
    ]

    summarize_fields(payments, "PAYMENT")

    payment_amounts = [
        payment.get("amount", {})
        for payment in payments
        if payment.get("amount") is not None
    ]

    summarize_fields(
        payment_amounts,
        "PAYMENT AMOUNT",
    )

    payment_currencies = Counter(
        amount.get("currency")
        for amount in payment_amounts
    )

    print("\nPayment currency distribution:")
    print(payment_currencies)

    print_json(
        "Sample payment:",
        payments[0] if payments else {},
    )

    # ---------------------------------------------------------
    # 15. TOP-LEVEL REFERENCE DETAILS
    # ---------------------------------------------------------

    print_section("15. TOP-LEVEL REFERENCE DETAILS")

    reference_fields = [
        "patient",
        "provider",
        "facility",
        "claim",
        "insurer",
    ]

    for field in reference_fields:

        reference_counts = Counter()
        displays = Counter()

        for resource in resources:

            value = resource.get(field)

            if not isinstance(value, dict):
                continue

            reference = value.get("reference")

            if reference:
                reference_counts[reference] += 1

            display = value.get("display")

            if display:
                displays[display] += 1

        print(f"\n{field}")
        print("Reference examples:")

        for reference, count in reference_counts.most_common(5):
            print(f"  {count:>8,} | {reference}")

        print("Display examples:")

        for display, count in displays.most_common(5):
            print(f"  {count:>8,} | {display}")

    # ---------------------------------------------------------
    # 16. RESOURCE IDENTIFIERS AND SOURCE IDS
    # ---------------------------------------------------------

    print_section("16. RESOURCE ID AND IDENTIFIER PROFILE")

    resource_ids = Counter(
        resource.get("id")
        for resource in resources
    )

    print(f"Unique resource IDs: {len(resource_ids):,}")
    print(
        "Duplicate resource IDs:",
        sum(1 for count in resource_ids.values() if count > 1),
    )

    # ---------------------------------------------------------
    # 17. SAMPLE COMPLETE RESOURCE
    # ---------------------------------------------------------

    print_section("17. SAMPLE COMPLETE RESOURCE")

    print_json(
        "ExplanationOfBenefit sample:",
        resources[0],
        max_length=15000,
    )

    print_section("NESTED INSPECTION COMPLETED")


if __name__ == "__main__":
    inspect_explanation_of_benefit_details()
