
from sqlalchemy import text

from ingestion.database import engine


def create_diagnostic_report_schema():
    statements = [
        """
        CREATE TABLE IF NOT EXISTS stg_diagnostic_report (
            id BIGSERIAL PRIMARY KEY,
            source_resource_id BIGINT NOT NULL UNIQUE
                REFERENCES fhir_resources(id),

            diagnostic_report_id VARCHAR(255) NOT NULL,
            patient_reference TEXT NOT NULL,
            encounter_reference TEXT NOT NULL,

            status VARCHAR(50) NOT NULL,

            code_text TEXT,

            effective_datetime TIMESTAMPTZ NOT NULL,
            issued TIMESTAMPTZ NOT NULL,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_diagnostic_report_codings (
            id BIGSERIAL PRIMARY KEY,

            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),

            diagnostic_report_id VARCHAR(255) NOT NULL,

            coding_sequence INTEGER NOT NULL,

            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,

            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_diagnostic_report_coding
                UNIQUE (source_resource_id, coding_sequence)
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_diagnostic_report_results (
            id BIGSERIAL PRIMARY KEY,

            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),

            diagnostic_report_id VARCHAR(255) NOT NULL,

            result_sequence INTEGER NOT NULL,

            observation_reference TEXT NOT NULL,

            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_diagnostic_report_result
                UNIQUE (source_resource_id, result_sequence)
        )
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_diagnostic_report_patient
        ON stg_diagnostic_report(patient_reference)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_diagnostic_report_encounter
        ON stg_diagnostic_report(encounter_reference)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_diagnostic_report_status
        ON stg_diagnostic_report(status)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_diagnostic_report_coding
        ON stg_diagnostic_report_codings(coding_code)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_diagnostic_report_result
        ON stg_diagnostic_report_results(observation_reference)
        """
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    print("\nDIAGNOSTIC REPORT STAGING SCHEMA")
    print("--------------------------------")
    print("Created or verified:")
    print("- stg_diagnostic_report")
    print("- stg_diagnostic_report_codings")
    print("- stg_diagnostic_report_results")
    print("\nIndexes created or verified.")
    print("Status: PASS")


if __name__ == "__main__":
    create_diagnostic_report_schema()

