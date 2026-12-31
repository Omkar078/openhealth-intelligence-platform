
from sqlalchemy import text

from ingestion.database import engine


TABLES = [
    """
    CREATE TABLE IF NOT EXISTS stg_claim (
        claim_id TEXT PRIMARY KEY,
        source_resource_id TEXT NOT NULL UNIQUE,
        status TEXT,
        use_type TEXT,
        patient_reference TEXT,
        patient_display TEXT,
        provider_reference TEXT,
        provider_display TEXT,
        insurer_reference TEXT,
        insurer_display TEXT,
        facility_reference TEXT,
        facility_display TEXT,
        prescription_reference TEXT,
        prescription_display TEXT,
        created TIMESTAMPTZ,
        billable_period_start TIMESTAMPTZ,
        billable_period_end TIMESTAMPTZ,
        total_value NUMERIC(18,4),
        total_currency TEXT,
        source_resource JSONB NOT NULL,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_claim_type_codings (
        coding_id BIGSERIAL PRIMARY KEY,
        claim_id TEXT NOT NULL REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
        coding_category TEXT NOT NULL,
        coding_system TEXT,
        coding_code TEXT,
        coding_display TEXT,
        coding_position INTEGER NOT NULL,
        UNIQUE (claim_id, coding_category, coding_position)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_claim_items (
        claim_item_id BIGSERIAL PRIMARY KEY,
        claim_id TEXT NOT NULL REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
        sequence INTEGER NOT NULL,
        product_or_service_text TEXT,
        net_value NUMERIC(18,4),
        net_currency TEXT,
        quantity_value NUMERIC(18,4),
        quantity_unit TEXT,
        unit_price_value NUMERIC(18,4),
        unit_price_currency TEXT,
        source_item JSONB NOT NULL,
        UNIQUE (claim_id, sequence)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_claim_item_codings (
        item_coding_id BIGSERIAL PRIMARY KEY,
        claim_id TEXT NOT NULL,
        item_sequence INTEGER NOT NULL,
        coding_system TEXT,
        coding_code TEXT,
        coding_display TEXT,
        coding_position INTEGER NOT NULL,
        FOREIGN KEY (claim_id, item_sequence)
            REFERENCES stg_claim_items(claim_id, sequence)
            ON DELETE CASCADE,
        UNIQUE (claim_id, item_sequence, coding_position)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_claim_diagnoses (
        diagnosis_id BIGSERIAL PRIMARY KEY,
        claim_id TEXT NOT NULL REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
        sequence INTEGER NOT NULL,
        diagnosis_reference TEXT,
        diagnosis_display TEXT,
        diagnosis_code_text TEXT,
        source_diagnosis JSONB NOT NULL,
        UNIQUE (claim_id, sequence)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_claim_procedures (
        claim_procedure_id BIGSERIAL PRIMARY KEY,
        claim_id TEXT NOT NULL REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
        sequence INTEGER NOT NULL,
        procedure_reference TEXT,
        procedure_display TEXT,
        procedure_code_text TEXT,
        source_procedure JSONB NOT NULL,
        UNIQUE (claim_id, sequence)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_claim_supporting_info (
        supporting_info_id BIGSERIAL PRIMARY KEY,
        claim_id TEXT NOT NULL REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
        sequence INTEGER NOT NULL,
        category_text TEXT,
        value_reference TEXT,
        value_string TEXT,
        value_boolean BOOLEAN,
        value_quantity NUMERIC(18,4),
        value_date DATE,
        value_datetime TIMESTAMPTZ,
        source_supporting_info JSONB NOT NULL,
        UNIQUE (claim_id, sequence)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_claim_insurance (
        insurance_id BIGSERIAL PRIMARY KEY,
        claim_id TEXT NOT NULL REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
        sequence INTEGER NOT NULL,
        focal BOOLEAN,
        coverage_reference TEXT,
        coverage_display TEXT,
        business_arrangement TEXT,
        source_insurance JSONB NOT NULL,
        UNIQUE (claim_id, sequence)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_claim_item_encounters (
        item_encounter_id BIGSERIAL PRIMARY KEY,
        claim_id TEXT NOT NULL,
        item_sequence INTEGER NOT NULL,
        encounter_position INTEGER NOT NULL,
        encounter_reference TEXT,
        encounter_display TEXT,
        FOREIGN KEY (claim_id, item_sequence)
            REFERENCES stg_claim_items(claim_id, sequence)
            ON DELETE CASCADE,
        UNIQUE (claim_id, item_sequence, encounter_position)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_claim_item_procedure_sequences (
        item_procedure_sequence_id BIGSERIAL PRIMARY KEY,
        claim_id TEXT NOT NULL,
        item_sequence INTEGER NOT NULL,
        procedure_sequence INTEGER NOT NULL,
        FOREIGN KEY (claim_id, item_sequence)
            REFERENCES stg_claim_items(claim_id, sequence)
            ON DELETE CASCADE,
        UNIQUE (claim_id, item_sequence, procedure_sequence)
    )
    """,
]


INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_patient ON stg_claim(patient_reference)",
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_provider ON stg_claim(provider_reference)",
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_facility ON stg_claim(facility_reference)",
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_created ON stg_claim(created)",
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_status ON stg_claim(status)",
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_items_claim ON stg_claim_items(claim_id)",
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_item_codings_code ON stg_claim_item_codings(coding_code)",
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_diagnoses_claim ON stg_claim_diagnoses(claim_id)",
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_procedures_claim ON stg_claim_procedures(claim_id)",
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_supporting_claim ON stg_claim_supporting_info(claim_id)",
    "CREATE INDEX IF NOT EXISTS idx_stg_claim_insurance_claim ON stg_claim_insurance(claim_id)",
]


def create_claim_schema():

    table_names = [
        "stg_claim",
        "stg_claim_type_codings",
        "stg_claim_items",
        "stg_claim_item_codings",
        "stg_claim_diagnoses",
        "stg_claim_procedures",
        "stg_claim_supporting_info",
        "stg_claim_insurance",
        "stg_claim_item_encounters",
        "stg_claim_item_procedure_sequences",
    ]

    print("\nCLAIM STAGING SCHEMA CREATION")
    print("=" * 70)

    with engine.begin() as connection:

        for statement in TABLES:
            connection.execute(text(statement))

        for statement in INDEXES:
            connection.execute(text(statement))

        print("\nTABLE VERIFICATION")
        print("-" * 70)

        created_count = 0

        for table in table_names:

            exists = connection.execute(
                text("SELECT to_regclass(:table_name)"),
                {"table_name": table},
            ).scalar_one()

            if exists:
                print(f"PASS: {table}")
                created_count += 1
            else:
                print(f"FAIL: {table}")

    print("-" * 70)
    print(f"Tables created/verified: {created_count}/{len(table_names)}")

    if created_count != len(table_names):
        raise RuntimeError("One or more Claim staging tables are missing.")

    print("\nClaim staging schema is ready.")


if __name__ == "__main__":
    create_claim_schema()
