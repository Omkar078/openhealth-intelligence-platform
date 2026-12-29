
from sqlalchemy import text
from ingestion.database import engine


CREATE_TABLE = text("""
    CREATE TABLE IF NOT EXISTS stg_observation_components (
        id BIGSERIAL PRIMARY KEY,

        source_resource_id BIGINT NOT NULL
            REFERENCES fhir_resources(id),

        observation_id VARCHAR(255) NOT NULL,
        component_sequence INTEGER NOT NULL,

        component_code VARCHAR(100),
        component_display TEXT,

        value_quantity NUMERIC,
        value_unit VARCHAR(100),

        value_string TEXT,

        value_code VARCHAR(100),
        value_display TEXT,

        resource JSONB NOT NULL,

        staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

        UNIQUE (source_resource_id, component_sequence)
    );
""")


CREATE_INDEXES = [
    """
    CREATE INDEX IF NOT EXISTS idx_obs_components_code
    ON stg_observation_components(component_code);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_obs_components_observation
    ON stg_observation_components(observation_id);
    """
]


def create_observation_components_schema():
    print("\nCREATING OBSERVATION COMPONENT SCHEMA")
    print("-------------------------------------")

    with engine.begin() as connection:
        connection.execute(CREATE_TABLE)

        for statement in CREATE_INDEXES:
            connection.execute(text(statement))

    print("Observation component staging table created successfully.")


if __name__ == "__main__":
    create_observation_components_schema()
