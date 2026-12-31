
from sqlalchemy import text

from ingestion.database import engine


def create_claim_schema():

    statements = [

        # 1. Main Claim table
        """
        CREATE TABLE IF NOT EXISTS stg_claim (
            claim_id TEXT PRIMARY KEY,
            source_resource_id TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL,
            use_type TEXT NOT NULL,
            patient_reference TEXT NOT NULL,
            patient_display TEXT,
            provider_reference TEXT NOT NULL,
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
            total_value NUMERIC(18, 4),
            total_currency TEXT,
            source_resource JSONB NOT NULL,
            created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_stg_claim_source
                UNIQUE (source_resource_id)
        )
        """,

        # 2. Claim type and priority codings
        """
        CREATE TABLE IF NOT EXISTS stg_claim_type_codings (
            coding_id BIGSERIAL PRIMARY KEY,
            claim_id TEXT NOT NULL
                REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
            coding_category TEXT NOT NULL,
            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,
            coding_position INTEGER NOT NULL,

            CONSTRAINT uq_claim_coding_position
                UNIQUE (claim_id, coding_category, coding_position)
        )
        """,

        # 3. Claim items
        """
        CREATE TABLE IF NOT EXISTS stg_claim_items (
            claim_item_id BIGSERIAL PRIMARY KEY,
            claim_id TEXT NOT NULL
                REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
            sequence INTEGER NOT NULL,
            product_or_service_text TEXT,
            net_value NUMERIC(18, 4),
            net_currency TEXT,
            quantity_value NUMERIC(18, 4),
            quantity_unit TEXT,
            unit_price_value NUMERIC(18, 4),
            unit_price_currency TEXT,
            source_item JSONB NOT NULL,

            CONSTRAINT uq_claim_item_sequence
                UNIQUE (claim_id, sequence)
        )
        """,

        # 4. Item product/service codings
        """
        CREATE TABLE IF NOT EXISTS stg_claim_item_codings (
            item_coding_id BIGSERIAL PRIMARY KEY,
            claim_id TEXT NOT NULL,
            item_sequence INTEGER NOT NULL,
            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,
            coding_position INTEGER NOT NULL,

            CONSTRAINT fk_claim_item_coding
                FOREIGN KEY (claim_id, item_sequence)
                REFERENCES stg_claim_items(claim_id, sequence)
                ON DELETE CASCADE,

            CONSTRAINT uq_claim_item_coding_position
                UNIQUE (claim_id, item_sequence, coding_position)
        )
        """,

        # 5. Claim diagnoses
        """
        CREATE TABLE IF NOT EXISTS stg_claim_diagnoses (
            diagnosis_id BIGSERIAL PRIMARY KEY,
            claim_id TEXT NOT NULL
                REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
            sequence INTEGER NOT NULL,
            diagnosis_reference TEXT,
            diagnosis_display TEXT,
            diagnosis_code_text TEXT,
            source_diagnosis JSONB NOT NULL,

            CONSTRAINT uq_claim_diagnosis_sequence
                UNIQUE (claim_id, sequence)
        )
        """,

        # 6. Claim procedures
        """
        CREATE TABLE IF NOT EXISTS stg_claim_procedures (
            claim_procedure_id BIGSERIAL PRIMARY KEY,
            claim_id TEXT NOT NULL
                REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
            sequence INTEGER NOT NULL,
            procedure_reference TEXT,
            procedure_display TEXT,
            procedure_code_text TEXT,
            source_procedure JSONB NOT NULL,

            CONSTRAINT uq_claim_procedure_sequence
                UNIQUE (claim_id, sequence)
        )
        """,

        # 7. Supporting information
        """
        CREATE TABLE IF NOT EXISTS stg_claim_supporting_info (
            supporting_info_id BIGSERIAL PRIMARY KEY,
            claim_id TEXT NOT NULL
                REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
            sequence INTEGER NOT NULL,
            category_text TEXT,
            value_reference TEXT,
            value_string TEXT,
            value_boolean BOOLEAN,
            value_quantity NUMERIC(18, 4),
            value_date DATE,
            value_datetime TIMESTAMPTZ,
            source_supporting_info JSONB NOT NULL,

            CONSTRAINT uq_claim_supporting_info_sequence
                UNIQUE (claim_id, sequence)
        )
        """,

        # 8. Insurance entries
        """
        CREATE TABLE IF NOT EXISTS stg_claim_insurance (
            insurance_id BIGSERIAL PRIMARY KEY,
            claim_id TEXT NOT NULL
                REFERENCES stg_claim(claim_id) ON DELETE CASCADE,
            sequence INTEGER NOT NULL,
            focal BOOLEAN,
            coverage_reference TEXT,
            coverage_display TEXT,
            business_arrangement TEXT,
            source_insurance JSONB NOT NULL,

            CONSTRAINT uq_claim_insurance_sequence
                UNIQUE (claim_id, sequence)
        )
        """,

        # 9. Encounter references associated with Claim items
        """
        CREATE TABLE IF NOT EXISTS stg_claim_item_encounters (
            item_encounter_id BIGSERIAL PRIMARY KEY,
            claim_id TEXT NOT NULL,
            item_sequence INTEGER NOT NULL,
            encounter_position INTEGER NOT NULL,
            encounter_reference TEXT,
            encounter_display TEXT,

            CONSTRAINT fk_claim_item_encounter
                FOREIGN KEY (claim_id, item_sequence)
                REFERENCES stg_claim_items(claim_id, sequence)
                ON DELETE CASCADE,

            CONSTRAINT uq_claim_item_encounter_position
                UNIQUE (claim_id, item_sequence, encounter_position)
        )
        """,

        # 10. Procedure sequence links associated with Claim items
        """
        CREATE TABLE IF NOT EXISTS stg_claim_item_procedure_sequences (
            item_procedure_sequence_id BIGSERIAL PRIMARY KEY,
            claim_id TEXT NOT NULL,
            item_sequence INTEGER NOT NULL,
            procedure_sequence INTEGER NOT NULL,

            CONSTRAINT fk_claim_item_procedure_sequence
                FOREIGN KEY (claim_id, item_sequence)
                REFERENCES stg_claim_items(claim_id, sequence)
                ON DELETE CASCADE,

            CONSTRAINT uq_claim_item_procedure_sequence
                UNIQUE (claim_id, item_sequence, procedure_sequence)
        )
        """,

        # Indexes
        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_patient_reference
        ON stg_claim(patient_reference)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_provider_reference
        ON stg_claim(provider_reference)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_facility_reference
        ON stg_claim(facility_reference)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_created
        ON stg_claim(created)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_status
        ON stg_claim(status)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_items_claim_id
        ON stg_claim_items(claim_id)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_item_codings_code
        ON stg_claim_item_codings(coding_code)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_diagnoses_claim_id
        ON stg_claim_diagnoses(claim_id)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_procedures_claim_id
        ON stg_claim_procedures(claim_id)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_supporting_info_claim_id
        ON stg_claim_supporting_info(claim_id)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_stg_claim_insurance_claim_id
        ON stg_claim_insurance(claim_id)
        """,
    ]

    print("\nCLAIM STAGING SCHEMA CREATION")
    print("=" * 65)

    with engine.begin() as connection:

        for statement in statements:
            connection.execute(text(statement))

    print("Schema creation completed successfully.")

    tables = [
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

    print("\nCREATED TABLES")
    print("-" * 65)

    with engine.connect() as connection:

        for index, table in enumerate(tables, start=1):

            result = connection.execute(
                text("""
                    SELECT to_regclass(:table_name)
                """),
                {"table_name": table},
            ).scalar_one()

            if result is not None:
                print(f"{index:02d}. {table}: CREATED")
            else:
                print(f"{index:02d}. {table}: NOT FOUND")

    print(f"\nTotal staging tables: {len(tables)}")


if __name__ == "__main__":
    create_claim_schema()
