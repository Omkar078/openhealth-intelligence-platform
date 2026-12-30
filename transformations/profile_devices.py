
from collections import Counter
from sqlalchemy import text

from ingestion.database import engine


def profile_devices():
    query = text("""
        SELECT resource
        FROM fhir_resources
        WHERE resource_type = 'Device'
        ORDER BY id;
    """)

    with engine.connect() as connection:
        records = connection.execute(query).scalars().all()

    total = len(records)

    fields = [
        "id",
        "status",
        "type",
        "patient",
        "lotNumber",
        "deviceName",
        "udiCarrier",
        "serialNumber",
        "expirationDate",
        "manufactureDate",
        "distinctIdentifier",
        "manufacturer",
        "modelNumber",
        "owner",
        "location",
        "version",
    ]

    completeness = Counter()
    statuses = Counter()
    type_systems = Counter()
    type_codes = Counter()
    type_displays = Counter()
    patient_references = set()
    serial_numbers = set()
    lot_numbers = set()
    distinct_identifiers = set()
    manufacture_dates = []
    expiration_dates = []
    missing_type_coding = 0
    missing_patient_reference = 0
    devices_with_udi = 0

    for resource in records:
        for field in fields:
            value = resource.get(field)

            if value is not None and value != "" and value != []:
                completeness[field] += 1

        if resource.get("status"):
            statuses[resource["status"]] += 1

        device_type = resource.get("type", {})
        codings = device_type.get("coding", []) if device_type else []

        if codings:
            for coding in codings:
                if coding.get("system"):
                    type_systems[coding["system"]] += 1
                if coding.get("code"):
                    type_codes[coding["code"]] += 1
                if coding.get("display"):
                    type_displays[coding["display"]] += 1
        else:
            missing_type_coding += 1

        patient = resource.get("patient", {})
        patient_ref = patient.get("reference") if patient else None

        if patient_ref:
            patient_references.add(patient_ref)
        else:
            missing_patient_reference += 1

        if resource.get("serialNumber"):
            serial_numbers.add(resource["serialNumber"])

        if resource.get("lotNumber"):
            lot_numbers.add(resource["lotNumber"])

        if resource.get("distinctIdentifier"):
            distinct_identifiers.add(resource["distinctIdentifier"])

        if resource.get("manufactureDate"):
            manufacture_dates.append(resource["manufactureDate"])

        if resource.get("expirationDate"):
            expiration_dates.append(resource["expirationDate"])

        if resource.get("udiCarrier"):
            devices_with_udi += 1

    print("\nDEVICE RESOURCE PROFILE")
    print("=" * 65)
    print(f"Total Device records: {total}")

    print("\nFIELD COMPLETENESS")
    print("-" * 65)

    for field in fields:
        populated = completeness[field]
        missing = total - populated
        print(
            f"{field}: {populated} populated, "
            f"{missing} missing"
        )

    print("\nDEVICE STATUS DISTRIBUTION")
    print("-" * 65)
    for status, count in statuses.most_common():
        print(f"{status}: {count}")

    print("\nDEVICE TYPE SYSTEMS")
    print("-" * 65)
    for system, count in type_systems.most_common():
        print(f"{system}: {count}")

    print("\nDEVICE TYPE CODING")
    print("-" * 65)
    print(f"Unique type codes: {len(type_codes)}")
    print(f"Unique type displays: {len(type_displays)}")
    print(f"Devices without type coding: {missing_type_coding}")

    print("\nPATIENT REFERENCE PROFILE")
    print("-" * 65)
    print(f"Populated patient references: {total - missing_patient_reference}")
    print(f"Missing patient references: {missing_patient_reference}")
    print(f"Unique patient references: {len(patient_references)}")

    print("\nDEVICE IDENTIFIERS")
    print("-" * 65)
    print(f"Unique serial numbers: {len(serial_numbers)}")
    print(f"Unique lot numbers: {len(lot_numbers)}")
    print(f"Unique distinct identifiers: {len(distinct_identifiers)}")
    print(f"Devices with UDI carrier: {devices_with_udi}")

    print("\nMANUFACTURE DATE PROFILE")
    print("-" * 65)
    print(f"Records with manufacture dates: {len(manufacture_dates)}")
    if manufacture_dates:
        print(f"Earliest: {min(manufacture_dates)}")
        print(f"Latest: {max(manufacture_dates)}")

    print("\nEXPIRATION DATE PROFILE")
    print("-" * 65)
    print(f"Records with expiration dates: {len(expiration_dates)}")
    if expiration_dates:
        print(f"Earliest: {min(expiration_dates)}")
        print(f"Latest: {max(expiration_dates)}")

    print("\nPROFILE COMPLETE")


if __name__ == "__main__":
    profile_devices()
