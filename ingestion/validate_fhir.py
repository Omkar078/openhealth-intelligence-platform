import json

from ingestion.object_storage import s3_client, S3_BUCKET

PREFIX = "fhir/raw/"


def validate_fhir_bundles():
    response = s3_client.list_objects_v2(
        Bucket=S3_BUCKET,
        Prefix=PREFIX
    )

    objects = response.get("Contents", [])

    valid = 0
    invalid = []
    total_resources = 0
    patient_count = 0

    print(f"Validating {len(objects)} stored FHIR bundles...\n")

    for obj in objects:
        key = obj["Key"]

        try:
            result = s3_client.get_object(
                Bucket=S3_BUCKET,
                Key=key
            )

            bundle = json.load(result["Body"])

            if bundle.get("resourceType") != "Bundle":
                raise ValueError("Not a FHIR Bundle")

            entries = bundle.get("entry")

            if not isinstance(entries, list):
                raise ValueError("Missing or invalid entry array")

            for entry in entries:
                resource = entry.get("resource")

                if not isinstance(resource, dict):
                    raise ValueError("Invalid resource entry")

                if not resource.get("resourceType"):
                    raise ValueError("Missing resourceType")

                total_resources += 1

                if resource["resourceType"] == "Patient":
                    patient_count += 1

            valid += 1

        except Exception as error:
            invalid.append((key, str(error)))

    print("\nFHIR VALIDATION SUMMARY")
    print("-----------------------")
    print(f"Total bundles: {len(objects)}")
    print(f"Valid bundles: {valid}")
    print(f"Invalid bundles: {len(invalid)}")
    print(f"Total resources: {total_resources}")
    print(f"Patient resources: {patient_count}")

    if invalid:
        print("\nInvalid files:")
        for key, error in invalid:
            print(f"{key}: {error}")


if __name__ == "__main__":
    validate_fhir_bundles()
