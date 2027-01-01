
from sqlalchemy import text

from ingestion.database import engine


def create_provenance_schema():
    """Create normalized staging tables for FHIR Provenance resources."""

    statements = [
        """
        CREATE TABLE IF NOT EXISTS stg_provenance (
            provenance_id BIGSERIAL PRIMARY KEY,
            source_resource_id BIGINT NOT NULL UNIQUE,
            recorded TIMESTAMPTZ,
            source_resource JSONB NOT NULL,
            created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS stg_provenance_targets (
            target_id BIGSERIAL PRIMARY KEY,
            provenance_id BIGINT NOT NULL
                REFERENCES stg_provenance(provenance_id)
                ON DELETE CASCADE,
            target_position INTEGER NOT NULL,
            target_reference TEXT NOT NULL,
            target_display TEXT,
            UNIQUE (provenance_id, target_position)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS stg_provenance_agents (
            agent_id BIGSERIAL PRIMARY KEY,
            provenance_id BIGINT NOT NULL
                REFERENCES stg_provenance(provenance_id)
                ON DELETE CASCADE,
            agent_position INTEGER NOT NULL,
            who_reference TEXT,
            who_display TEXT,
            on_behalf_of_reference TEXT,
            on_behalf_of_display TEXT,
            UNIQUE (provenance_id, agent_position)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS stg_provenance_agent_type_codings (
            coding_id BIGSERIAL PRIMARY KEY,
            agent_id BIGINT NOT NULL
                REFERENCES stg_provenance_agents(agent_id)
                ON DELETE CASCADE,
            coding_position INTEGER NOT NULL,
            system TEXT,
            code TEXT,
            display TEXT,
            UNIQUE (agent_id, coding_position)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS stg_provenance_meta_profiles (
            profile_id BIGSERIAL PRIMARY KEY,
            provenance_id BIGINT NOT NULL
                REFERENCES stg_provenance(provenance_id)
                ON DELETE CASCADE,
            profile_position INTEGER NOT NULL,
            profile_url TEXT NOT NULL,
            UNIQUE (provenance_id, profile_position)
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_provenance_source_resource
        ON stg_provenance(source_resource_id)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_provenance_recorded
        ON stg_provenance(recorded)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_provenance_targets_parent
        ON stg_provenance_targets(provenance_id)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_provenance_targets_reference
        ON stg_provenance_targets(target_reference)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_provenance_agents_parent
        ON stg_provenance_agents(provenance_id)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_provenance_agents_who
        ON stg_provenance_agents(who_reference)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_provenance_agent_codings_parent
        ON stg_provenance_agent_type_codings(agent_id)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_provenance_meta_profiles_parent
        ON stg_provenance_meta_profiles(provenance_id)
        """
    ]

    print("\nPROVENANCE STAGING SCHEMA CREATION")
    print("=" * 70)

    with engine.begin() as connection:
        for index, statement in enumerate(statements[:5], start=1):
            connection.execute(text(statement))
            print(f"PASS {index:02d}: Staging table created or verified")

        for index, statement in enumerate(statements[5:], start=6):
            connection.execute(text(statement))
            print(f"PASS {index:02d}: Index created or verified")

    print("\nTABLE VERIFICATION")
    print("-" * 70)

    expected_tables = [
        "stg_provenance",
        "stg_provenance_targets",
        "stg_provenance_agents",
        "stg_provenance_agent_type_codings",
        "stg_provenance_meta_profiles",
    ]

    with engine.connect() as connection:
        for index, table_name in enumerate(expected_tables, start=1):
            exists = connection.execute(
                text("""
                    SELECT EXISTS (
                        SELECT 1
                        FROM information_schema.tables
                        WHERE table_schema = 'public'
                          AND table_name = :table_name
                    )
                """),
                {"table_name": table_name}
            ).scalar_one()

            status = "PASS" if exists else "FAIL"
            print(f"{status} {index:02d}: {table_name}")

            if not exists:
                raise RuntimeError(
                    f"Table verification failed: {table_name}"
                )

    print("\nSUCCESS: All 5 Provenance staging tables are ready.")


if __name__ == "__main__":
    create_provenance_schema()
