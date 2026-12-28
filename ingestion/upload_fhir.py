from pathlib import Path

from ingestion.object_storage import ensure_bucket, upload_file

FHIR_DIRECTORY = Path("output/fhir")
S3_PREFIX = "fhir/raw"


def upload_fhir_bundles():
    files = sorted(FHIR_DIRECTORY.glob("*.json"))

    if not files:
        raise FileNotFoundError(
            f"No FHIR JSON files found in {FHIR_DIRECTORY}"
        )

    ensure_bucket()

    successful = 0
    failed = []

    print(f"Starting upload of {len(files)} FHIR bundles...\n")

    for file_path in files:
        object_key = f"{S3_PREFIX}/{file_path.name}"

        try:
            upload_file(str(file_path), object_key)
            successful += 1
        except Exception as error:
            failed.append((file_path.name, str(error)))

    print("\nFHIR upload summary")
    print("-------------------")
    print(f"Total files: {len(files)}")
    print(f"Uploaded: {successful}")
    print(f"Failed: {len(failed)}")

    if failed:
        print("\nFailed files:")
        for filename, error in failed:
            print(f"{filename}: {error}")


if __name__ == "__main__":
    upload_fhir_bundles()
