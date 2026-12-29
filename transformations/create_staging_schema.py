from sqlalchemy import text

from ingestion.database import engine


CREATE_STAGING_TABLES = [

    """
    CREATE TABLE IF NOT EXISTS stg_patient (
        id BIGSERIAL PRIMARY KEY,
        source_resource_id BIGINT NOT NULL UNIQUE
            REFERENCES fhir_resources(id),
        patient_id VARCHAR(255) NOT NULL,
        gender VARCHAR(50),
        birth_date DATE,
        deceased BOOLEAN,
        resource JSONB NOT NULL,
        staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_encounter (
        id BIGSERIAL PRIMARY KEY,
        source_resource_id BIGINT NOT NULL UNIQUE
            REFERENCES fhir_resources(id),
        encounter_id VARCHAR(255) NOT NULL,
        patient_reference VARCHAR(255),
        status VARCHAR(50),
        encounter_class VARCHAR(100),
        start_datetime TIMESTAMPTZ,
        end_datetime TIMESTAMPTZ,
        resource JSONB NOT NULL,
        staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_condition (
        id BIGSERIAL PRIMARY KEY,
        source_resource_id BIGINT NOT NULL UNIQUE
            REFERENCES fhir_resources(id),
        condition_id VARCHAR(255) NOT NULL,
        patient_reference VARCHAR(255),
        clinical_status VARCHAR(100),
        verification_status VARCHAR(100),
        condition_code VARCHAR(100),
        condition_display TEXT,
        onset_datetime TIMESTAMPTZ,
        resource JSONB NOT NULL,
        staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_observation (
        id BIGSERIAL PRIMARY KEY,
        source_resource_id BIGINT NOT NULL UNIQUE
            REFERENCES fhir_resources(id),
        observation_id VARCHAR(255) NOT NULL,
        patient_reference VARCHAR(255),
        status VARCHAR(50),
        category TEXT,
        observation_code VARCHAR(100),
        observation_display TEXT,
        value_quantity NUMERIC,
        value_unit VARCHAR(100),
        value_string TEXT,
        effective_datetime TIMESTAMPTZ,
        resource JSONB NOT NULL,
        staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_medication_request (
        id BIGSERIAL PRIMARY KEY,
        source_resource_id BIGINT NOT NULL UNIQUE
            REFERENCES fhir_resources(id),
        medication_request_id VARCHAR(255) NOT NULL,
        patient_reference VARCHAR(255),
        status VARCHAR(50),
        intent VARCHAR(50),
        medication_code VARCHAR(100),
        medication_display TEXT,
        authored_on TIMESTAMPTZ,
        resource JSONB NOT NULL,
        staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_procedure (
        id BIGSERIAL PRIMARY KEY,
        source_resource_id BIGINT NOT NULL UNIQUE
            REFERENCES fhir_resources(id),
        procedure_id VARCHAR(255) NOT NULL,
        patient_reference VARCHAR(255),
        status VARCHAR(50),
        procedure_code VARCHAR(100),
        procedure_display TEXT,
        performed_datetime TIMESTAMPTZ,
        resource JSONB NOT NULL,
        staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
    """
]


def create_staging_schema():

    print("\nCREATING FHIR STAGING SCHEMA")
    print("----------------------------")

    with engine.begin() as connection:
        for statement in CREATE_STAGING_TABLES:
            connection.execute(text(statement))

    print("Staging schema created successfully.")

    with engine.connect() as connection:
        result = connection.execute(text("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name LIKE 'stg_%'
            ORDER BY table_name;
        """))

        tables = result.fetchall()

        for row in tables:
            print(f"Created: {row.table_name}")

        print(f"\nTotal staging tables: {len(tables)}")


if __name__ == "__main__":
    create_staging_schema()
