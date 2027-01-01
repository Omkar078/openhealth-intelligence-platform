
from sqlalchemy import text

from ingestion.database import engine


TABLES = [
    """
    CREATE TABLE IF NOT EXISTS stg_document_reference (
        document_reference_id TEXT PRIMARY KEY,
        source_resource_id TEXT NOT NULL UNIQUE,
        status TEXT NOT NULL,
        doc_status TEXT,
        subject_reference TEXT,
        subject_display TEXT,
        custodian_reference TEXT,
        custodian_display TEXT,
        document_date TIMESTAMPTZ,
        context_period_start TIMESTAMPTZ,
        context_period_end TIMESTAMPTZ,
        source_resource JSONB NOT NULL,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    )
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_document_reference_identifiers (
        identifier_id BIGSERIAL PRIMARY KEY,
        document_reference_id TEXT NOT NULL
            REFERENCES stg_document_reference(document_reference_id)
            ON DELETE CASCADE,
        identifier_system TEXT,
        identifier_value TEXT,
        identifier_position INTEGER NOT NULL,
        UNIQUE (document_reference_id, identifier_position)
    )
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_document_reference_type_codings (
        coding_id BIGSERIAL PRIMARY KEY,
        document_reference_id TEXT NOT NULL
            REFERENCES stg_document_reference(document_reference_id)
            ON DELETE CASCADE,
        coding_system TEXT,
        coding_code TEXT,
        coding_display TEXT,
        coding_position INTEGER NOT NULL,
        UNIQUE (document_reference_id, coding_position)
    )
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_document_reference_category_codings (
        coding_id BIGSERIAL PRIMARY KEY,
        document_reference_id TEXT NOT NULL
            REFERENCES stg_document_reference(document_reference_id)
            ON DELETE CASCADE,
        coding_system TEXT,
        coding_code TEXT,
        coding_display TEXT,
        category_position INTEGER NOT NULL,
        coding_position INTEGER NOT NULL,
        UNIQUE (
            document_reference_id,
            category_position,
            coding_position
        )
    )
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_document_reference_authors (
        author_id BIGSERIAL PRIMARY KEY,
        document_reference_id TEXT NOT NULL
            REFERENCES stg_document_reference(document_reference_id)
            ON DELETE CASCADE,
        author_reference TEXT,
        author_display TEXT,
        author_position INTEGER NOT NULL,
        UNIQUE (document_reference_id, author_position)
    )
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_document_reference_contents (
        content_id BIGSERIAL PRIMARY KEY,
        document_reference_id TEXT NOT NULL
            REFERENCES stg_document_reference(document_reference_id)
            ON DELETE CASCADE,
        content_position INTEGER NOT NULL,
        attachment_content_type TEXT,
        attachment_language TEXT,
        attachment_url TEXT,
        attachment_size BIGINT,
        attachment_hash TEXT,
        attachment_title TEXT,
        attachment_creation TIMESTAMPTZ,
        attachment_data TEXT,
        UNIQUE (document_reference_id, content_position)
    )
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_document_reference_format_codings (
        coding_id BIGSERIAL PRIMARY KEY,
        content_id BIGINT NOT NULL
            REFERENCES stg_document_reference_contents(content_id)
            ON DELETE CASCADE,
        coding_system TEXT,
        coding_code TEXT,
        coding_display TEXT,
        coding_position INTEGER NOT NULL,
        UNIQUE (content_id, coding_position)
    )
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_document_reference_context_encounters (
        encounter_id BIGSERIAL PRIMARY KEY,
        document_reference_id TEXT NOT NULL
            REFERENCES stg_document_reference(document_reference_id)
            ON DELETE CASCADE,
        encounter_reference TEXT,
        encounter_display TEXT,
        encounter_position INTEGER NOT NULL,
        UNIQUE (document_reference_id, encounter_position)
    )
    """,

    """
    CREATE TABLE IF NOT EXISTS stg_document_reference_meta_profiles (
        profile_id BIGSERIAL PRIMARY KEY,
        document_reference_id TEXT NOT NULL
            REFERENCES stg_document_reference(document_reference_id)
            ON DELETE CASCADE,
        profile_url TEXT NOT NULL,
        profile_position INTEGER NOT NULL,
        UNIQUE (document_reference_id, profile_position)
    )
    """,
]


INDEXES = [
    """
    CREATE INDEX IF NOT EXISTS idx_stg_doc_ref_subject
    ON stg_document_reference(subject_reference)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_stg_doc_ref_custodian
    ON stg_document_reference(custodian_reference)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_stg_doc_ref_date
    ON stg_document_reference(document_date)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_stg_doc_ref_status
    ON stg_document_reference(status)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_stg_doc_ref_identifier_value
    ON stg_document_reference_identifiers(identifier_value)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_stg_doc_ref_type_code
    ON stg_document_reference_type_codings(coding_code)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_stg_doc_ref_category_code
    ON stg_document_reference_category_codings(coding_code)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_stg_doc_ref_author
    ON stg_document_reference_authors(author_reference)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_stg_doc_ref_encounter
    ON stg_document_reference_context_encounters(encounter_reference)
    """,
]


TABLE_NAMES = [
    "stg_document_reference",
    "stg_document_reference_identifiers",
    "stg_document_reference_type_codings",
    "stg_document_reference_category_codings",
    "stg_document_reference_authors",
    "stg_document_reference_contents",
    "stg_document_reference_format_codings",
    "stg_document_reference_context_encounters",
    "stg_document_reference_meta_profiles",
]


def create_document_reference_schema():
    print("\nDOCUMENTREFERENCE STAGING SCHEMA CREATION")
    print("=" * 70)

    with engine.begin() as connection:

        for statement in TABLES:
            connection.execute(text(statement))

        for statement in INDEXES:
            connection.execute(text(statement))

    print("\nTABLE VERIFICATION")
    print("-" * 70)

    with engine.connect() as connection:

        created_count = 0

        for index, table_name in enumerate(TABLE_NAMES, start=1):

            exists = connection.execute(
                text("SELECT to_regclass(:table_name)"),
                {"table_name": table_name},
            ).scalar_one()

            if exists:
                print(f"PASS {index:02d}: {table_name}")
                created_count += 1
            else:
                print(f"FAIL {index:02d}: {table_name}")

    print("-" * 70)
    print(f"Tables created/verified: {created_count}/{len(TABLE_NAMES)}")

    if created_count != len(TABLE_NAMES):
        raise RuntimeError(
            "One or more DocumentReference staging tables are missing."
        )

    print("\nDocumentReference staging schema is ready.")


if __name__ == "__main__":
    create_document_reference_schema()
