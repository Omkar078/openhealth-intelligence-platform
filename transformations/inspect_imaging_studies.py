
import json

from sqlalchemy import text

from ingestion.database import engine


def inspect_imaging_studies():
    with engine.connect() as connection:
        records = connection.execute(
            text("""
                SELECT id, resource
                FROM fhir_resources
                WHERE resource_type = 'ImagingStudy'
                ORDER BY id
                LIMIT 10
            """)
        ).fetchall()

        total_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM fhir_resources
                WHERE resource_type = 'ImagingStudy'
            """)
        ).scalar_one()

    print("\nIMAGING STUDY RESOURCE INSPECTION")
    print("=" * 65)
    print(f"Total ImagingStudy records: {total_count}")

    for index, record in enumerate(records, start=1):
        resource = record.resource

        print(f"\nSAMPLE {index}")
        print("-" * 65)
        print(f"Source resource ID: {record.id}")
        print(f"ImagingStudy ID: {resource.get('id')}")
        print(f"Status: {resource.get('status')}")

        print("\nRESOURCE KEYS")
        print(list(resource.keys()))

        print("\nPATIENT REFERENCE")
        print(json.dumps(resource.get("subject"), indent=2))

        print("\nENCOUNTER REFERENCE")
        print(json.dumps(resource.get("encounter"), indent=2))

        print("\nIMAGING STUDY DETAILS")
        print(f"Started: {resource.get('started')}")
        print(f"Description: {resource.get('description')}")
        print(f"Number of series: {resource.get('numberOfSeries')}")
        print(f"Number of instances: {resource.get('numberOfInstances')}")

        print("\nMODALITY")
        print(json.dumps(resource.get("modality"), indent=2))

        print("\nPROCEDURE CODE")
        print(json.dumps(resource.get("procedureCode"), indent=2))

        print("\nREASON CODE")
        print(json.dumps(resource.get("reasonCode"), indent=2))

        print("\nSERIES SAMPLE")
        series = resource.get("series", [])

        if series:
            print(json.dumps(series[0], indent=2))
        else:
            print("No series records found.")

        print("\nFULL RESOURCE SAMPLE")
        print(json.dumps(resource, indent=2)[:5000])


if __name__ == "__main__":
    inspect_imaging_studies()
