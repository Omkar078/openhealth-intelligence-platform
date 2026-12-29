
from sqlalchemy import text

from ingestion.database import engine


def create_allergy_intolerance_schema():

    statements = [
        """
        CREATE TABLE IF NOT EXISTS stg_allergy_intolerance (
            id BIGSERIAL PRIMARY KEY,
            source_resource_id BIGINT NOT NULL UNIQUE
                REFERENCES fhir_resources(id),
            allergy_id VARCHAR(255) NOT NULL,
            patient_reference TEXT NOT NULL,
            clinical_status VARCHAR(100),
            verification_status VARCHAR(100),
            allergy_type VARCHAR(50),
            category VARCHAR(100),
            criticality VARCHAR(50),
            allergen_code VARCHAR(255),
            allergen_display TEXT,
            allergen_system TEXT,
            recorded_date TIMESTAMPTZ,
            onset_datetime TIMESTAMPTZ,
            resource JSONB NOT NULL,
            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        );
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_allergy_reactions (
            id BIGSERIAL PRIMARY KEY,
            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),
            allergy_id VARCHAR(255) NOT NULL,
            reaction_sequence INTEGER NOT NULL,
            severity VARCHAR(50),
            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (source_resource_id, reaction_sequence)
        );
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_allergy_manifestations (
            id BIGSERIAL PRIMARY KEY,
            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),
            allergy_id VARCHAR(255) NOT NULL,
            reaction_sequence INTEGER NOT NULL,
            manifestation_sequence INTEGER NOT NULL,
            manifestation_code VARCHAR(255),
            manifestation_display TEXT,
            manifestation_system TEXT,
            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (
                source_resource_id,
                reaction_sequence,
                manifestation_sequence
            )
        );
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_allergy_patient
        ON stg_allergy_intolerance(patient_reference);
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_allergy_code
        ON stg_allergy_intolerance(allergen_code);
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_allergy_category
        ON stg_allergy_intolerance(category);
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_allergy_reaction_allergy
        ON stg_allergy_reactions(allergy_id);
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_allergy_manifestation_allergy
        ON stg_allergy_manifestations(allergy_id);
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_allergy_manifestation_code
        ON stg_allergy_manifestations(manifestation_code);
        """,
    ]

    print("\nCREATING ALLERGY INTOLERANCE STAGING SCHEMA")
    print("-------------------------------------------")

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    print("Created or verified:")
    print("- stg_allergy_intolerance")
    print("- stg_allergy_reactions")
    print("- stg_allergy_manifestations")
    print("\nIndexes created or verified.")
    print("Status: PASS")


if __name__ == "__main__":
    create_allergy_intolerance_schema()
