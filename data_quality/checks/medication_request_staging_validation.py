
from sqlalchemy import text

from ingestion.database import engine


def validate_medication_request_staging():

    print("\nMEDICATION REQUEST STAGING VALIDATION")
    print("-------------------------------------")

    with engine.connect() as connection:

        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'MedicationRequest';
        """)).scalar_one()

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_request;
        """)).scalar_one()

        missing_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_request
            WHERE medication_request_id IS NULL
               OR TRIM(medication_request_id) = '';
        """)).scalar_one()

        missing_patients = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_request
            WHERE patient_reference IS NULL
               OR TRIM(patient_reference) = '';
        """)).scalar_one()

        duplicate_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT medication_request_id
                FROM stg_medication_request
                GROUP BY medication_request_id
                HAVING COUNT(*) > 1
            ) duplicates;
        """)).scalar_one()

        missing_dates = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_medication_request
            WHERE authored_on IS NULL;
        """)).scalar_one()

        representation_stats = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (
                    WHERE resource ? 'medicationReference'
                ) AS reference_count,

                COUNT(*) FILTER (
                    WHERE resource ? 'medicationCodeableConcept'
                ) AS codeable_concept_count,

                COUNT(*) FILTER (
                    WHERE medication_code IS NOT NULL
                ) AS populated_codes,

                COUNT(*) FILTER (
                    WHERE medication_code IS NULL
                ) AS missing_codes,

                COUNT(*) FILTER (
                    WHERE medication_system IS NULL
                ) AS missing_systems,

                COUNT(*) FILTER (
                    WHERE medication_display IS NULL
                ) AS missing_displays

            FROM stg_medication_request;
        """)).fetchone()

        status_distribution = connection.execute(text("""
            SELECT status, COUNT(*)
            FROM stg_medication_request
            GROUP BY status
            ORDER BY status;
        """)).fetchall()

        category_distribution = connection.execute(text("""
            SELECT category, COUNT(*)
            FROM stg_medication_request
            GROUP BY category
            ORDER BY category;
        """)).fetchall()

    print("\nRECORD RECONCILIATION")
    print("---------------------")
    print(f"Source records: {source_count}")
    print(f"Staged records: {staged_count}")

    print("\nFIELD VALIDATION")
    print("----------------")
    print(f"Missing request IDs: {missing_ids}")
    print(f"Missing patient references: {missing_patients}")
    print(f"Duplicate request IDs: {duplicate_ids}")
    print(f"Missing authored dates: {missing_dates}")

    print("\nMEDICATION REPRESENTATION")
    print("-------------------------")
    print(f"MedicationReference:       {representation_stats.reference_count}")
    print(f"MedicationCodeableConcept: {representation_stats.codeable_concept_count}")

    print("\nMEDICATION CODE VALIDATION")
    print("--------------------------")
    print(f"Populated medication codes: {representation_stats.populated_codes}")
    print(f"Missing medication codes:   {representation_stats.missing_codes}")
    print(f"Missing medication systems: {representation_stats.missing_systems}")
    print(f"Missing medication displays:{representation_stats.missing_displays}")

    print("\nSTATUS DISTRIBUTION")
    print("-------------------")
    for status, count in status_distribution:
        print(f"{status}: {count}")

    print("\nCATEGORY DISTRIBUTION")
    print("---------------------")
    for category, count in category_distribution:
        print(f"{category}: {count}")

    passed = (
        source_count == staged_count
        and missing_ids == 0
        and missing_patients == 0
        and duplicate_ids == 0
        and missing_dates == 0
        and representation_stats.populated_codes == staged_count
        and representation_stats.missing_codes == 0
        and representation_stats.reference_count
            + representation_stats.codeable_concept_count == staged_count
    )

    print("\nOVERALL VALIDATION STATUS")
    print("-------------------------")
    print("PASS" if passed else "FAIL")


if __name__ == "__main__":
    validate_medication_request_staging()
