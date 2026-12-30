
from sqlalchemy import text

from ingestion.database import engine


def create_medication_administration_schema():
    create_table_query = text("""
        CREATE TABLE IF NOT EXISTS stg_medication_administration (
            id BIGSERIAL PRIMARY KEY,

            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),

            medication_administration_id VARCHAR(255) NOT NULL UNIQUE,

            patient_reference TEXT NOT NULL,
            context_reference TEXT NOT NULL,

            status VARCHAR(50) NOT NULL,

            medication_code VARCHAR(100) NOT NULL,
            medication_display TEXT NOT NULL,
            medication_system TEXT NOT NULL,

            effective_datetime TIMESTAMPTZ NOT NULL,

            reason_reference TEXT,
            reason_code VARCHAR(100),
            reason_display TEXT,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_medication_administration_source
                UNIQUE (source_resource_id)
        );
    """)

    indexes = [
        """
        CREATE INDEX IF NOT EXISTS idx_stg_med_admin_patient
        ON stg_medication_administration(patient_reference);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_med_admin_context
        ON stg_medication_administration(context_reference);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_med_admin_medication
        ON stg_medication_administration(medication_code);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_med_admin_effective_date
        ON stg_medication_administration(effective_datetime);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_med_admin_reason_code
        ON stg_medication_administration(reason_code);
        """,
    ]

    with engine.begin() as connection:
        connection.execute(create_table_query)

        for index_query in indexes:
            connection.execute(text(index_query))

    print("MedicationAdministration staging schema created successfully.")

    with engine.connect() as connection:
        result = connection.execute(text("""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_name = 'stg_medication_administration'
            ORDER BY ordinal_position;
        """))

        print("\nSTAGING TABLE STRUCTURE")
        print("-" * 65)

        for row in result:
            print(
                f"{row.column_name:<35} "
                f"{row.data_type:<20} "
                f"Nullable: {row.is_nullable}"
            )


if __name__ == "__main__":
    create_medication_administration_schema()
