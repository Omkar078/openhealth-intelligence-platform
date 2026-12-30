
from sqlalchemy import text

from ingestion.database import engine


def run_care_plan_staging_validation():
    checks = {}

    queries = {
        "source_count": """
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'CarePlan'
        """,
        "staged_count": """
            SELECT COUNT(*) FROM stg_care_plan
        """,
        "source_activity_count": """
            SELECT COALESCE(
                SUM(jsonb_array_length(
                    COALESCE(resource->'activity', '[]'::jsonb)
                )), 0
            )
            FROM fhir_resources
            WHERE resource_type = 'CarePlan'
        """,
        "staged_activity_count": """
            SELECT COUNT(*) FROM stg_care_plan_activities
        """,
        "missing_required_fields": """
            SELECT COUNT(*)
            FROM stg_care_plan
            WHERE care_plan_id IS NULL
               OR patient_reference IS NULL
               OR encounter_reference IS NULL
               OR status IS NULL
               OR intent IS NULL
               OR period_start IS NULL
               OR category IS NULL
               OR care_team IS NULL
               OR resource IS NULL
        """,
        "duplicate_care_plan_ids": """
            SELECT COUNT(*)
            FROM (
                SELECT care_plan_id
                FROM stg_care_plan
                GROUP BY care_plan_id
                HAVING COUNT(*) > 1
            ) duplicates
        """,
        "invalid_source_links": """
            SELECT COUNT(*)
            FROM stg_care_plan cp
            LEFT JOIN fhir_resources fr
                ON fr.id = cp.source_resource_id
               AND fr.resource_type = 'CarePlan'
            WHERE fr.id IS NULL
        """,
        "invalid_patient_references": """
            SELECT COUNT(*)
            FROM stg_care_plan cp
            LEFT JOIN fhir_resources patient
                ON patient.full_url = cp.patient_reference
               AND patient.resource_type = 'Patient'
            WHERE patient.id IS NULL
        """,
        "invalid_encounter_references": """
            SELECT COUNT(*)
            FROM stg_care_plan cp
            LEFT JOIN fhir_resources encounter
                ON encounter.full_url = cp.encounter_reference
               AND encounter.resource_type = 'Encounter'
            WHERE encounter.id IS NULL
        """,
        "raw_resource_mismatches": """
            SELECT COUNT(*)
            FROM stg_care_plan cp
            JOIN fhir_resources fr
                ON fr.id = cp.source_resource_id
            WHERE cp.resource IS DISTINCT FROM fr.resource
        """,
        "parent_field_mismatches": """
            SELECT COUNT(*)
            FROM stg_care_plan cp
            JOIN fhir_resources fr
                ON fr.id = cp.source_resource_id
            WHERE cp.care_plan_id
                    IS DISTINCT FROM fr.resource->>'id'
               OR cp.patient_reference
                    IS DISTINCT FROM fr.resource->'subject'->>'reference'
               OR cp.encounter_reference
                    IS DISTINCT FROM fr.resource->'encounter'->>'reference'
               OR cp.status
                    IS DISTINCT FROM fr.resource->>'status'
               OR cp.intent
                    IS DISTINCT FROM fr.resource->>'intent'
               OR cp.category
                    IS DISTINCT FROM COALESCE(
                        fr.resource->'category', '[]'::jsonb
                    )
               OR cp.care_team
                    IS DISTINCT FROM COALESCE(
                        fr.resource->'careTeam', '[]'::jsonb
                    )
               OR cp.addresses
                    IS DISTINCT FROM fr.resource->'addresses'
        """,
        "invalid_period_ranges": """
            SELECT COUNT(*)
            FROM stg_care_plan
            WHERE period_end IS NOT NULL
              AND period_end < period_start
        """,
        "invalid_activity_parent_links": """
            SELECT COUNT(*)
            FROM stg_care_plan_activities activity
            LEFT JOIN stg_care_plan cp
                ON cp.source_resource_id =
                   activity.care_plan_source_resource_id
            WHERE cp.source_resource_id IS NULL
        """,
        "duplicate_activity_positions": """
            SELECT COUNT(*)
            FROM (
                SELECT care_plan_source_resource_id, activity_sequence
                FROM stg_care_plan_activities
                GROUP BY care_plan_source_resource_id, activity_sequence
                HAVING COUNT(*) > 1
            ) duplicates
        """,
        "activity_resource_mismatches": """
            SELECT COUNT(*)
            FROM stg_care_plan cp
            CROSS JOIN LATERAL jsonb_array_elements(
                COALESCE(cp.resource->'activity', '[]'::jsonb)
            ) WITH ORDINALITY AS source_activity(activity, sequence)
            LEFT JOIN stg_care_plan_activities staged
                ON staged.care_plan_source_resource_id =
                   cp.source_resource_id
               AND staged.activity_sequence =
                   source_activity.sequence
            WHERE staged.id IS NULL
               OR staged.resource IS DISTINCT FROM source_activity.activity
        """,
        "invalid_activity_coding_systems": """
            SELECT COUNT(*)
            FROM stg_care_plan_activities
            WHERE activity_system IS DISTINCT FROM
                  'http://snomed.info/sct'
        """,
        "activity_reason_reference_mismatches": """
            SELECT COUNT(*)
            FROM stg_care_plan cp
            CROSS JOIN LATERAL jsonb_array_elements(
                COALESCE(cp.resource->'activity', '[]'::jsonb)
            ) WITH ORDINALITY AS source_activity(activity, sequence)
            JOIN stg_care_plan_activities staged
                ON staged.care_plan_source_resource_id =
                   cp.source_resource_id
               AND staged.activity_sequence =
                   source_activity.sequence
            WHERE staged.reason_references IS DISTINCT FROM
                COALESCE(
                    source_activity.activity
                        ->'detail'->'reasonReference',
                    '[]'::jsonb
                )
        """,
    }

    print("\nCAREPLAN STAGING VALIDATION")
    print("=" * 65)

    with engine.connect() as connection:
        results = {}

        for name, query in queries.items():
            results[name] = connection.execute(
                text(query)
            ).scalar_one()

        source_count = results["source_count"]
        staged_count = results["staged_count"]
        source_activities = results["source_activity_count"]
        staged_activities = results["staged_activity_count"]

        print("\nRECORD RECONCILIATION")
        print("-" * 65)
        print(f"Source CarePlans:       {source_count}")
        print(f"Staged CarePlans:       {staged_count}")
        print(f"Source activities:      {source_activities}")
        print(f"Staged activities:      {staged_activities}")

        print("\nVALIDATION RESULTS")
        print("-" * 65)

        labels = {
            "missing_required_fields": "Missing required fields",
            "duplicate_care_plan_ids": "Duplicate CarePlan IDs",
            "invalid_source_links": "Invalid source links",
            "invalid_patient_references": "Invalid patient references",
            "invalid_encounter_references": "Invalid encounter references",
            "raw_resource_mismatches": "Raw resource mismatches",
            "parent_field_mismatches": "Parent field mismatches",
            "invalid_period_ranges": "Invalid period ranges",
            "invalid_activity_parent_links": "Invalid activity parent links",
            "duplicate_activity_positions": "Duplicate activity positions",
            "activity_resource_mismatches": "Activity resource mismatches",
            "invalid_activity_coding_systems": "Invalid activity coding systems",
            "activity_reason_reference_mismatches": "Reason reference mismatches",
        }

        failures = 0

        for name, label in labels.items():
            value = results[name]
            print(f"{label}: {value}")
            if value != 0:
                failures += 1

        print("\nOPTIONAL FIELD PROFILE")
        print("-" * 65)

        optional = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (
                    WHERE period_end IS NULL
                ) AS missing_period_end,
                COUNT(*) FILTER (
                    WHERE addresses IS NULL
                ) AS missing_addresses,
                COUNT(*) FILTER (
                    WHERE jsonb_array_length(
                        COALESCE(resource->'activity', '[]'::jsonb)
                    ) = 0
                ) AS plans_without_activities
            FROM stg_care_plan
        """)).one()

        print(f"CarePlans without period end: {optional.missing_period_end}")
        print(f"CarePlans without addresses: {optional.missing_addresses}")
        print(f"CarePlans without activities: {optional.plans_without_activities}")

    if (
        source_count != staged_count
        or source_activities != staged_activities
    ):
        failures += 1

    print("\nOVERALL VALIDATION STATUS")
    print("=" * 65)

    if failures == 0:
        print("PASS")
        return {"status": "PASS"}
    else:
        print(f"FAIL: {failures} validation issues found")
        return {"status": "FAIL"}


if __name__ == "__main__":
    run_care_plan_staging_validation()
