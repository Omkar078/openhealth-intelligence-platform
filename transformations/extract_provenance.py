
import json

from sqlalchemy import text

from ingestion.database import engine


def get_reference(value):
    """Extract reference and display from a FHIR Reference."""

    if not isinstance(value, dict):
        return None, None

    return value.get("reference"), value.get("display")


def get_codings(value):
    """Extract codings from a FHIR CodeableConcept or Coding."""

    if not isinstance(value, dict):
        return []

    codings = value.get("coding", [])

    # A FHIR Coding is a direct object, not a CodeableConcept.
    if not isinstance(codings, list):
        return []

    if not codings and any(
        key in value for key in ("system", "code", "display")
    ):
        return [value]

    return codings


def extract_provenance():
    print("\nPROVENANCE DATA EXTRACTION")
    print("=" * 70)

    counts = {
        "main": 0,
        "targets": 0,
        "agents": 0,
        "agent_type_codings": 0,
        "meta_profiles": 0,
        "skipped": 0,
    }

    with engine.begin() as connection:

        source_records = connection.execute(
            text("""
                SELECT id, resource
                FROM fhir_resources
                WHERE resource_type = 'Provenance'
                ORDER BY id
            """)
        ).fetchall()

        print(f"\nSource Provenance records: {len(source_records)}")

        for source_id, resource in source_records:

            if isinstance(resource, str):
                resource = json.loads(resource)

            if not isinstance(resource, dict):
                counts["skipped"] += 1
                continue

            if resource.get("resourceType") != "Provenance":
                counts["skipped"] += 1
                continue

            # --------------------------------------------------
            # 1. MAIN PROVENANCE RECORD
            # --------------------------------------------------

            recorded = resource.get("recorded")

            result = connection.execute(
                text("""
                    INSERT INTO stg_provenance (
                        source_resource_id,
                        recorded,
                        source_resource
                    )
                    VALUES (
                        :source_resource_id,
                        :recorded,
                        CAST(:source_resource AS JSONB)
                    )
                    ON CONFLICT (source_resource_id)
                    DO UPDATE SET
                        recorded = EXCLUDED.recorded,
                        source_resource = EXCLUDED.source_resource
                    RETURNING provenance_id
                """),
                {
                    "source_resource_id": source_id,
                    "recorded": recorded,
                    "source_resource": json.dumps(resource),
                }
            )

            provenance_id = result.scalar_one()
            counts["main"] += 1

            # Remove previous child rows before re-extracting.
            connection.execute(
                text("""
                    DELETE FROM stg_provenance_targets
                    WHERE provenance_id = :provenance_id
                """),
                {"provenance_id": provenance_id}
            )

            connection.execute(
                text("""
                    DELETE FROM stg_provenance_agents
                    WHERE provenance_id = :provenance_id
                """),
                {"provenance_id": provenance_id}
            )

            connection.execute(
                text("""
                    DELETE FROM stg_provenance_meta_profiles
                    WHERE provenance_id = :provenance_id
                """),
                {"provenance_id": provenance_id}
            )

            # --------------------------------------------------
            # 2. TARGET REFERENCES
            # --------------------------------------------------

            targets = resource.get("target", [])

            if isinstance(targets, list):

                for position, target in enumerate(targets, start=1):

                    reference, display = get_reference(target)

                    if not reference:
                        continue

                    connection.execute(
                        text("""
                            INSERT INTO stg_provenance_targets (
                                provenance_id,
                                target_position,
                                target_reference,
                                target_display
                            )
                            VALUES (
                                :provenance_id,
                                :target_position,
                                :target_reference,
                                :target_display
                            )
                        """),
                        {
                            "provenance_id": provenance_id,
                            "target_position": position,
                            "target_reference": reference,
                            "target_display": display,
                        }
                    )

                    counts["targets"] += 1

            # --------------------------------------------------
            # 3. AGENTS AND AGENT TYPE CODINGS
            # --------------------------------------------------

            agents = resource.get("agent", [])

            if isinstance(agents, list):

                for agent_position, agent in enumerate(
                    agents, start=1
                ):

                    if not isinstance(agent, dict):
                        continue

                    who_reference, who_display = get_reference(
                        agent.get("who")
                    )

                    on_behalf_of_reference, on_behalf_of_display = (
                        get_reference(agent.get("onBehalfOf"))
                    )

                    result = connection.execute(
                        text("""
                            INSERT INTO stg_provenance_agents (
                                provenance_id,
                                agent_position,
                                who_reference,
                                who_display,
                                on_behalf_of_reference,
                                on_behalf_of_display
                            )
                            VALUES (
                                :provenance_id,
                                :agent_position,
                                :who_reference,
                                :who_display,
                                :on_behalf_of_reference,
                                :on_behalf_of_display
                            )
                            RETURNING agent_id
                        """),
                        {
                            "provenance_id": provenance_id,
                            "agent_position": agent_position,
                            "who_reference": who_reference,
                            "who_display": who_display,
                            "on_behalf_of_reference": (
                                on_behalf_of_reference
                            ),
                            "on_behalf_of_display": (
                                on_behalf_of_display
                            ),
                        }
                    )

                    agent_id = result.scalar_one()
                    counts["agents"] += 1

                    # Extract agent type codings.
                    codings = get_codings(agent.get("type"))

                    for coding_position, coding in enumerate(
                        codings, start=1
                    ):

                        if not isinstance(coding, dict):
                            continue

                        connection.execute(
                            text("""
                                INSERT INTO
                                stg_provenance_agent_type_codings (
                                    agent_id,
                                    coding_position,
                                    system,
                                    code,
                                    display
                                )
                                VALUES (
                                    :agent_id,
                                    :coding_position,
                                    :system,
                                    :code,
                                    :display
                                )
                            """),
                            {
                                "agent_id": agent_id,
                                "coding_position": coding_position,
                                "system": coding.get("system"),
                                "code": coding.get("code"),
                                "display": coding.get("display"),
                            }
                        )

                        counts["agent_type_codings"] += 1

            # --------------------------------------------------
            # 4. META PROFILES
            # --------------------------------------------------

            meta = resource.get("meta", {})

            if isinstance(meta, dict):

                profiles = meta.get("profile", [])

                if isinstance(profiles, list):

                    for position, profile_url in enumerate(
                        profiles, start=1
                    ):

                        if not profile_url:
                            continue

                        connection.execute(
                            text("""
                                INSERT INTO stg_provenance_meta_profiles (
                                    provenance_id,
                                    profile_position,
                                    profile_url
                                )
                                VALUES (
                                    :provenance_id,
                                    :profile_position,
                                    :profile_url
                                )
                            """),
                            {
                                "provenance_id": provenance_id,
                                "profile_position": position,
                                "profile_url": profile_url,
                            }
                        )

                        counts["meta_profiles"] += 1

    # ----------------------------------------------------------
    # EXTRACTION SUMMARY
    # ----------------------------------------------------------

    print("\nEXTRACTION SUMMARY")
    print("-" * 70)

    labels = {
        "main": "Provenance main records",
        "targets": "Target references",
        "agents": "Agent records",
        "agent_type_codings": "Agent type codings",
        "meta_profiles": "Meta profiles",
        "skipped": "Skipped source records",
    }

    for key, label in labels.items():
        print(f"{label:<35} {counts[key]:>10,}")

    print("\nEXTRACTION COMPLETED")


if __name__ == "__main__":
    extract_provenance()
