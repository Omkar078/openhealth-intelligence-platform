from sqlalchemy import text

from ingestion.database import engine


def create_immunization_schema():

    print("\nCREATING IMMUNIZATION STAGING SCHEMA")
    print("-" * 60)

    create_table_query = text("""
        CREATE TABLE IF NOT EXISTS stg_immunization (
            id BIGSERIAL PRIMARY KEY,

            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),

            immunization_id VARCHAR(255) NOT NULL,
            patient_reference VARCHAR(255) NOT NULL,
            encounter_reference VARCHAR(255) NOT NULL,

            status VARCHAR(50) NOT NULL,

            vaccine_code VARCHAR(100) NOT NULL,
            vaccine_display TEXT NOT NULL,
            vaccine_system TEXT NOT NULL,

            occurrence_datetime TIMESTAMPTZ NOT NULL,
            primary_source BOOLEAN NOT NULL,

            location_reference TEXT NOT NULL,
            location_display TEXT NOT NULL,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_stg_immunization_source
                UNIQUE (source_resource_id),

            CONSTRAINT uq_stg_immunization_id
                UNIQUE (immunization_id)
        );
    """)

    indexes = [
        """
        CREATE INDEX IF NOT EXISTS idx_stg_immunization_patient
        ON stg_immunization(patient_reference);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_immunization_encounter
        ON stg_immunization(encounter_reference);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_immunization_vaccine_code
        ON stg_immunization(vaccine_code);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_immunization_occurrence
        ON stg_immunization(occurrence_datetime);
        """
    ]

    with engine.begin() as connection:

        connection.execute(create_table_query)

        for index_query in indexes:
            connection.execute(text(index_query))

    print("Created table: stg_immunization")
    print("Created indexes: 4")
    print("Immunization staging schema created successfully.")


if __name__ == "__main__":
    create_immunization_schema()