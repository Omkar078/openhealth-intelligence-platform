from sqlalchemy import text

from ingestion.database import engine


def create_care_team_schema():

    statements = [

        """
        CREATE TABLE IF NOT EXISTS stg_care_team (
            id BIGSERIAL PRIMARY KEY,

            source_resource_id BIGINT NOT NULL UNIQUE
                REFERENCES fhir_resources(id),

            care_team_id VARCHAR(255) NOT NULL UNIQUE,

            patient_reference TEXT NOT NULL,
            encounter_reference TEXT NOT NULL,

            status VARCHAR(50) NOT NULL,

            period_start TIMESTAMPTZ NOT NULL,
            period_end TIMESTAMPTZ,

            reason_code JSONB,

            managing_organization JSONB NOT NULL,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_care_team_participants (
            id BIGSERIAL PRIMARY KEY,

            care_team_source_resource_id BIGINT NOT NULL
                REFERENCES stg_care_team(source_resource_id)
                ON DELETE CASCADE,

            participant_sequence INTEGER NOT NULL,

            role_code VARCHAR(100),
            role_display TEXT,
            role_system TEXT,

            member_reference TEXT NOT NULL,
            member_display TEXT,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP,

            UNIQUE (
                care_team_source_resource_id,
                participant_sequence
            )
        )
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_team_patient
        ON stg_care_team(patient_reference)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_team_encounter
        ON stg_care_team(encounter_reference)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_team_status
        ON stg_care_team(status)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_team_reason
        ON stg_care_team USING GIN(reason_code)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_team_participants_parent
        ON stg_care_team_participants(
            care_team_source_resource_id
        )
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_team_participants_role
        ON stg_care_team_participants(role_code)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_team_participants_member
        ON stg_care_team_participants(member_reference)
        """,
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    print("\nCareTeam staging schema created successfully.")

    print("\nCREATED TABLES")
    print("------------------------------")
    print("1. stg_care_team")
    print("2. stg_care_team_participants")


if __name__ == "__main__":
    create_care_team_schema()