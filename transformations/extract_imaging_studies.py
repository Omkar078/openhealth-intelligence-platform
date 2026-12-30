
import json

from sqlalchemy import text

from ingestion.database import engine


def extract_imaging_studies():

    source_query = text("""
        SELECT id, resource
        FROM fhir_resources
        WHERE resource_type = 'ImagingStudy'
        ORDER BY id
    """)

    study_query = text("""
        INSERT INTO stg_imaging_study (
            source_resource_id,
            imaging_study_id,
            patient_reference,
            encounter_reference,
            status,
            started,
            location_reference,
            location_display,
            identifier,
            procedure_code,
            number_of_series,
            number_of_instances,
            resource
        )
        VALUES (
            :source_resource_id,
            :imaging_study_id,
            :patient_reference,
            :encounter_reference,
            :status,
            :started,
            :location_reference,
            :location_display,
            CAST(:identifier AS JSONB),
            CAST(:procedure_code AS JSONB),
            :number_of_series,
            :number_of_instances,
            CAST(:resource AS JSONB)
        )
        ON CONFLICT (imaging_study_id)
        DO UPDATE SET
            source_resource_id = EXCLUDED.source_resource_id,
            patient_reference = EXCLUDED.patient_reference,
            encounter_reference = EXCLUDED.encounter_reference,
            status = EXCLUDED.status,
            started = EXCLUDED.started,
            location_reference = EXCLUDED.location_reference,
            location_display = EXCLUDED.location_display,
            identifier = EXCLUDED.identifier,
            procedure_code = EXCLUDED.procedure_code,
            number_of_series = EXCLUDED.number_of_series,
            number_of_instances = EXCLUDED.number_of_instances,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP
    """)

    series_query = text("""
        INSERT INTO stg_imaging_study_series (
            source_resource_id,
            imaging_study_id,
            series_sequence,
            series_uid,
            series_number,
            started,
            modality_code,
            modality_system,
            modality_display,
            body_site_code,
            body_site_system,
            body_site_display,
            number_of_instances,
            resource
        )
        VALUES (
            :source_resource_id,
            :imaging_study_id,
            :series_sequence,
            :series_uid,
            :series_number,
            :started,
            :modality_code,
            :modality_system,
            :modality_display,
            :body_site_code,
            :body_site_system,
            :body_site_display,
            :number_of_instances,
            CAST(:resource AS JSONB)
        )
        ON CONFLICT (imaging_study_id, series_sequence)
        DO UPDATE SET
            source_resource_id = EXCLUDED.source_resource_id,
            series_uid = EXCLUDED.series_uid,
            series_number = EXCLUDED.series_number,
            started = EXCLUDED.started,
            modality_code = EXCLUDED.modality_code,
            modality_system = EXCLUDED.modality_system,
            modality_display = EXCLUDED.modality_display,
            body_site_code = EXCLUDED.body_site_code,
            body_site_system = EXCLUDED.body_site_system,
            body_site_display = EXCLUDED.body_site_display,
            number_of_instances = EXCLUDED.number_of_instances,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP
    """)

    instance_query = text("""
        INSERT INTO stg_imaging_study_instances (
            imaging_study_id,
            series_sequence,
            instance_sequence,
            instance_uid,
            instance_number,
            instance_title,
            sop_class,
            resource
        )
        VALUES (
            :imaging_study_id,
            :series_sequence,
            :instance_sequence,
            :instance_uid,
            :instance_number,
            :instance_title,
            CAST(:sop_class AS JSONB),
            CAST(:resource AS JSONB)
        )
        ON CONFLICT (
            imaging_study_id,
            series_sequence,
            instance_sequence
        )
        DO UPDATE SET
            instance_uid = EXCLUDED.instance_uid,
            instance_number = EXCLUDED.instance_number,
            instance_title = EXCLUDED.instance_title,
            sop_class = EXCLUDED.sop_class,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP
    """)

    processed_studies = 0
    processed_series = 0
    processed_instances = 0
    failed = []

    print("\nIMAGING STUDY EXTRACTION")
    print("=" * 65)

    with engine.connect() as connection:
        source_records = connection.execute(
            source_query
        ).fetchall()

    print(f"Source ImagingStudy records: {len(source_records)}")

    with engine.begin() as connection:

        for row in source_records:

            resource = row.resource
            source_id = row.id
            study_id = resource.get("id")

            try:
                subject = resource.get("subject") or {}
                encounter = resource.get("encounter") or {}
                location = resource.get("location") or {}

                study_parameters = {
                    "source_resource_id": source_id,
                    "imaging_study_id": study_id,
                    "patient_reference": subject.get("reference"),
                    "encounter_reference": encounter.get("reference"),
                    "status": resource.get("status"),
                    "started": resource.get("started"),
                    "location_reference": location.get("reference"),
                    "location_display": location.get("display"),
                    "identifier": json.dumps(
                        resource.get("identifier") or []
                    ),
                    "procedure_code": json.dumps(
                        resource.get("procedureCode") or []
                    ),
                    "number_of_series": resource.get(
                        "numberOfSeries"
                    ),
                    "number_of_instances": resource.get(
                        "numberOfInstances"
                    ),
                    "resource": json.dumps(resource),
                }

                required_fields = [
                    "imaging_study_id",
                    "patient_reference",
                    "encounter_reference",
                    "status",
                    "started",
                    "number_of_series",
                    "number_of_instances",
                ]

                missing = [
                    field
                    for field in required_fields
                    if study_parameters[field] is None
                ]

                if missing:
                    raise ValueError(
                        f"Missing study fields: {missing}"
                    )

                with connection.begin_nested():

                    connection.execute(
                        study_query,
                        study_parameters,
                    )

                    for series_index, series in enumerate(
                        resource.get("series") or [],
                        start=1,
                    ):

                        modality = series.get("modality") or {}
                        body_site = series.get("bodySite") or {}

                        series_parameters = {
                            "source_resource_id": source_id,
                            "imaging_study_id": study_id,
                            "series_sequence": series_index,
                            "series_uid": series.get("uid"),
                            "series_number": series.get("number"),
                            "started": series.get("started"),
                            "modality_code": modality.get("code"),
                            "modality_system": modality.get("system"),
                            "modality_display": modality.get("display"),
                            "body_site_code": body_site.get("code"),
                            "body_site_system": body_site.get("system"),
                            "body_site_display": body_site.get("display"),
                            "number_of_instances": len(
                                series.get("instance") or []
                            ),
                            "resource": json.dumps(series),
                        }

                        if not series_parameters["series_uid"]:
                            raise ValueError(
                                f"Missing series UID in study {study_id}"
                            )

                        connection.execute(
                            series_query,
                            series_parameters,
                        )

                        processed_series += 1

                        for instance_index, instance in enumerate(
                            series.get("instance") or [],
                            start=1,
                        ):

                            instance_parameters = {
                                "imaging_study_id": study_id,
                                "series_sequence": series_index,
                                "instance_sequence": instance_index,
                                "instance_uid": instance.get("uid"),
                                "instance_number": instance.get("number"),
                                "instance_title": instance.get("title"),
                                "sop_class": (
                                    json.dumps(instance["sopClass"])
                                    if instance.get("sopClass") is not None
                                    else None
                                ),
                                "resource": json.dumps(instance),
                            }

                            if not instance_parameters["instance_uid"]:
                                raise ValueError(
                                    f"Missing instance UID in study {study_id}"
                                )

                            connection.execute(
                                instance_query,
                                instance_parameters,
                            )

                            processed_instances += 1

                processed_studies += 1

            except Exception as error:
                failed.append({
                    "source_resource_id": source_id,
                    "imaging_study_id": study_id,
                    "error": str(error),
                })

    # Verify persisted counts from the database
    with engine.connect() as connection:

        staged_studies = connection.execute(
            text("SELECT COUNT(*) FROM stg_imaging_study")
        ).scalar_one()

        staged_series = connection.execute(
            text("SELECT COUNT(*) FROM stg_imaging_study_series")
        ).scalar_one()

        staged_instances = connection.execute(
            text("SELECT COUNT(*) FROM stg_imaging_study_instances")
        ).scalar_one()

    print("\nIMAGING STUDY EXTRACTION SUMMARY")
    print("=" * 65)

    print(f"Processed studies: {processed_studies}")
    print(f"Processed series: {processed_series}")
    print(f"Processed instances: {processed_instances}")

    print(f"\nTotal staged studies: {staged_studies}")
    print(f"Total staged series: {staged_series}")
    print(f"Total staged instances: {staged_instances}")

    print(f"\nFailed studies: {len(failed)}")

    if failed:
        print("\nFAILED RECORDS")
        for item in failed:
            print(item)

    expected_counts = {
        "studies": len(source_records),
        "series": processed_series,
        "instances": processed_instances,
    }

    reconciliation = (
        processed_studies == expected_counts["studies"]
        and staged_studies == expected_counts["studies"]
        and staged_series == processed_series
        and staged_instances == processed_instances
        and len(failed) == 0
    )

    print(
        "\nReconciliation: "
        + ("PASS" if reconciliation else "REVIEW")
    )


if __name__ == "__main__":
    extract_imaging_studies()
