from sqlalchemy import text

from ingestion.database import engine


def create_location_schema():
    create_table_query = """
    CREATE TABLE IF NOT EXISTS stg_location (
        id BIGSERIAL PRIMARY KEY,

        source_resource_id BIGINT NOT NULL
            REFERENCES fhir_resources(id),

        location_id VARCHAR(255) NOT NULL UNIQUE,

        status VARCHAR(50) NOT NULL,
        name TEXT,

        address_line JSONB,
        address_city VARCHAR(255),
        address_state VARCHAR(255),
        address_postal_code VARCHAR(50),
        address_country VARCHAR(100),

        latitude NUMERIC(12, 8),
        longitude NUMERIC(12, 8),

        managing_organization_reference TEXT,
        managing_organization_display TEXT,

        identifiers JSONB NOT NULL DEFAULT '[]'::JSONB,
        telecom JSONB NOT NULL DEFAULT '[]'::JSONB,

        resource JSONB NOT NULL,

        staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

        CONSTRAINT uq_location_source_resource
            UNIQUE (source_resource_id)
    );
    """

    indexes = [
        """
        CREATE INDEX IF NOT EXISTS idx_stg_location_status
        ON stg_location(status);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_location_name
        ON stg_location(name);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_location_city
        ON stg_location(address_city);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_location_state
        ON stg_location(address_state);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_location_coordinates
        ON stg_location(latitude, longitude);
        """
    ]

    with engine.begin() as connection:
        connection.execute(text(create_table_query))

        for index_query in indexes:
            connection.execute(text(index_query))

    print("Location staging schema created successfully.")
    print("\nCREATED TABLE")
    print("------------------------------")
    print("1. stg_location")


if __name__ == "__main__":
    create_location_schema()