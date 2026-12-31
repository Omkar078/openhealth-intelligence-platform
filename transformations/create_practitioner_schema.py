
from sqlalchemy import text

from ingestion.database import engine


def create_practitioner_schema():
    statements = [
        """
        CREATE TABLE IF NOT EXISTS stg_practitioner (
            id BIGSERIAL PRIMARY KEY,
            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),
            practitioner_id VARCHAR(255) NOT NULL UNIQUE,
            active BOOLEAN NOT NULL,
            gender VARCHAR(30) NOT NULL,
            resource JSONB NOT NULL,
            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (source_resource_id)
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_names (
            id BIGSERIAL PRIMARY KEY,
            practitioner_id VARCHAR(255) NOT NULL
                REFERENCES stg_practitioner(practitioner_id)
                ON DELETE CASCADE,
            name_sequence INTEGER NOT NULL,
            prefix JSONB NOT NULL DEFAULT '[]'::jsonb,
            given JSONB NOT NULL DEFAULT '[]'::jsonb,
            family TEXT,
            UNIQUE (practitioner_id, name_sequence)
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_addresses (
            id BIGSERIAL PRIMARY KEY,
            practitioner_id VARCHAR(255) NOT NULL
                REFERENCES stg_practitioner(practitioner_id)
                ON DELETE CASCADE,
            address_sequence INTEGER NOT NULL,
            address_lines JSONB NOT NULL DEFAULT '[]'::jsonb,
            city TEXT,
            state TEXT,
            postal_code TEXT,
            country TEXT,
            address_type VARCHAR(50),
            UNIQUE (practitioner_id, address_sequence)
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_telecom (
            id BIGSERIAL PRIMARY KEY,
            practitioner_id VARCHAR(255) NOT NULL
                REFERENCES stg_practitioner(practitioner_id)
                ON DELETE CASCADE,
            telecom_sequence INTEGER NOT NULL,
            system VARCHAR(50),
            value TEXT,
            use VARCHAR(50),
            UNIQUE (practitioner_id, telecom_sequence)
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_identifiers (
            id BIGSERIAL PRIMARY KEY,
            practitioner_id VARCHAR(255) NOT NULL
                REFERENCES stg_practitioner(practitioner_id)
                ON DELETE CASCADE,
            identifier_sequence INTEGER NOT NULL,
            identifier_system TEXT,
            identifier_value TEXT NOT NULL,
            UNIQUE (practitioner_id, identifier_sequence)
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_extensions (
            id BIGSERIAL PRIMARY KEY,
            practitioner_id VARCHAR(255) NOT NULL
                REFERENCES stg_practitioner(practitioner_id)
                ON DELETE CASCADE,
            extension_sequence INTEGER NOT NULL,
            extension_url TEXT NOT NULL,
            value_integer INTEGER,
            UNIQUE (practitioner_id, extension_sequence)
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_telecom_extensions (
            id BIGSERIAL PRIMARY KEY,
            practitioner_telecom_id BIGINT NOT NULL
                REFERENCES stg_practitioner_telecom(id)
                ON DELETE CASCADE,
            extension_sequence INTEGER NOT NULL,
            extension_url TEXT NOT NULL,
            value_boolean BOOLEAN,
            UNIQUE (practitioner_telecom_id, extension_sequence)
        )
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_practitioner_gender
        ON stg_practitioner(gender)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_practitioner_active
        ON stg_practitioner(active)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_practitioner_name_family
        ON stg_practitioner_names(family)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_practitioner_address_city
        ON stg_practitioner_addresses(city)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_practitioner_identifier_value
        ON stg_practitioner_identifiers(identifier_value)
        """
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    print("\nPractitioner staging schema created successfully.")
    print("\nCREATED TABLES")
    print("-" * 40)

    tables = [
        "stg_practitioner",
        "stg_practitioner_names",
        "stg_practitioner_addresses",
        "stg_practitioner_telecom",
        "stg_practitioner_identifiers",
        "stg_practitioner_extensions",
        "stg_practitioner_telecom_extensions",
    ]

    for index, table in enumerate(tables, start=1):
        print(f"{index}. {table}")


if __name__ == "__main__":
    create_practitioner_schema()
