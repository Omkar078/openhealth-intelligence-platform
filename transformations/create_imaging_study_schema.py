
from sqlalchemy import text

from ingestion.database import engine


def create_imaging_study_schema():

    statements = [

        # Main ImagingStudy table
        """
        CREATE TABLE IF NOT EXISTS stg_imaging_study (
            id BIGSERIAL PRIMARY KEY,
            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),

            imaging_study_id VARCHAR(255) NOT NULL UNIQUE,

            patient_reference TEXT NOT NULL,
            encounter_reference TEXT NOT NULL,

            status VARCHAR(50) NOT NULL,
            started TIMESTAMPTZ NOT NULL,

            location_reference TEXT NULL,
            location_display TEXT NULL,

            identifier JSONB NOT NULL,
            procedure_code JSONB NOT NULL,

            number_of_series INTEGER NOT NULL,
            number_of_instances INTEGER NOT NULL,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_stg_imaging_study_source
                UNIQUE (source_resource_id)
        )
        """,

        # ImagingStudy series table
        """
        CREATE TABLE IF NOT EXISTS stg_imaging_study_series (
            id BIGSERIAL PRIMARY KEY,

            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),

            imaging_study_id VARCHAR(255) NOT NULL
                REFERENCES stg_imaging_study(imaging_study_id),

            series_sequence INTEGER NOT NULL,
            series_uid TEXT NOT NULL,
            series_number INTEGER NULL,
            started TIMESTAMPTZ NULL,

            modality_code VARCHAR(100) NULL,
            modality_system TEXT NULL,
            modality_display TEXT NULL,

            body_site_code VARCHAR(100) NULL,
            body_site_system TEXT NULL,
            body_site_display TEXT NULL,

            number_of_instances INTEGER NOT NULL,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_stg_imaging_study_series
                UNIQUE (imaging_study_id, series_sequence)
        )
        """,

        # ImagingStudy instance table
        """
        CREATE TABLE IF NOT EXISTS stg_imaging_study_instances (
            id BIGSERIAL PRIMARY KEY,

            imaging_study_id VARCHAR(255) NOT NULL
                REFERENCES stg_imaging_study(imaging_study_id),

            series_sequence INTEGER NOT NULL,
            instance_sequence INTEGER NOT NULL,

            instance_uid TEXT NOT NULL,
            instance_number INTEGER NULL,
            instance_title TEXT NULL,

            sop_class JSONB NULL,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_stg_imaging_study_instance
                UNIQUE (
                    imaging_study_id,
                    series_sequence,
                    instance_sequence
                )
        )
        """,

        # Main study indexes
        """
        CREATE INDEX IF NOT EXISTS idx_stg_imaging_study_patient
        ON stg_imaging_study(patient_reference)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_imaging_study_encounter
        ON stg_imaging_study(encounter_reference)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_imaging_study_status
        ON stg_imaging_study(status)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_imaging_study_started
        ON stg_imaging_study(started)
        """,

        # Series indexes
        """
        CREATE INDEX IF NOT EXISTS idx_stg_imaging_series_study
        ON stg_imaging_study_series(imaging_study_id)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_imaging_series_modality
        ON stg_imaging_study_series(modality_code)
        """,

        # Instance indexes
        """
        CREATE INDEX IF NOT EXISTS idx_stg_imaging_instance_study
        ON stg_imaging_study_instances(imaging_study_id)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_imaging_instance_uid
        ON stg_imaging_study_instances(instance_uid)
        """,
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    print("\nIMAGING STUDY STAGING SCHEMA")
    print("=" * 60)
    print("Created or verified tables:")
    print("- stg_imaging_study")
    print("- stg_imaging_study_series")
    print("- stg_imaging_study_instances")
    print("\nIndexes created or verified: 8")
    print("Schema creation completed successfully.")


if __name__ == "__main__":
    create_imaging_study_schema()
