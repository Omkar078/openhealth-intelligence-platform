import json

from sqlalchemy import text

from ingestion.database import engine


SOURCE_QUERY = text("""
    SELECT
        id AS source_resource_id,
        resource
    FROM fhir_resources
    WHERE resource_type = 'CareTeam'
    ORDER BY id
""")


INSERT_CARE_TEAM = text("""
    INSERT INTO stg_care_team (
        source_resource_id,
        care_team_id,
        patient_reference,
        encounter_reference,
        status,
        period_start,
        period_end,
        reason_code,
        managing_organization,
        resource
    )
    VALUES (
        :source_resource_id,
        :care_team_id,
        :patient_reference,
        :encounter_reference,
        :status,
        CAST(:period_start AS TIMESTAMPTZ),
        CAST(:period_end AS TIMESTAMPTZ),
        CAST(:reason_code AS JSONB),
        CAST(:managing_organization AS JSONB),
        CAST(:resource AS JSONB)
    )
    ON CONFLICT (source_resource_id)
    DO UPDATE SET
        care_team_id = EXCLUDED.care_team_id,
        patient_reference = EXCLUDED.patient_reference,
        encounter_reference = EXCLUDED.encounter_reference,
        status = EXCLUDED.status,
        period_start = EXCLUDED.period_start,
        period_end = EXCLUDED.period_end,
        reason_code = EXCLUDED.reason_code,
        managing_organization = EXCLUDED.managing_organization,
        resource = EXCLUDED.resource
""")


INSERT_PARTICIPANT = text("""
    INSERT INTO stg_care_team_participants (
        care_team_source_resource_id,
        participant_sequence,
        role_code,
        role_display,
        role_system,
        member_reference,
        member_display,
        resource
    )
    VALUES (
        :care_team_source_resource_id,
        :participant_sequence,
        :role_code,
        :role_display,
        :role_system,
        :member_reference,
        :member_display,
        CAST(:resource AS JSONB)
    )
    ON CONFLICT (
        care_team_source_resource_id,
        participant_sequence
    )
    DO UPDATE SET
        role_code = EXCLUDED.role_code,
        role_display = EXCLUDED.role_display,
        role_system = EXCLUDED.role_system,
        member_reference = EXCLUDED.member_reference,
        member_display = EXCLUDED.member_display,
        resource = EXCLUDED.resource
""")


def extract_care_teams():

    with engine.connect() as connection:
        source_records = connection.execute(SOURCE_QUERY).fetchall()

    if not source_records:
        raise ValueError("No CareTeam records found in fhir_resources.")

    processed_care_teams = 0
    processed_participants = 0
    failed_records = []

    print("\nCARETEAM EXTRACTION")
    print("=" * 65)
    print(f"Source CareTeam records: {len(source_records)}")

    with engine.begin() as connection:

        for row in source_records:

            resource = row.resource

            try:
                period = resource.get("period") or {}
                subject = resource.get("subject") or {}
                encounter = resource.get("encounter") or {}

                managing_organizations = (
                    resource.get("managingOrganization") or []
                )

                participants = resource.get("participant") or []

                if not resource.get("id"):
                    raise ValueError("Missing CareTeam ID")

                if not subject.get("reference"):
                    raise ValueError("Missing patient reference")

                if not encounter.get("reference"):
                    raise ValueError("Missing encounter reference")

                if not period.get("start"):
                    raise ValueError("Missing period start")

                if not resource.get("status"):
                    raise ValueError("Missing CareTeam status")

                if not managing_organizations:
                    raise ValueError("Missing managing organization")

                if not participants:
                    raise ValueError("Missing participants")

                parent_parameters = {
                    "source_resource_id": row.source_resource_id,
                    "care_team_id": resource["id"],
                    "patient_reference": subject["reference"],
                    "encounter_reference": encounter["reference"],
                    "status": resource["status"],
                    "period_start": period["start"],
                    "period_end": period.get("end"),
                    "reason_code": json.dumps(
                        resource.get("reasonCode")
                    ),
                    "managing_organization": json.dumps(
                        managing_organizations
                    ),
                    "resource": json.dumps(resource),
                }

                with connection.begin_nested():

                    connection.execute(
                        INSERT_CARE_TEAM,
                        parent_parameters,
                    )

                    # Remove previous child records so that
                    # re-extraction cannot leave stale participants.
                    connection.execute(
                        text("""
                            DELETE FROM stg_care_team_participants
                            WHERE care_team_source_resource_id = :source_id
                        """),
                        {"source_id": row.source_resource_id},
                    )

                    for sequence, participant in enumerate(
                        participants,
                        start=1,
                    ):

                        member = participant.get("member") or {}
                        member_reference = member.get("reference")

                        if not member_reference:
                            raise ValueError(
                                f"Participant {sequence} has no member reference"
                            )

                        roles = participant.get("role") or []

                        coding = None

                        for role in roles:
                            codings = role.get("coding") or []
                            if codings:
                                coding = codings[0]
                                break

                        participant_parameters = {
                            "care_team_source_resource_id":
                                row.source_resource_id,
                            "participant_sequence": sequence,
                            "role_code": (
                                coding.get("code") if coding else None
                            ),
                            "role_display": (
                                coding.get("display") if coding else None
                            ),
                            "role_system": (
                                coding.get("system") if coding else None
                            ),
                            "member_reference": member_reference,
                            "member_display": member.get("display"),
                            "resource": json.dumps(participant),
                        }

                        connection.execute(
                            INSERT_PARTICIPANT,
                            participant_parameters,
                        )

                        processed_participants += 1

                processed_care_teams += 1

            except Exception as error:
                failed_records.append(
                    (resource.get("id"), str(error))
                )

    with engine.connect() as connection:

        staged_care_teams = connection.execute(
            text("SELECT COUNT(*) FROM stg_care_team")
        ).scalar_one()

        staged_participants = connection.execute(
            text("SELECT COUNT(*) FROM stg_care_team_participants")
        ).scalar_one()

    print("\nCARETEAM EXTRACTION SUMMARY")
    print("=" * 65)
    print(f"Processed CareTeams: {processed_care_teams}")
    print(f"Processed participants: {processed_participants}")
    print(f"Failed CareTeams: {len(failed_records)}")

    print(f"\nTotal staged CareTeams: {staged_care_teams}")
    print(f"Total staged participants: {staged_participants}")

    print("\nRECONCILIATION")
    print("-" * 65)

    print(
        f"CareTeams: "
        f"{'PASS' if staged_care_teams == len(source_records) else 'FAIL'}"
    )

    print(
        f"Participants: "
        f"{'PASS' if staged_participants == processed_participants else 'FAIL'}"
    )

    if failed_records:
        print("\nFAILED RECORDS")
        for care_team_id, error in failed_records:
            print(f"{care_team_id}: {error}")

    if failed_records:
        print("\nExtraction completed with failures.")
    elif (
        staged_care_teams == len(source_records)
        and staged_participants == processed_participants
    ):
        print("\nReconciliation: PASS")
    else:
        print("\nReconciliation: FAIL")


if __name__ == "__main__":
    extract_care_teams()