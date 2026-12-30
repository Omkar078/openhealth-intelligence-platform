
import json

from sqlalchemy import text

from ingestion.database import engine


def validate_imaging_study_staging():

    errors = []

    def check(condition, message):
        if not condition:
            errors.append(message)

    print("\nIMAGING STUDY STAGING VALIDATION")
    print("=" * 65)

    with engine.connect() as connection:

        # 1. Source and staging counts
        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'ImagingStudy'
        """)).scalar_one()

        study_count = connection.execute(text("""
            SELECT COUNT(*) FROM stg_imaging_study
        """)).scalar_one()

        series_count = connection.execute(text("""
            SELECT COUNT(*) FROM stg_imaging_study_series
        """)).scalar_one()

        instance_count = connection.execute(text("""
            SELECT COUNT(*) FROM stg_imaging_study_instances
        """)).scalar_one()

        source_nested = connection.execute(text("""
            SELECT
                COALESCE(SUM(jsonb_array_length(
                    COALESCE(resource->'series', '[]'::jsonb)
                )), 0) AS series_count,
                COALESCE(SUM((
                    SELECT COUNT(*)
                    FROM jsonb_array_elements(
                        COALESCE(resource->'series', '[]'::jsonb)
                    ) AS s
                    CROSS JOIN LATERAL jsonb_array_elements(
                        COALESCE(s->'instance', '[]'::jsonb)
                    ) AS i
                )), 0) AS instance_count
            FROM fhir_resources
            WHERE resource_type = 'ImagingStudy'
        """)).mappings().one()

        source_series_count = source_nested["series_count"]
        source_instance_count = source_nested["instance_count"]

        print("\nRECORD RECONCILIATION")
        print("-" * 65)
        print(f"Source ImagingStudy records: {source_count}")
        print(f"Staged ImagingStudy records: {study_count}")
        print(f"Source series records:       {source_series_count}")
        print(f"Staged series records:       {series_count}")
        print(f"Source instance records:     {source_instance_count}")
        print(f"Staged instance records:     {instance_count}")

        check(
            source_count == study_count,
            "ImagingStudy source/staging count mismatch"
        )
        check(
            source_series_count == series_count,
            "Series source/staging count mismatch"
        )
        check(
            source_instance_count == instance_count,
            "Instance source/staging count mismatch"
        )

        # 2. Required field validation
        missing_study_fields = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (WHERE imaging_study_id IS NULL)
                    AS missing_id,
                COUNT(*) FILTER (WHERE patient_reference IS NULL)
                    AS missing_patient,
                COUNT(*) FILTER (WHERE encounter_reference IS NULL)
                    AS missing_encounter,
                COUNT(*) FILTER (WHERE status IS NULL)
                    AS missing_status,
                COUNT(*) FILTER (WHERE started IS NULL)
                    AS missing_started,
                COUNT(*) FILTER (WHERE identifier IS NULL)
                    AS missing_identifier,
                COUNT(*) FILTER (WHERE procedure_code IS NULL)
                    AS missing_procedure_code
            FROM stg_imaging_study
        """)).mappings().one()

        print("\nMISSING REQUIRED STUDY FIELDS")
        print("-" * 65)

        for field, count in missing_study_fields.items():
            print(f"{field}: {count}")
            check(count == 0, f"Missing study field: {field}")

        missing_series_fields = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (WHERE series_uid IS NULL)
                    AS missing_series_uid,
                COUNT(*) FILTER (WHERE modality_code IS NULL)
                    AS missing_modality,
                COUNT(*) FILTER (WHERE number_of_instances IS NULL)
                    AS missing_instance_count
            FROM stg_imaging_study_series
        """)).mappings().one()

        print("\nMISSING REQUIRED SERIES FIELDS")
        print("-" * 65)

        for field, count in missing_series_fields.items():
            print(f"{field}: {count}")
            check(count == 0, f"Missing series field: {field}")

        missing_instance_fields = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (WHERE instance_uid IS NULL)
                    AS missing_instance_uid
            FROM stg_imaging_study_instances
        """)).mappings().one()

        print("\nMISSING REQUIRED INSTANCE FIELDS")
        print("-" * 65)

        for field, count in missing_instance_fields.items():
            print(f"{field}: {count}")
            check(count == 0, f"Missing instance field: {field}")

        # 3. Duplicate identifiers
        duplicate_studies = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT imaging_study_id
                FROM stg_imaging_study
                GROUP BY imaging_study_id
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        duplicate_series_uids = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT series_uid
                FROM stg_imaging_study_series
                GROUP BY series_uid
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        duplicate_instance_uids = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT instance_uid
                FROM stg_imaging_study_instances
                GROUP BY instance_uid
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        print("\nDUPLICATE IDENTIFIER CHECK")
        print("-" * 65)
        print(f"Duplicate study IDs: {duplicate_studies}")
        print(f"Duplicate series UIDs: {duplicate_series_uids}")
        print(f"Duplicate instance UIDs: {duplicate_instance_uids}")

        check(duplicate_studies == 0, "Duplicate study IDs found")
        check(duplicate_series_uids == 0, "Duplicate series UIDs found")
        check(duplicate_instance_uids == 0, "Duplicate instance UIDs found")

        # 4. Source resource relationship validation
        invalid_source_links = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study s
            LEFT JOIN fhir_resources f
                ON s.source_resource_id = f.id
            WHERE f.id IS NULL
               OR f.resource_type <> 'ImagingStudy'
               OR f.resource->>'id' <> s.imaging_study_id
        """)).scalar_one()

        print("\nSOURCE RESOURCE LINK VALIDATION")
        print("-" * 65)
        print(f"Invalid source links: {invalid_source_links}")

        check(
            invalid_source_links == 0,
            "Invalid source resource links found"
        )

        # 5. Patient and encounter references
        invalid_patient_refs = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study s
            WHERE NOT EXISTS (
                SELECT 1
                FROM fhir_resources p
                WHERE p.resource_type = 'Patient'
                  AND p.full_url = s.patient_reference
            )
        """)).scalar_one()

        invalid_encounter_refs = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study s
            WHERE NOT EXISTS (
                SELECT 1
                FROM fhir_resources e
                WHERE e.resource_type = 'Encounter'
                  AND e.full_url = s.encounter_reference
            )
        """)).scalar_one()

        print("\nREFERENCE VALIDATION")
        print("-" * 65)
        print(f"Invalid patient references: {invalid_patient_refs}")
        print(f"Invalid encounter references: {invalid_encounter_refs}")

        check(
            invalid_patient_refs == 0,
            "Invalid patient references found"
        )
        check(
            invalid_encounter_refs == 0,
            "Invalid encounter references found"
        )

        # 6. Series and instance parent relationships
        invalid_series_parents = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study_series s
            LEFT JOIN stg_imaging_study p
                ON s.imaging_study_id = p.imaging_study_id
            WHERE p.imaging_study_id IS NULL
        """)).scalar_one()

        invalid_instance_parents = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study_instances i
            LEFT JOIN stg_imaging_study_series s
                ON i.imaging_study_id = s.imaging_study_id
               AND i.series_sequence = s.series_sequence
            WHERE s.imaging_study_id IS NULL
        """)).scalar_one()

        print("\nPARENT-CHILD RELATIONSHIP VALIDATION")
        print("-" * 65)
        print(f"Series without parent study: {invalid_series_parents}")
        print(f"Instances without parent series: {invalid_instance_parents}")

        check(
            invalid_series_parents == 0,
            "Series without parent studies found"
        )
        check(
            invalid_instance_parents == 0,
            "Instances without parent series found"
        )

        # 7. Declared versus extracted counts
        mismatched_series_counts = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study s
            LEFT JOIN (
                SELECT imaging_study_id, COUNT(*) AS actual_count
                FROM stg_imaging_study_series
                GROUP BY imaging_study_id
            ) x
                ON s.imaging_study_id = x.imaging_study_id
            WHERE s.number_of_series <> COALESCE(x.actual_count, 0)
        """)).scalar_one()

        mismatched_instance_counts = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study s
            LEFT JOIN (
                SELECT imaging_study_id, COUNT(*) AS actual_count
                FROM stg_imaging_study_instances
                GROUP BY imaging_study_id
            ) x
                ON s.imaging_study_id = x.imaging_study_id
            WHERE s.number_of_instances <> COALESCE(x.actual_count, 0)
        """)).scalar_one()

        print("\nDECLARED COUNT VALIDATION")
        print("-" * 65)
        print(f"Studies with series count mismatch: {mismatched_series_counts}")
        print(f"Studies with instance count mismatch: {mismatched_instance_counts}")

        check(
            mismatched_series_counts == 0,
            "Declared series counts do not match extracted counts"
        )
        check(
            mismatched_instance_counts == 0,
            "Declared instance counts do not match extracted counts"
        )

        # 8. Raw JSON consistency
        inconsistent_studies = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study s
            JOIN fhir_resources f
                ON s.source_resource_id = f.id
            WHERE s.resource <> f.resource
        """)).scalar_one()

        inconsistent_series = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study_series s
            JOIN fhir_resources f
                ON s.source_resource_id = f.id
            CROSS JOIN LATERAL jsonb_array_elements(
                f.resource->'series'
            ) WITH ORDINALITY AS source_series(item, position)
            WHERE source_series.position = s.series_sequence
              AND s.resource <> source_series.item
        """)).scalar_one()

        inconsistent_instances = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study_instances i
            JOIN stg_imaging_study_series s
                ON i.imaging_study_id = s.imaging_study_id
               AND i.series_sequence = s.series_sequence
            JOIN fhir_resources f
                ON s.source_resource_id = f.id
            CROSS JOIN LATERAL jsonb_array_elements(
                f.resource->'series'
            ) WITH ORDINALITY AS source_series(item, position)
            CROSS JOIN LATERAL jsonb_array_elements(
                source_series.item->'instance'
            ) WITH ORDINALITY AS source_instance(item, position)
            WHERE source_series.position = i.series_sequence
              AND source_instance.position = i.instance_sequence
              AND i.resource <> source_instance.item
        """)).scalar_one()

        print("\nRAW JSON CONSISTENCY")
        print("-" * 65)
        print(f"Inconsistent study resources: {inconsistent_studies}")
        print(f"Inconsistent series resources: {inconsistent_series}")
        print(f"Inconsistent instance resources: {inconsistent_instances}")

        check(
            inconsistent_studies == 0,
            "Study JSON differs from source"
        )
        check(
            inconsistent_series == 0,
            "Series JSON differs from source"
        )
        check(
            inconsistent_instances == 0,
            "Instance JSON differs from source"
        )

        # 9. Extracted modality and procedure coding consistency
        invalid_modality = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study_series s
            JOIN fhir_resources f
                ON s.source_resource_id = f.id
            CROSS JOIN LATERAL jsonb_array_elements(
                f.resource->'series'
            ) WITH ORDINALITY AS source_series(item, position)
            WHERE source_series.position = s.series_sequence
              AND (
                  s.modality_code IS DISTINCT FROM
                      source_series.item->'modality'->>'code'
                  OR
                  s.modality_system IS DISTINCT FROM
                      source_series.item->'modality'->>'system'
              )
        """)).scalar_one()

        invalid_procedure_code = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_imaging_study s
            JOIN fhir_resources f
                ON s.source_resource_id = f.id
            WHERE s.procedure_code IS DISTINCT FROM
                COALESCE(f.resource->'procedureCode', '[]'::jsonb)
        """)).scalar_one()

        print("\nCODING CONSISTENCY")
        print("-" * 65)
        print(f"Invalid modality extraction: {invalid_modality}")
        print(f"Invalid procedure coding extraction: {invalid_procedure_code}")

        check(
            invalid_modality == 0,
            "Modality extraction mismatch found"
        )
        check(
            invalid_procedure_code == 0,
            "Procedure coding extraction mismatch found"
        )

    # Final validation status
    print("\nVALIDATION SUMMARY")
    print("=" * 65)
    print(f"Total validation failures: {len(errors)}")

    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        status = "FAIL"
    else:
        print("All ImagingStudy staging checks passed.")
        status = "PASS"

    print(f"\nOVERALL STATUS: {status}")

    return {
        "check": "imaging_study_staging_validation",
        "status": status,
        "errors": errors,
    }


if __name__ == "__main__":
    validate_imaging_study_staging()
