
from sqlalchemy import text

from ingestion.database import engine


CREATE_TABLES = [
    """
    CREATE TABLE IF NOT EXISTS fhir_bundles (
        id BIGSERIAL PRIMARY KEY,
        bundle_identifier VARCHAR(255),
        bundle_type VARCHAR(50),
        source_file VARCHAR(500) NOT NULL UNIQUE,
        resource_count INTEGER NOT NULL DEFAULT 0,
        patient_count INTEGER NOT NULL DEFAULT 0,
        ingested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS fhir_resources (
        id BIGSERIAL PRIMARY KEY,
        bundle_id BIGINT NOT NULL
            REFERENCES fhir_bundles(id) ON DELETE CASCADE,
        resource_type VARCHAR(100) NOT NULL,
        resource_id VARCHAR(255) NOT NULL,
        patient_reference VARCHAR(255),
        resource JSONB NOT NULL,
        ingested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (bundle_id, resource_type, resource_id)
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_fhir_resources_type
    ON fhir_resources(resource_type);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_fhir_resources_patient
    ON fhir_resources(patient_reference);
    """
]


# Database migrations for existing installations
ALTER_TABLES = [
    """
    ALTER TABLE fhir_resources
    ADD COLUMN IF NOT EXISTS full_url TEXT;
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_fhir_resources_full_url
    ON fhir_resources(bundle_id, full_url);
    """
]


def create_schema():
    with engine.begin() as connection:
        # Create tables and indexes
        for statement in CREATE_TABLES:
            connection.execute(text(statement))

        # Apply migrations
        for statement in ALTER_TABLES:
            connection.execute(text(statement))

    print("FHIR database schema created successfully.")


if __name__ == "__main__":
    create_schema()
