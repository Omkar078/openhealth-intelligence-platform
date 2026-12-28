
import json

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ingestion.database import engine
from ingestion.object_storage import s3_client, S3_BUCKET


PREFIX = "fhir/raw/"


def extract_patient_reference(resource):
    subject = resource.get("subject", {})
    reference = subject.get("reference")

    if reference:
        return reference

    if resource.get("resourceType") == "Patient":
        return f"Patient/{resource.get('id')}"

    return None


def load_fhir_bundles():
    response = s3_client.list_objects_v2(
        Bucket=S3_BUCKET,
        Prefix=PREFIX
    )

    objects = response.get("Contents", [])

    if not objects:
        raise FileNotFoundError(
            "No FHIR bundles found in object storage."
        )

    successful = 0
    failed = []

    print(
        f"Starting PostgreSQL ingestion of {len(objects)} bundles...\n"
    )

    for obj in objects:
        key = obj["Key"]

        try:
            result = s3_client.get_object(
                Bucket=S3_BUCKET,
                Key=key
            )

            bundle = json.load(result["Body"])
            entries = bundle.get("entry", [])

            resources = [
                {
                    "resource": entry["resource"],
                    "full_url": entry.get("fullUrl")
                }
                for entry in entries
                if isinstance(entry.get("resource"), dict)
            ]

            patient_count = sum(
                item["resource"].get("resourceType") == "Patient"
                for item in resources
            )

            with engine.begin() as connection:

                # Insert or update bundle metadata
                bundle_query = text("""
                    INSERT INTO fhir_bundles (
                        bundle_identifier,
                        bundle_type,
                        source_file,
                        resource_count,
                        patient_count
                    )
                    VALUES (
                        :bundle_identifier,
                        :bundle_type,
                        :source_file,
                        :resource_count,
                        :patient_count
                    )
                    ON CONFLICT (source_file)
                    DO UPDATE SET
                        bundle_identifier = EXCLUDED.bundle_identifier,
                        bundle_type = EXCLUDED.bundle_type,
                        resource_count = EXCLUDED.resource_count,
                        patient_count = EXCLUDED.patient_count
                    RETURNING id;
                """)

                bundle_id = connection.execute(
                    bundle_query,
                    {
                        "bundle_identifier": bundle.get("id"),
                        "bundle_type": bundle.get("type"),
                        "source_file": key,
                        "resource_count": len(resources),
                        "patient_count": patient_count,
                    }
                ).scalar_one()

                # Insert or update individual FHIR resources
                resource_query = text("""
                    INSERT INTO fhir_resources (
                        bundle_id,
                        resource_type,
                        resource_id,
                        patient_reference,
                        full_url,
                        resource
                    )
                    VALUES (
                        :bundle_id,
                        :resource_type,
                        :resource_id,
                        :patient_reference,
                        :full_url,
                        CAST(:resource AS JSONB)
                    )
                    ON CONFLICT (
                        bundle_id,
                        resource_type,
                        resource_id
                    )
                    DO UPDATE SET
                        patient_reference = EXCLUDED.patient_reference,
                        full_url = EXCLUDED.full_url,
                        resource = EXCLUDED.resource;
                """)

                for item in resources:
                    resource = item["resource"]

                    resource_type = resource.get("resourceType")
                    resource_id = resource.get("id")

                    if not resource_type or not resource_id:
                        raise ValueError(
                            f"Missing resourceType or id in {key}"
                        )

                    connection.execute(
                        resource_query,
                        {
                            "bundle_id": bundle_id,
                            "resource_type": resource_type,
                            "resource_id": resource_id,
                            "patient_reference": (
                                extract_patient_reference(resource)
                            ),
                            "full_url": item["full_url"],
                            "resource": json.dumps(resource),
                        }
                    )

            successful += 1

            if successful % 10 == 0:
                print(
                    f"Processed {successful}/{len(objects)} bundles"
                )

        except (
            SQLAlchemyError,
            ValueError,
            KeyError,
            TypeError
        ) as error:
            failed.append((key, str(error)))

        except Exception as error:
            failed.append((key, str(error)))

    print("\nPOSTGRESQL INGESTION SUMMARY")
    print("----------------------------")
    print(f"Total bundles: {len(objects)}")
    print(f"Successfully processed: {successful}")
    print(f"Failed: {len(failed)}")

    if failed:
        print("\nFailed bundles:")

        for key, error in failed:
            print(f"{key}: {error}")


if __name__ == "__main__":
    load_fhir_bundles()
