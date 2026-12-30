
from collections import Counter
from sqlalchemy import text

from ingestion.database import engine


def profile_care_plans():
    query = text("""
        SELECT id, resource
        FROM fhir_resources
        WHERE resource_type = 'CarePlan'
        ORDER BY id
    """)

    with engine.connect() as connection:
        records = connection.execute(query).fetchall()

    total = len(records)

    field_counts = Counter()
    status_counts = Counter()
    intent_counts = Counter()
    category_counts = Counter()
    category_systems = Counter()
    activity_status_counts = Counter()
    activity_code_systems = Counter()
    activity_code_counts = Counter()
    activity_location_counts = Counter()

    total_activities = 0
    total_activity_codings = 0
    total_care_team_references = 0
    total_address_references = 0
    total_goal_references = 0
    total_activity_reason_references = 0

    activity_count_distribution = Counter()
    period_start_values = []
    period_end_values = []

    for row in records:
        resource_id = row.id
        resource = row.resource

        if not isinstance(resource, dict):
            continue

        for field in resource:
            field_counts[field] += 1

        status_counts[resource.get("status")] += 1
        intent_counts[resource.get("intent")] += 1

        period = resource.get("period") or {}

        if period.get("start"):
            period_start_values.append(period["start"])

        if period.get("end"):
            period_end_values.append(period["end"])

        categories = resource.get("category") or []

        for category in categories:
            for coding in category.get("coding", []):
                category_counts[
                    (
                        coding.get("system"),
                        coding.get("code"),
                        coding.get("display"),
                    )
                ] += 1

                if coding.get("system"):
                    category_systems[coding["system"]] += 1

        activities = resource.get("activity") or []
        activity_count_distribution[len(activities)] += 1
        total_activities += len(activities)

        for activity in activities:
            detail = activity.get("detail") or {}

            if detail.get("status"):
                activity_status_counts[detail["status"]] += 1

            code = detail.get("code") or {}

            for coding in code.get("coding", []):
                total_activity_codings += 1

                activity_code_counts[
                    (
                        coding.get("system"),
                        coding.get("code"),
                        coding.get("display"),
                    )
                ] += 1

                if coding.get("system"):
                    activity_code_systems[coding["system"]] += 1

            if detail.get("location"):
                activity_location_counts[
                    detail["location"].get("display", "No display")
                ] += 1

            total_activity_reason_references += len(
                activity.get("reference", [])
            )

            total_activity_reason_references += len(
                detail.get("reasonReference", [])
            )

        total_care_team_references += len(
            resource.get("careTeam") or []
        )

        total_address_references += len(
            resource.get("addresses") or []
        )

        total_goal_references += len(
            resource.get("goal") or []
        )

    print("\nCARE PLAN RESOURCE PROFILE")
    print("=" * 65)

    print(f"Total CarePlan records: {total}")

    print("\nTOP-LEVEL FIELD COMPLETENESS")
    print("-" * 65)

    for field in sorted(field_counts):
        populated = field_counts[field]
        print(
            f"{field}: {populated} populated, "
            f"{total - populated} missing"
        )

    print("\nSTATUS DISTRIBUTION")
    print("-" * 65)
    for value, count in status_counts.most_common():
        print(f"{value}: {count}")

    print("\nINTENT DISTRIBUTION")
    print("-" * 65)
    for value, count in intent_counts.most_common():
        print(f"{value}: {count}")

    print("\nPERIOD DATE RANGE")
    print("-" * 65)
    print(f"Records with period.start: {len(period_start_values)}")
    print(f"Records with period.end:   {len(period_end_values)}")

    if period_start_values:
        print(f"Earliest start: {min(period_start_values)}")
        print(f"Latest start:   {max(period_start_values)}")

    if period_end_values:
        print(f"Earliest end: {min(period_end_values)}")
        print(f"Latest end:   {max(period_end_values)}")

    print("\nCATEGORY CODING")
    print("-" * 65)
    print(f"Unique category coding combinations: {len(category_counts)}")

    for system, count in category_systems.most_common():
        print(f"System: {system} | Codings: {count}")

    print("\nMOST COMMON CATEGORY CODES")
    print("-" * 65)
    for (system, code, display), count in category_counts.most_common(15):
        print(f"{code} | {display} | Count: {count}")
        print(f"  System: {system}")

    print("\nACTIVITY PROFILE")
    print("-" * 65)
    print(f"Total activities: {total_activities}")

    print("\nActivities per CarePlan:")
    for count, frequency in sorted(activity_count_distribution.items()):
        print(f"{count} activities: {frequency} CarePlans")

    print("\nActivity status distribution:")
    for value, count in activity_status_counts.most_common():
        print(f"{value}: {count}")

    print("\nActivity coding systems:")
    for system, count in activity_code_systems.most_common():
        print(f"{system}: {count}")

    print("\nMost common activity codes:")
    for (system, code, display), count in activity_code_counts.most_common(15):
        print(f"{code} | {display} | Count: {count}")
        print(f"  System: {system}")

    print("\nACTIVITY LOCATION DISTRIBUTION")
    print("-" * 65)
    for location, count in activity_location_counts.most_common(10):
        print(f"{location}: {count}")

    print("\nRELATED RESOURCE REFERENCES")
    print("-" * 65)
    print(f"CareTeam references: {total_care_team_references}")
    print(f"Address references: {total_address_references}")
    print(f"Goal references: {total_goal_references}")
    print(f"Activity reason references: {total_activity_reason_references}")

    print("\nCARE PLAN PROFILE COMPLETED")


if __name__ == "__main__":
    profile_care_plans()
