
from sqlalchemy import text

from ingestion.database import engine


def create_practitioner_role_schema():

    statements = [

        # 1. Main PractitionerRole table
        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_role (
            id BIGSERIAL PRIMARY KEY,
            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),
            practitioner_role_id VARCHAR(255) NOT NULL UNIQUE,
            resource JSONB NOT NULL,
            staged_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (source_resource_id)
        )
        """,

        # 2. Role classification codes
        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_role_codes (
            id BIGSERIAL PRIMARY KEY,
            practitioner_role_id VARCHAR(255) NOT NULL
                REFERENCES stg_practitioner_role(practitioner_role_id)
                ON DELETE CASCADE,
            code_sequence INTEGER NOT NULL,
            coding_sequence INTEGER NOT NULL,
            code TEXT,
            display TEXT,
            system TEXT,
            concept_text TEXT,
            UNIQUE (
                practitioner_role_id,
                code_sequence,
                coding_sequence
            )
        )
        """,

        # 3. Specialty classifications
        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_role_specialties (
            id BIGSERIAL PRIMARY KEY,
            practitioner_role_id VARCHAR(255) NOT NULL
                REFERENCES stg_practitioner_role(practitioner_role_id)
                ON DELETE CASCADE,
            specialty_sequence INTEGER NOT NULL,
            coding_sequence INTEGER NOT NULL,
            code TEXT,
            display TEXT,
            system TEXT,
            concept_text TEXT,
            UNIQUE (
                practitioner_role_id,
                specialty_sequence,
                coding_sequence
            )
        )
        """,

        # 4. Location references
        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_role_locations (
            id BIGSERIAL PRIMARY KEY,
            practitioner_role_id VARCHAR(255) NOT NULL
                REFERENCES stg_practitioner_role(practitioner_role_id)
                ON DELETE CASCADE,
            location_sequence INTEGER NOT NULL,
            reference_system TEXT,
            reference_value TEXT,
            display TEXT,
            UNIQUE (
                practitioner_role_id,
                location_sequence
            )
        )
        """,

        # 5. Telecom entries
        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_role_telecom (
            id BIGSERIAL PRIMARY KEY,
            practitioner_role_id VARCHAR(255) NOT NULL
                REFERENCES stg_practitioner_role(practitioner_role_id)
                ON DELETE CASCADE,
            telecom_sequence INTEGER NOT NULL,
            system VARCHAR(50),
            value TEXT,
            telecom_use VARCHAR(50),
            UNIQUE (
                practitioner_role_id,
                telecom_sequence
            )
        )
        """,

        # 6. Telecom extensions
        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_role_telecom_extensions (
            id BIGSERIAL PRIMARY KEY,
            telecom_id BIGINT NOT NULL
                REFERENCES stg_practitioner_role_telecom(id)
                ON DELETE CASCADE,
            extension_sequence INTEGER NOT NULL,
            extension_url TEXT NOT NULL,
            value_boolean BOOLEAN,
            UNIQUE (
                telecom_id,
                extension_sequence
            )
        )
        """,

        # 7. Practitioner identifier reference
        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_role_practitioners (
            id BIGSERIAL PRIMARY KEY,
            practitioner_role_id VARCHAR(255) NOT NULL UNIQUE
                REFERENCES stg_practitioner_role(practitioner_role_id)
                ON DELETE CASCADE,
            reference_system TEXT NOT NULL,
            reference_value TEXT NOT NULL,
            display TEXT,
            UNIQUE (
                reference_system,
                reference_value
            )
        )
        """,

        # 8. Organization identifier reference
        """
        CREATE TABLE IF NOT EXISTS stg_practitioner_role_organizations (
            id BIGSERIAL PRIMARY KEY,
            practitioner_role_id VARCHAR(255) NOT NULL UNIQUE
                REFERENCES stg_practitioner_role(practitioner_role_id)
                ON DELETE CASCADE,
            reference_system TEXT NOT NULL,
            reference_value TEXT NOT NULL,
            display TEXT,
            UNIQUE (
                reference_system,
                reference_value
            )
        )
        """,

        # Indexes
        """
        CREATE INDEX IF NOT EXISTS
        idx_stg_practitioner_role_code
        ON stg_practitioner_role_codes(code)
        """,

        """
        CREATE INDEX IF NOT EXISTS
        idx_stg_practitioner_role_specialty
        ON stg_practitioner_role_specialties(code)
        """,

        """
        CREATE INDEX IF NOT EXISTS
        idx_stg_practitioner_role_location
        ON stg_practitioner_role_locations(reference_value)
        """,

        """
        CREATE INDEX IF NOT EXISTS
        idx_stg_practitioner_role_telecom_system
        ON stg_practitioner_role_telecom(system)
        """,

        """
        CREATE INDEX IF NOT EXISTS
        idx_stg_practitioner_role_practitioner
        ON stg_practitioner_role_practitioners(reference_value)
        """,

        """
        CREATE INDEX IF NOT EXISTS
        idx_stg_practitioner_role_organization
        ON stg_practitioner_role_organizations(reference_value)
        """,
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    print("\nPractitionerRole staging schema created successfully.")
    print("\nCREATED TABLES")
    print("-" * 45)

    tables = [
        "stg_practitioner_role",
        "stg_practitioner_role_codes",
        "stg_practitioner_role_specialties",
        "stg_practitioner_role_locations",
        "stg_practitioner_role_telecom",
        "stg_practitioner_role_telecom_extensions",
        "stg_practitioner_role_practitioners",
        "stg_practitioner_role_organizations",
    ]

    for index, table in enumerate(tables, start=1):
        print(f"{index}. {table}")


if __name__ == "__main__":
    create_practitioner_role_schema()
