
import json

from sqlalchemy import text

from ingestion.database import engine


def extract_care_plans():
    source_query = text("""
        SELECT id, resource
        FROM fhir_resources
        WHERE resource_type = 'CarePlan'
        ORDER BY id
    """)

    parent_insert = text("""
        INSERT INTO stg_care_plan (
            source_resource_id,
            care_plan_id,
            patient_reference,
            encounter_reference,
            status,
            intent,
            period_start,
            period_end,
            category,
            care_team,
            addresses,
            resource
        )
        VALUES (
            :source_resource_id,
            :care_plan_id,
            :patient_reference,
            :encounter_reference,
            :status,
            :intent,
            CAST(:period_start AS TIMESTAMPTZ),
            CAST(:period_end AS TIMESTAMPTZ),
            CAST(:category AS JSONB),
            CAST(:care_team AS JSONB),
            CAST(:addresses AS JSONB),
            CAST(:resource AS JSONB)
        )
        ON CONFLICT (source_resource_id)
        DO UPDATE SET
            care_plan_id = EXCLUDED.care_plan_id,
            patient_reference = EXCLUDED.patient_reference,
            encounter_reference = EXCLUDED.encounter_reference,
            status = EXCLUDED.status,
            intent = EXCLUDED.intent,
            period_start = EXCLUDED.period_start,
            period_end = EXCLUDED.period_end,
            category = EXCLUDED.category,
            care_team = EXCLUDED.care_team,
            addresses = EXCLUDED.addresses,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP
    """)

    activity_insert = text("""
        INSERT INTO stg_care_plan_activities (
            care_plan_source_resource_id,
            activity_sequence,
            activity_status,
            activity_code,
            activity_display,
            activity_system,
            activity_location_display,
            reason_references,
            resource
        )
        VALUES (
            :source_resource_id,
            :activity_sequence,
            :activity_status,
            :activity_code,
            :activity_display,
            :activity_system,
            :activity_location_display,
            CAST(:reason_references AS JSONB),
            CAST(:resource AS JSONB)
        )
        ON CONFLICT (
            care_plan_source_resource_id,
            activity_sequence
        )
        DO UPDATE SET
            activity_status = EXCLUDED.activity_status,
            activity_code = EXCLUDED.activity_code,
            activity_display = EXCLUDED.activity_display,
            activity_system = EXCLUDED.activity_system,
            activity_location_display = EXCLUDED.activity_location_display,
            reason_references = EXCLUDED.reason_references,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP
    """)

    processed_care_plans = 0
    processed_activities = 0
    failed_care_plans = []

    with engine.connect() as connection:
        source_records = connection.execute(source_query).fetchall()

    print("\nCARE PLAN EXTRACTION")
    print("=" * 65)
    print(f"Source CarePlan records: {len(source_records)}")

    with engine.begin() as connection:
        for row in source_records:
            try:
                resource = row.resource

                period = resource.get("period") or {}
                subject = resource.get("subject") or {}
                encounter = resource.get("encounter") or {}

                if not resource.get("id"):
                    raise ValueError("Missing CarePlan ID")

                if not subject.get("reference"):
                    raise ValueError("Missing patient reference")

                if not encounter.get("reference"):
                    raise ValueError("Missing encounter reference")

                if not period.get("start"):
                    raise ValueError("Missing period start")

                parent_data = {
                    "source_resource_id": row.id,
                    "care_plan_id": resource["id"],
                    "patient_reference": subject["reference"],
                    "encounter_reference": encounter["reference"],
                    "status": resource.get("status"),
                    "intent": resource.get("intent"),
                    "period_start": period["start"],
                    "period_end": period.get("end"),
                    "category": json.dumps(
                        resource.get("category") or []
                    ),
                    "care_team": json.dumps(
                        resource.get("careTeam") or []
                    ),
                    "addresses": (
                        json.dumps(resource["addresses"])
                        if resource.get("addresses") is not None
                        else None
                    ),
                    "resource": json.dumps(resource),
                }

                connection.execute(parent_insert, parent_data)

                activities = resource.get("activity") or []

                for sequence, activity in enumerate(activities, start=1):
                    detail = activity.get("detail") or {}
                    code_concept = detail.get("code") or {}
                    codings = code_concept.get("coding") or []

                    first_coding = codings[0] if codings else {}

                    location = detail.get("location") or {}

                    reason_references = (
                        detail.get("reasonReference") or []
                    )

                    activity_data = {
                        "source_resource_id": row.id,
                        "activity_sequence": sequence,
                        "activity_status": detail.get("status"),
                        "activity_code": first_coding.get("code"),
                        "activity_display": (
                            first_coding.get("display")
                            or code_concept.get("text")
                        ),
                        "activity_system": first_coding.get("system"),
                        "activity_location_display": location.get("display"),
                        "reason_references": json.dumps(
                            reason_references
                        ),
                        "resource": json.dumps(activity),
                    }

                    connection.execute(activity_insert, activity_data)
                    processed_activities += 1

                processed_care_plans += 1

            except Exception as error:
                failed_care_plans.append({
                    "source_resource_id": row.id,
                    "error": str(error),
                })

    with engine.connect() as connection:
        staged_care_plans = connection.execute(text("""
            SELECT COUNT(*) FROM stg_care_plan
        """)).scalar_one()

        staged_activities = connection.execute(text("""
            SELECT COUNT(*) FROM stg_care_plan_activities
        """)).scalar_one()

    print("\nCARE PLAN EXTRACTION SUMMARY")
    print("=" * 65)
    print(f"Processed CarePlans: {processed_care_plans}")
    print(f"Processed activities: {processed_activities}")
    print(f"Failed CarePlans: {len(failed_care_plans)}")

    print(f"\nTotal staged CarePlans: {staged_care_plans}")
    print(f"Total staged activities: {staged_activities}")

    if failed_care_plans:
        print("\nFAILED RECORDS")
        print("-" * 65)

        for failure in failed_care_plans:
            print(
                f"Source ID: {failure['source_resource_id']} | "
                f"Error: {failure['error']}"
            )

    expected_activities = sum(
        len(row.resource.get("activity") or [])
        for row in source_records
    )

    if (
        staged_care_plans == len(source_records)
        and staged_activities == expected_activities
        and not failed_care_plans
    ):
        print("\nReconciliation: PASS")
    else:
        print("\nReconciliation: CHECK REQUIRED")


if __name__ == "__main__":
    extract_care_plans()
