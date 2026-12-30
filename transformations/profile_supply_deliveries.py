
from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def profile_supply_deliveries():
    query = text("""
        SELECT resource
        FROM fhir_resources
        WHERE resource_type = 'SupplyDelivery'
    """)

    with engine.connect() as connection:
        resources = [
            row.resource
            for row in connection.execute(query)
        ]

    total = len(resources)

    print("\nSUPPLY DELIVERY RESOURCE PROFILE")
    print("=" * 65)
    print(f"Total SupplyDelivery records: {total}")

    fields = [
        "id",
        "status",
        "type",
        "patient",
        "suppliedItem",
        "occurrenceDateTime",
        "occurrencePeriod",
        "suppliedItem.quantity",
        "suppliedItem.itemCodeableConcept",
        "suppliedItem.itemReference",
    ]

    def get_field(resource, field):
        value = resource

        for key in field.split("."):
            if not isinstance(value, dict):
                return None
            value = value.get(key)

        return value

    print("\nFIELD COMPLETENESS")
    print("-" * 65)

    for field in fields:
        populated = sum(
            1
            for resource in resources
            if get_field(resource, field) not in (None, "", [], {})
        )

        print(
            f"{field}: {populated} populated, "
            f"{total - populated} missing"
        )

    print("\nSTATUS DISTRIBUTION")
    print("-" * 65)

    for status, count in Counter(
        resource.get("status", "MISSING")
        for resource in resources
    ).items():
        print(f"{status}: {count}")

    print("\nSUPPLY TYPE PROFILE")
    print("-" * 65)

    type_codes = Counter()
    type_systems = Counter()
    type_displays = Counter()

    for resource in resources:
        codings = (
            resource.get("type", {}).get("coding", [])
        )

        for coding in codings:
            type_codes[coding.get("code", "MISSING")] += 1
            type_systems[coding.get("system", "MISSING")] += 1
            type_displays[coding.get("display", "MISSING")] += 1

    print("Type codes:")
    for value, count in type_codes.items():
        print(f"  {value}: {count}")

    print("\nType systems:")
    for value, count in type_systems.items():
        print(f"  {value}: {count}")

    print("\nType displays:")
    for value, count in type_displays.items():
        print(f"  {value}: {count}")

    print("\nPATIENT REFERENCE PROFILE")
    print("-" * 65)

    patient_references = [
        resource.get("patient", {}).get("reference")
        for resource in resources
        if isinstance(resource.get("patient"), dict)
    ]

    patient_references = [
        reference
        for reference in patient_references
        if reference
    ]

    print(f"Populated patient references: {len(patient_references)}")
    print(
        f"Unique patient references: "
        f"{len(set(patient_references))}"
    )

    if patient_references:
        print(f"Sample reference: {patient_references[0]}")

    print("\nSUPPLIED ITEM CODING PROFILE")
    print("-" * 65)

    coding_counts = Counter()
    coding_systems = Counter()
    coding_codes = Counter()

    missing_item_text = 0
    missing_item_codings = 0

    for resource in resources:
        item = (
            resource.get("suppliedItem", {})
            .get("itemCodeableConcept", {})
        )

        if not item.get("text"):
            missing_item_text += 1

        codings = item.get("coding", [])

        if not codings:
            missing_item_codings += 1

        coding_counts[len(codings)] += 1

        for coding in codings:
            coding_systems[
                coding.get("system", "MISSING")
            ] += 1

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

    print(f"\nMissing item text: {missing_item_text}")
    print(f"Missing item codings: {missing_item_codings}")
    print(f"Unique system/code combinations: {len(coding_codes)}")

    print("\nTOP 10 SUPPLIED ITEM CODES")
    print("-" * 65)

    for (system, code), count in coding_codes.most_common(10):
        print(f"{system} | {code}: {count}")

    print("\nQUANTITY PROFILE")
    print("-" * 65)

    quantities = []
    missing_quantities = 0
    missing_quantity_units = 0

    for resource in resources:
        quantity = (
            resource.get("suppliedItem", {})
            .get("quantity", {})
        )

        if not isinstance(quantity, dict) or quantity.get("value") is None:
            missing_quantities += 1
            continue

        quantities.append(quantity["value"])

        if not quantity.get("unit") and not quantity.get("code"):
            missing_quantity_units += 1

    print(f"Records with quantity values: {len(quantities)}")
    print(f"Missing quantity values: {missing_quantities}")
    print(f"Quantities without unit/code: {missing_quantity_units}")

    if quantities:
        numeric_quantities = [
            float(value)
            for value in quantities
            if isinstance(value, (int, float))
            and not isinstance(value, bool)
        ]

        print(f"Numeric quantity records: {len(numeric_quantities)}")

        if numeric_quantities:
            print(f"Minimum quantity: {min(numeric_quantities)}")
            print(f"Maximum quantity: {max(numeric_quantities)}")
            print(
                f"Distinct numeric quantities: "
                f"{len(set(numeric_quantities))}"
            )

    print("\nOCCURRENCE DATE PROFILE")
    print("-" * 65)

    occurrence_types = Counter()
    occurrence_dates = []

    for resource in resources:
        if resource.get("occurrenceDateTime"):
            occurrence_types["occurrenceDateTime"] += 1
            occurrence_dates.append(
                resource["occurrenceDateTime"]
            )
        elif resource.get("occurrencePeriod"):
            occurrence_types["occurrencePeriod"] += 1
        else:
            occurrence_types["missing"] += 1

    for field, count in occurrence_types.items():
        print(f"{field}: {count}")

    if occurrence_dates:
        print(f"Earliest timestamp: {min(occurrence_dates)}")
        print(f"Latest timestamp: {max(occurrence_dates)}")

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
    profile_supply_deliveries()
