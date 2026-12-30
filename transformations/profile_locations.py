from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def profile_locations():

    query = text("""
        SELECT id AS source_resource_id, resource
        FROM fhir_resources
        WHERE resource_type = 'Location'
        ORDER BY id
    """)

    with engine.connect() as connection:
        records = connection.execute(query).fetchall()

    total = len(records)

    field_counts = Counter()
    status_counts = Counter()
    country_counts = Counter()
    state_counts = Counter()
    identifier_systems = Counter()
    telecom_systems = Counter()
    managing_org_reference_types = Counter()
    identifier_counts = Counter()
    telecom_counts = Counter()

    coordinate_counts = Counter()

    unique_names = set()
    unique_cities = set()
    unique_identifiers = set()

    latitude_values = []
    longitude_values = []

    for row in records:

        resource = row.resource

        for field in [
            "id",
            "name",
            "status",
            "address",
            "telecom",
            "position",
            "identifier",
            "managingOrganization",
        ]:
            if resource.get(field):
                field_counts[field] += 1

        status_counts[resource.get("status")] += 1

        if resource.get("name"):
            unique_names.add(resource["name"])

        address = resource.get("address") or {}

        for field in [
            "line",
            "city",
            "state",
            "country",
            "postalCode",
        ]:
            if address.get(field):
                field_counts[f"address.{field}"] += 1

        if address.get("city"):
            unique_cities.add(address["city"])

        if address.get("country"):
            country_counts[address["country"]] += 1

        if address.get("state"):
            state_counts[address["state"]] += 1

        position = resource.get("position") or {}

        latitude = position.get("latitude")
        longitude = position.get("longitude")

        if latitude is not None and longitude is not None:
            coordinate_counts["Both coordinates"] += 1
            latitude_values.append(latitude)
            longitude_values.append(longitude)
        elif latitude is not None:
            coordinate_counts["Latitude only"] += 1
        elif longitude is not None:
            coordinate_counts["Longitude only"] += 1
        else:
            coordinate_counts["No coordinates"] += 1

        identifiers = resource.get("identifier") or []
        identifier_counts[len(identifiers)] += 1

        for identifier in identifiers:
            system = identifier.get("system")
            value = identifier.get("value")

            if system:
                identifier_systems[system] += 1

            if value:
                unique_identifiers.add((system, value))

        telecom_entries = resource.get("telecom") or []
        telecom_counts[len(telecom_entries)] += 1

        for telecom in telecom_entries:
            if telecom.get("system"):
                telecom_systems[telecom["system"]] += 1

        managing_org = resource.get("managingOrganization") or {}
        org_identifier = managing_org.get("identifier") or {}

        if org_identifier.get("value"):
            managing_org_reference_types["Identifier-based"] += 1
        elif managing_org.get("reference"):
            managing_org_reference_types["Direct reference"] += 1
        else:
            managing_org_reference_types["Missing reference"] += 1

    print("\nLOCATION RESOURCE PROFILE")
    print("=" * 70)

    print(f"Total Location records: {total}")

    print("\nFIELD COMPLETENESS")
    print("-" * 70)

    for field, count in sorted(field_counts.items()):
        print(f"{field}: {count} populated, {total - count} missing")

    print("\nSTATUS DISTRIBUTION")
    print("-" * 70)

    for status, count in status_counts.items():
        print(f"{status}: {count}")

    print("\nADDRESS PROFILE")
    print("-" * 70)
    print(f"Unique facility names: {len(unique_names)}")
    print(f"Unique cities: {len(unique_cities)}")

    print("\nCOUNTRY DISTRIBUTION")
    print("-" * 70)

    for country, count in country_counts.most_common():
        print(f"{country}: {count}")

    print("\nSTATE DISTRIBUTION")
    print("-" * 70)

    for state, count in state_counts.most_common():
        print(f"{state}: {count}")

    print("\nGEOGRAPHIC COORDINATES")
    print("-" * 70)

    for coordinate_type, count in coordinate_counts.items():
        print(f"{coordinate_type}: {count}")

    if latitude_values:
        print(f"Latitude minimum: {min(latitude_values)}")
        print(f"Latitude maximum: {max(latitude_values)}")

    if longitude_values:
        print(f"Longitude minimum: {min(longitude_values)}")
        print(f"Longitude maximum: {max(longitude_values)}")

    print("\nIDENTIFIER PROFILE")
    print("-" * 70)
    print(f"Total unique identifier combinations: {len(unique_identifiers)}")

    for count, locations in sorted(identifier_counts.items()):
        print(f"{count} identifiers: {locations} Locations")

    for system, count in identifier_systems.most_common():
        print(f"{system}: {count}")

    print("\nTELECOM PROFILE")
    print("-" * 70)

    for count, locations in sorted(telecom_counts.items()):
        print(f"{count} telecom entries: {locations} Locations")

    for system, count in telecom_systems.most_common():
        print(f"{system}: {count}")

    print("\nMANAGING ORGANIZATION REFERENCES")
    print("-" * 70)

    for reference_type, count in managing_org_reference_types.items():
        print(f"{reference_type}: {count}")


if __name__ == "__main__":
    profile_locations()