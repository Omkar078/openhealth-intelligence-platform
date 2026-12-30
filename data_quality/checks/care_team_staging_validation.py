from collections import Counter

from sqlalchemy import text

from ingestion.database import engine


def run_care_team_staging_validation():

    errors = Counter()

    print("\nCARETEAM STAGING VALIDATION")
    print("=" * 70)

    with engine.connect() as connection:

        # 1. Source and staging counts
        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'CareTeam'
        """)).scalar_one()

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team
        """)).scalar_one()

        source_participant_count = connection.execute(text("""
            SELECT COALESCE(
                SUM(jsonb_array_length(
                    COALESCE(resource->'participant', '[]'::jsonb)
                )), 0
            )
            FROM fhir_resources
            WHERE resource_type = 'CareTeam'
        """)).scalar_one()

        staged_participant_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team_participants
        """)).scalar_one()

        print("\nRECORD RECONCILIATION")
        print("-" * 70)
        print(f"Source CareTeams: {source_count}")
        print(f"Staged CareTeams: {staged_count}")
        print(f"Source participants: {source_participant_count}")
        print(f"Staged participants: {staged_participant_count}")

        if source_count != staged_count:
            errors["care_team_count_mismatch"] += 1

        if source_participant_count != staged_participant_count:
            errors["participant_count_mismatch"] += 1

        # 2. Required fields
        required_checks = {
            "care_team_id": """
                care_team_id IS NULL OR care_team_id = ''
            """,
            "patient_reference": """
                patient_reference IS NULL OR patient_reference = ''
            """,
            "encounter_reference": """
                encounter_reference IS NULL OR encounter_reference = ''
            """,
            "status": """
                status IS NULL OR status = ''
            """,
            "period_start": """
                period_start IS NULL
            """,
            "managing_organization": """
                managing_organization IS NULL
                OR jsonb_array_length(managing_organization) = 0
            """,
        }

        print("\nMISSING REQUIRED FIELDS")
        print("-" * 70)

        for field, condition in required_checks.items():

            count = connection.execute(text(f"""
                SELECT COUNT(*)
                FROM stg_care_team
                WHERE {condition}
            """)).scalar_one()

            print(f"{field}: {count}")

            if count:
                errors[f"missing_{field}"] += count

        # 3. Duplicate identifiers
        duplicate_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT care_team_id
                FROM stg_care_team
                GROUP BY care_team_id
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        print(f"\nDuplicate CareTeam IDs: {duplicate_ids}")

        if duplicate_ids:
            errors["duplicate_care_team_ids"] += duplicate_ids

        # 4. Patient and Encounter references
        invalid_patient_refs = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team ct
            WHERE NOT EXISTS (
                SELECT 1
                FROM fhir_resources patient
                WHERE patient.resource_type = 'Patient'
                  AND patient.full_url = ct.patient_reference
            )
        """)).scalar_one()

        invalid_encounter_refs = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team ct
            WHERE NOT EXISTS (
                SELECT 1
                FROM fhir_resources encounter
                WHERE encounter.resource_type = 'Encounter'
                  AND encounter.full_url = ct.encounter_reference
            )
        """)).scalar_one()

        print("\nREFERENCE VALIDATION")
        print("-" * 70)
        print(f"Invalid patient references: {invalid_patient_refs}")
        print(f"Invalid encounter references: {invalid_encounter_refs}")

        if invalid_patient_refs:
            errors["invalid_patient_references"] += invalid_patient_refs

        if invalid_encounter_refs:
            errors["invalid_encounter_references"] += invalid_encounter_refs

        # 5. Status validation
        invalid_status = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team
            WHERE status NOT IN ('proposed', 'active', 'suspended', 'inactive', 'entered-in-error')
        """)).scalar_one()

        print(f"\nInvalid CareTeam statuses: {invalid_status}")

        if invalid_status:
            errors["invalid_status"] += invalid_status

        # 6. Participant validation
        missing_member_refs = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team_participants
            WHERE member_reference IS NULL
               OR member_reference = ''
        """)).scalar_one()

        invalid_parent_links = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team_participants p
            WHERE NOT EXISTS (
                SELECT 1
                FROM stg_care_team ct
                WHERE ct.source_resource_id =
                      p.care_team_source_resource_id
            )
        """)).scalar_one()

        duplicate_positions = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT
                    care_team_source_resource_id,
                    participant_sequence
                FROM stg_care_team_participants
                GROUP BY
                    care_team_source_resource_id,
                    participant_sequence
                HAVING COUNT(*) > 1
            ) duplicates
        """)).scalar_one()

        teams_with_wrong_participant_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT
                    ct.source_resource_id,
                    COUNT(p.id) AS participant_count
                FROM stg_care_team ct
                LEFT JOIN stg_care_team_participants p
                    ON p.care_team_source_resource_id =
                       ct.source_resource_id
                GROUP BY ct.source_resource_id
                HAVING COUNT(p.id) != 3
            ) invalid_teams
        """)).scalar_one()

        print("\nPARTICIPANT VALIDATION")
        print("-" * 70)
        print(f"Missing member references: {missing_member_refs}")
        print(f"Invalid parent links: {invalid_parent_links}")
        print(f"Duplicate participant positions: {duplicate_positions}")
        print(
            "CareTeams without exactly 3 participants: "
            f"{teams_with_wrong_participant_count}"
        )

        participant_checks = {
            "missing_member_references": missing_member_refs,
            "invalid_parent_links": invalid_parent_links,
            "duplicate_participant_positions": duplicate_positions,
            "invalid_participant_counts": teams_with_wrong_participant_count,
        }

        for name, count in participant_checks.items():
            if count:
                errors[name] += count

        # 7. Role coding validation
        missing_role_codings = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team_participants
            WHERE role_code IS NULL
               OR role_code = ''
               OR role_display IS NULL
               OR role_display = ''
               OR role_system IS NULL
               OR role_system = ''
        """)).scalar_one()

        invalid_role_systems = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team_participants
            WHERE role_system IS NOT NULL
              AND role_system != 'http://snomed.info/sct'
        """)).scalar_one()

        print("\nROLE CODING VALIDATION")
        print("-" * 70)
        print(f"Missing role codings: {missing_role_codings}")
        print(f"Invalid role coding systems: {invalid_role_systems}")

        if missing_role_codings:
            errors["missing_role_codings"] += missing_role_codings

        if invalid_role_systems:
            errors["invalid_role_systems"] += invalid_role_systems

        # 8. Member reference type distribution
        reference_types = connection.execute(text("""
            SELECT
                CASE
                    WHEN member_reference LIKE 'urn:uuid:%'
                        THEN 'UUID'
                    WHEN member_reference LIKE 'Practitioner?identifier=%'
                        THEN 'Practitioner identifier'
                    WHEN member_reference LIKE 'Organization?identifier=%'
                        THEN 'Organization identifier'
                    ELSE 'Other'
                END AS reference_type,
                COUNT(*)
            FROM stg_care_team_participants
            GROUP BY reference_type
            ORDER BY reference_type
        """)).fetchall()

        print("\nMEMBER REFERENCE DISTRIBUTION")
        print("-" * 70)

        for reference_type, count in reference_types:
            print(f"{reference_type}: {count}")

        # 9. Managing organization references
        invalid_managing_orgs = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team ct
            WHERE EXISTS (
                SELECT 1
                FROM jsonb_array_elements(
                    ct.managing_organization
                ) AS org
                WHERE org->>'reference' IS NULL
                   OR org->>'reference' = ''
            )
        """)).scalar_one()

        print("\nMANAGING ORGANIZATION VALIDATION")
        print("-" * 70)
        print(f"Organizations with missing references: {invalid_managing_orgs}")

        if invalid_managing_orgs:
            errors["invalid_managing_organizations"] += invalid_managing_orgs

        # 10. Raw JSON consistency
        mismatched_resources = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team ct
            JOIN fhir_resources source
                ON source.id = ct.source_resource_id
            WHERE ct.resource IS DISTINCT FROM source.resource
               OR ct.care_team_id != source.resource->>'id'
               OR ct.patient_reference !=
                  source.resource->'subject'->>'reference'
               OR ct.encounter_reference !=
                  source.resource->'encounter'->>'reference'
        """)).scalar_one()

        mismatched_participants = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team_participants p
            JOIN stg_care_team ct
                ON ct.source_resource_id =
                   p.care_team_source_resource_id
            WHERE p.resource IS DISTINCT FROM
                ct.resource->'participant'->(p.participant_sequence - 1)
        """)).scalar_one()

        print("\nSOURCE JSON CONSISTENCY")
        print("-" * 70)
        print(f"Mismatched CareTeam resources: {mismatched_resources}")
        print(f"Mismatched participant resources: {mismatched_participants}")

        if mismatched_resources:
            errors["care_team_resource_mismatches"] += mismatched_resources

        if mismatched_participants:
            errors["participant_resource_mismatches"] += mismatched_participants

        # 11. Optional field profile
        missing_period_end = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team
            WHERE period_end IS NULL
        """)).scalar_one()

        missing_reason_codes = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_care_team
            WHERE reason_code IS NULL
               OR reason_code = 'null'::jsonb
               OR reason_code = '[]'::jsonb
        """)).scalar_one()

        print("\nOPTIONAL FIELD PROFILE")
        print("-" * 70)
        print(f"CareTeams without period end: {missing_period_end}")
        print(f"CareTeams without reason codes: {missing_reason_codes}")

    # 12. Final status
    print("\nVALIDATION SUMMARY")
    print("=" * 70)

    total_errors = sum(errors.values())

    for check, count in errors.items():
        print(f"{check}: {count}")

    print(f"\nTotal validation errors: {total_errors}")

    status = "PASS" if total_errors == 0 else "FAIL"

    print(f"CareTeam staging validation: {status}")

    return {
        "check_name": "care_team_staging_validation",
        "status": status,
        "errors": dict(errors),
    }


if __name__ == "__main__":
    run_care_team_staging_validation()