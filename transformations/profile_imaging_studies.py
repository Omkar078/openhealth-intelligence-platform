
from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def profile_imaging_studies():

    with engine.connect() as connection:
        records = connection.execute(
            text("""
                SELECT resource
                FROM fhir_resources
                WHERE resource_type = 'ImagingStudy'
            """)
        ).fetchall()

    resources = [record.resource for record in records]

    field_names = [
        "id",
        "status",
        "started",
        "subject",
        "encounter",
        "location",
        "identifier",
        "procedureCode",
        "series",
        "numberOfSeries",
        "numberOfInstances",
    ]

    print("\nIMAGING STUDY RESOURCE PROFILE")
    print("=" * 65)
    print(f"Total ImagingStudy records: {len(resources)}")

    print("\nFIELD COMPLETENESS")
    print("-" * 65)

    for field in field_names:
        populated = sum(
            1 for resource in resources
            if resource.get(field) is not None
            and resource.get(field) != []
        )
        missing = len(resources) - populated

        print(
            f"{field}: {populated} populated, "
            f"{missing} missing"
        )

    # Status distribution
    statuses = Counter(
        resource.get("status")
        for resource in resources
    )

    print("\nSTATUS DISTRIBUTION")
    print("-" * 65)

    for status, count in statuses.items():
        print(f"{status}: {count}")

    # Patient and encounter references
    patient_references = [
        resource.get("subject", {}).get("reference")
        for resource in resources
        if resource.get("subject")
    ]

    encounter_references = [
        resource.get("encounter", {}).get("reference")
        for resource in resources
        if resource.get("encounter")
    ]

    print("\nREFERENCE PROFILE")
    print("-" * 65)
    print(f"Populated patient references: {len(patient_references)}")
    print(f"Unique patients: {len(set(patient_references))}")
    print(f"Populated encounter references: {len(encounter_references)}")
    print(f"Unique encounters: {len(set(encounter_references))}")

    # Study identifiers
    identifier_count = sum(
        len(resource.get("identifier", []))
        for resource in resources
    )

    unique_identifiers = {
        identifier.get("value")
        for resource in resources
        for identifier in resource.get("identifier", [])
        if identifier.get("value")
    }

    print("\nSTUDY IDENTIFIERS")
    print("-" * 65)
    print(f"Total identifiers: {identifier_count}")
    print(f"Unique identifier values: {len(unique_identifiers)}")

    # Procedure coding profile
    procedure_codes = Counter()
    procedure_systems = Counter()

    for resource in resources:
        for procedure in resource.get("procedureCode", []):
            for coding in procedure.get("coding", []):
                procedure_codes[coding.get("code")] += 1
                procedure_systems[coding.get("system")] += 1

    print("\nPROCEDURE CODING PROFILE")
    print("-" * 65)
    print(f"Unique procedure codes: {len(procedure_codes)}")

    for system, count in procedure_systems.items():
        print(f"{system}: {count}")

    print("\nTOP PROCEDURE CODES")
    print("-" * 65)

    for code, count in procedure_codes.most_common(10):
        print(f"{code}: {count}")

    # Nested series and instances
    total_series = 0
    total_instances = 0
    studies_without_series = 0
    series_without_instances = 0

    modalities = Counter()
    body_sites = Counter()
    sop_classes = Counter()

    for resource in resources:
        series_list = resource.get("series", [])

        total_series += len(series_list)

        if not series_list:
            studies_without_series += 1

        for series in series_list:
            instances = series.get("instance", [])
            total_instances += len(instances)

            if not instances:
                series_without_instances += 1

            modality = series.get("modality", {})
            if modality.get("code"):
                modalities[modality["code"]] += 1

            body_site = series.get("bodySite", {})
            if body_site.get("code"):
                body_sites[body_site["code"]] += 1

            for instance in instances:
                sop_class = instance.get("sopClass", {})
                if sop_class.get("code"):
                    sop_classes[sop_class["code"]] += 1

    print("\nSERIES AND INSTANCE PROFILE")
    print("-" * 65)
    print(f"Total series: {total_series}")
    print(f"Total instances: {total_instances}")
    print(f"Studies without series: {studies_without_series}")
    print(f"Series without instances: {series_without_instances}")

    print("\nMODALITY DISTRIBUTION")
    print("-" * 65)

    for modality, count in modalities.most_common():
        print(f"{modality}: {count}")

    print("\nBODY SITE DISTRIBUTION")
    print("-" * 65)

    for code, count in body_sites.most_common(10):
        print(f"{code}: {count}")

    print("\nSOP CLASS DISTRIBUTION")
    print("-" * 65)

    for code, count in sop_classes.most_common():
        print(f"{code}: {count}")

    # Date range
    started_dates = [
        resource.get("started")
        for resource in resources
        if resource.get("started")
    ]

    print("\nSTUDY DATE RANGE")
    print("-" * 65)

    if started_dates:
        print(f"Earliest: {min(started_dates)}")
        print(f"Latest: {max(started_dates)}")

    # Reconciliation between declared and actual nested counts
    mismatched_series = 0
    mismatched_instances = 0

    for resource in resources:
        actual_series = len(resource.get("series", []))
        actual_instances = sum(
            len(series.get("instance", []))
            for series in resource.get("series", [])
        )

        if resource.get("numberOfSeries") != actual_series:
            mismatched_series += 1

        if resource.get("numberOfInstances") != actual_instances:
            mismatched_instances += 1

    print("\nDECLARED COUNT RECONCILIATION")
    print("-" * 65)
    print(f"Series count mismatches: {mismatched_series}")
    print(f"Instance count mismatches: {mismatched_instances}")


if __name__ == "__main__":
    profile_imaging_studies()
