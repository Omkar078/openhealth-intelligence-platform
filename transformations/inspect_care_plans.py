
import json

from sqlalchemy import text

from ingestion.database import engine


def inspect_care_plans():

    query = text("""
        SELECT id, resource
        FROM fhir_resources
        WHERE resource_type = 'CarePlan'
        ORDER BY id
        LIMIT 10
    """)

    count_query = text("""
        SELECT COUNT(*)
        FROM fhir_resources
        WHERE resource_type = 'CarePlan'
    """)

    print("\nCAREPLAN RESOURCE INSPECTION")
    print("=" * 70)

    with engine.connect() as connection:

        total = connection.execute(count_query).scalar_one()
        records = connection.execute(query).fetchall()

    print(f"Total CarePlan records: {total}")

    for index, row in enumerate(records, start=1):

        resource = row.resource

        print(f"\nSAMPLE {index}")
        print("-" * 70)

        print(f"Source resource ID: {row.id}")
        print(f"CarePlan ID: {resource.get('id')}")
        print(f"Resource type: {resource.get('resourceType')}")

        print("\nRESOURCE KEYS")
        print(list(resource.keys()))

        print("\nSTATUS INFORMATION")
        print(f"Status: {resource.get('status')}")
        print(f"Intent: {resource.get('intent')}")
        print(f"Category: {json.dumps(resource.get('category'), indent=2)}")

        print("\nPATIENT AND ENCOUNTER REFERENCES")
        print(
            f"Subject: "
            f"{json.dumps(resource.get('subject'), indent=2)}"
        )
        print(
            f"Encounter: "
            f"{json.dumps(resource.get('encounter'), indent=2)}"
        )

        print("\nPERIOD INFORMATION")
        print(f"Created: {resource.get('created')}")
        print(
            f"Period: "
            f"{json.dumps(resource.get('period'), indent=2)}"
        )

        print("\nAUTHOR AND CONTRIBUTORS")
        print(
            f"Author: "
            f"{json.dumps(resource.get('author'), indent=2)}"
        )
        print(
            f"Contributors: "
            f"{json.dumps(resource.get('contributor'), indent=2)}"
        )

        print("\nCARE PLAN ADDRESSES")
        print(
            f"Addresses: "
            f"{json.dumps(resource.get('addresses'), indent=2)}"
        )

        print("\nGOALS")
        goals = resource.get("goal") or []
        print(f"Goal count: {len(goals)}")

        for goal_index, goal in enumerate(goals, start=1):
            print(f"Goal {goal_index}:")
            print(json.dumps(goal, indent=2))

        print("\nACTIVITIES")
        activities = resource.get("activity") or []
        print(f"Activity count: {len(activities)}")

        for activity_index, activity in enumerate(
            activities, start=1
        ):
            print(f"Activity {activity_index}:")
            print(json.dumps(activity, indent=2))

        print("\nCARE PLAN IDENTIFIERS")
        print(
            json.dumps(
                resource.get("identifier"),
                indent=2
            )
        )

        print("\nFULL RESOURCE SAMPLE")
        print(json.dumps(resource, indent=2))


if __name__ == "__main__":
    inspect_care_plans()
