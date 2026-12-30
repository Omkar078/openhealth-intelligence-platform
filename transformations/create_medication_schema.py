from sqlalchemy import text

from ingestion.database import engine


def create_medication_schema():

    print("\nCREATING MEDICATION STAGING SCHEMA")
    print("-" * 60)

    create_table_query = text("""
        CREATE TABLE IF NOT EXISTS stg_medication (
            id BIGSERIAL PRIMARY KEY,

            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),

            medication_id VARCHAR(255) NOT NULL,
            status VARCHAR(50) NOT NULL,

            medication_code VARCHAR(100) NOT NULL,
            medication_display TEXT NOT NULL,
            medication_system TEXT NOT NULL,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_stg_medication_source
                UNIQUE (source_resource_id),

            CONSTRAINT uq_stg_medication_id
                UNIQUE (medication_id)
        );
    """)

    indexes = [
        """
        CREATE INDEX IF NOT EXISTS idx_stg_medication_code
        ON stg_medication(medication_code);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_medication_status
        ON stg_medication(status);
        """
    ]

    with engine.begin() as connection:

        connection.execute(create_table_query)

        for index_query in indexes:
            connection.execute(text(index_query))

    print("Created table: stg_medication")
    print("Created indexes: 2")
    print("Medication staging schema created successfully.")


if __name__ == "__main__":
    create_medication_schema()