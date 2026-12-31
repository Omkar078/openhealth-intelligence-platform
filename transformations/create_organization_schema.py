
from sqlalchemy import text

from ingestion.database import engine


def create_organization_schema():

    statements = [

        """
        CREATE TABLE IF NOT EXISTS stg_organization (
            organization_id TEXT PRIMARY KEY,
            source_resource_id TEXT NOT NULL UNIQUE,
            active BOOLEAN,
            name TEXT,
            source_resource JSONB NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_organization_identifiers (
            identifier_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            organization_id TEXT NOT NULL
                REFERENCES stg_organization(organization_id)
                ON DELETE CASCADE,
            identifier_system TEXT,
            identifier_value TEXT,
            UNIQUE (organization_id, identifier_system, identifier_value)
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_organization_type_codings (
            type_coding_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            organization_id TEXT NOT NULL
                REFERENCES stg_organization(organization_id)
                ON DELETE CASCADE,
            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_organization_addresses (
            address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            organization_id TEXT NOT NULL
                REFERENCES stg_organization(organization_id)
                ON DELETE CASCADE,
            address_use TEXT,
            address_type TEXT,
            address_text TEXT,
            address_lines JSONB,
            city TEXT,
            district TEXT,
            state TEXT,
            postal_code TEXT,
            country TEXT
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_organization_telecom (
            telecom_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            organization_id TEXT NOT NULL
                REFERENCES stg_organization(organization_id)
                ON DELETE CASCADE,
            telecom_system TEXT,
            telecom_value TEXT,
            telecom_use TEXT,
            rank INTEGER
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS stg_organization_extensions (
            extension_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            organization_id TEXT NOT NULL
                REFERENCES stg_organization(organization_id)
                ON DELETE CASCADE,
            extension_url TEXT NOT NULL,
            value_type TEXT,
            value_integer BIGINT,
            value_string TEXT,
            value_boolean BOOLEAN,
            value_decimal NUMERIC,
            value_code TEXT,
            value_date DATE,
            value_datetime TIMESTAMP WITH TIME ZONE,
            source_extension JSONB NOT NULL
        )
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_organization_name
        ON stg_organization(name)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_organization_identifier_value
        ON stg_organization_identifiers(identifier_value)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_organization_address_city
        ON stg_organization_addresses(city)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_organization_extension_url
        ON stg_organization_extensions(extension_url)
        """
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    print("\nORGANIZATION STAGING SCHEMA")
    print("=" * 60)
    print("Schema created successfully.")

    print("\nCREATED TABLES")
    print("-" * 60)

    tables = [
        "stg_organization",
        "stg_organization_identifiers",
        "stg_organization_type_codings",
        "stg_organization_addresses",
        "stg_organization_telecom",
        "stg_organization_extensions",
    ]

    with engine.connect() as connection:
        for index, table in enumerate(tables, start=1):
            exists = connection.execute(
                text("""
                    SELECT EXISTS (
                        SELECT 1
                        FROM information_schema.tables
                        WHERE table_schema = 'public'
                        AND table_name = :table_name
                    )
                """),
                {"table_name": table}
            ).scalar_one()

            status = "CREATED" if exists else "MISSING"
            print(f"{index}. {table}: {status}")


if __name__ == "__main__":
    create_organization_schema()
