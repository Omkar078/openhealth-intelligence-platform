
from sqlalchemy import text

from ingestion.database import engine


def create_care_plan_schema():
    statements = [
        """
        CREATE TABLE IF NOT EXISTS stg_care_plan (
            id BIGSERIAL PRIMARY KEY,

            source_resource_id BIGINT NOT NULL UNIQUE
                REFERENCES fhir_resources(id),

            care_plan_id VARCHAR(255) NOT NULL UNIQUE,
            patient_reference TEXT NOT NULL,
            encounter_reference TEXT NOT NULL,

            status VARCHAR(50) NOT NULL,
            intent VARCHAR(50) NOT NULL,

            period_start TIMESTAMPTZ NOT NULL,
            period_end TIMESTAMPTZ,

            category JSONB NOT NULL,
            care_team JSONB NOT NULL,
            addresses JSONB,

            resource JSONB NOT NULL,
            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS stg_care_plan_activities (
            id BIGSERIAL PRIMARY KEY,

            care_plan_source_resource_id BIGINT NOT NULL
                REFERENCES stg_care_plan(source_resource_id)
                ON DELETE CASCADE,

            activity_sequence INTEGER NOT NULL,

            activity_status VARCHAR(50),

            activity_code VARCHAR(100),
            activity_display TEXT,
            activity_system TEXT,

            activity_location_display TEXT,

            reason_references JSONB,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

            UNIQUE (
                care_plan_source_resource_id,
                activity_sequence
            )
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_plan_patient
        ON stg_care_plan(patient_reference)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_plan_encounter
        ON stg_care_plan(encounter_reference)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_plan_status
        ON stg_care_plan(status)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_plan_category
        ON stg_care_plan
        USING GIN(category)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_plan_activity_parent
        ON stg_care_plan_activities(care_plan_source_resource_id)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_plan_activity_code
        ON stg_care_plan_activities(activity_code)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_care_plan_activity_status
        ON stg_care_plan_activities(activity_status)
        """
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    print("CarePlan staging schema created successfully.")

    with engine.connect() as connection:
        tables = connection.execute(text("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name IN (
                  'stg_care_plan',
                  'stg_care_plan_activities'
              )
            ORDER BY table_name
        """)).fetchall()

        print("\nCREATED TABLES")
        print("-" * 50)

        for table in tables:
            print(table[0])


if __name__ == "__main__":
    create_care_plan_schema()
