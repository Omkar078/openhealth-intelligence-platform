from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def profile_care_teams():

    query = text("""
        SELECT resource
        FROM fhir_resources
        WHERE resource_type = 'CareTeam'
        ORDER BY id
    """)

    with engine.connect() as connection:
        records = connection.execute(query).fetchall()

    total = len(records)

    field_counts = Counter()
    status_counts = Counter()
    participant_counts = Counter()
    role_counts = Counter()
    role_system_counts = Counter()
    member_reference_types = Counter()
    reason_code_counts = Counter()
    managing_org_counts = Counter()

    total_participants = 0

    for row in records:
        resource = row.resource

        for field in [
            "id",
            "status",
            "subject",
            "encounter",
            "period",
            "participant",
            "reasonCode",
            "managingOrganization",
        ]:
            if resource.get(field):
                field_counts[field] += 1

        status_counts[resource.get("status")] += 1

        participants = resource.get("participant") or []
        participant_counts[len(participants)] += 1
        total_participants += len(participants)

        for participant in participants:
            for role in participant.get("role") or []:
                for coding in role.get("coding") or []:
                    role_counts[
                        (
                            coding.get("code"),
                            coding.get("display"),
                        )
                    ] += 1

                    role_system_counts[coding.get("system")] += 1

            member = participant.get("member") or {}
            reference = member.get("reference", "")

            if reference.startswith("urn:uuid:"):
                member_reference_types["UUID reference"] += 1
            elif reference.startswith("Practitioner?identifier="):
                member_reference_types["Practitioner identifier"] += 1
            elif reference.startswith("Organization?identifier="):
                member_reference_types["Organization identifier"] += 1
            elif reference:
                member_reference_types["Other reference"] += 1
            else:
                member_reference_types["Missing reference"] += 1

        reasons = resource.get("reasonCode") or []
        reason_code_counts["CareTeams with reasons"] += bool(reasons)

        managing_orgs = resource.get("managingOrganization") or []
        managing_org_counts[len(managing_orgs)] += 1

    print("\nCARETEAM RESOURCE PROFILE")
    print("=" * 70)

    print(f"Total CareTeam records: {total}")

    print("\nFIELD COMPLETENESS")
    print("-" * 70)

    for field, count in sorted(field_counts.items()):
        print(
            f"{field}: {count} populated, "
            f"{total - count} missing"
        )

    print("\nSTATUS DISTRIBUTION")
    print("-" * 70)

    for status, count in status_counts.items():
        print(f"{status}: {count}")

    print("\nPARTICIPANT PROFILE")
    print("-" * 70)
    print(f"Total participants: {total_participants}")

    for count, teams in sorted(participant_counts.items()):
        print(f"{count} participants: {teams} CareTeams")

    print("\nPARTICIPANT ROLE CODINGS")
    print("-" * 70)

    for (code, display), count in role_counts.most_common():
        print(f"{code} | {display}: {count}")

    print("\nROLE CODING SYSTEMS")
    print("-" * 70)

    for system, count in role_system_counts.items():
        print(f"{system}: {count}")

    print("\nMEMBER REFERENCE TYPES")
    print("-" * 70)

    for reference_type, count in member_reference_types.items():
        print(f"{reference_type}: {count}")

    print("\nREASON CODE PROFILE")
    print("-" * 70)

    for label, count in reason_code_counts.items():
        print(f"{label}: {count}")

    print("\nMANAGING ORGANIZATION PROFILE")
    print("-" * 70)

    for count, teams in sorted(managing_org_counts.items()):
        print(f"{count} organizations: {teams} CareTeams")


if __name__ == "__main__":
    profile_care_teams()