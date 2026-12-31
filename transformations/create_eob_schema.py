
from sqlalchemy import text

from ingestion.database import engine


def create_eob_schema():

    statements = [

        # -----------------------------------------------------
        # 1. MAIN EOB TABLE
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob (
            eob_id TEXT PRIMARY KEY,
            source_resource_id TEXT NOT NULL UNIQUE,

            status TEXT,
            use_type TEXT,
            outcome TEXT,

            patient_reference TEXT,
            patient_display TEXT,

            provider_reference TEXT,
            provider_display TEXT,

            insurer_reference TEXT,
            insurer_display TEXT,

            facility_reference TEXT,
            facility_display TEXT,

            claim_reference TEXT,
            claim_display TEXT,

            referral_reference TEXT,

            created TIMESTAMPTZ,
            billable_period_start TIMESTAMPTZ,
            billable_period_end TIMESTAMPTZ,

            payment_value NUMERIC,
            payment_currency TEXT,

            source_resource JSONB NOT NULL,

            created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )
        """,

        # -----------------------------------------------------
        # 2. IDENTIFIERS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_identifiers (
            identifier_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            eob_id TEXT NOT NULL REFERENCES stg_eob(eob_id),
            identifier_system TEXT,
            identifier_value TEXT,
            identifier_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 3. EOB TYPE CODINGS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_type_codings (
            coding_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            eob_id TEXT NOT NULL REFERENCES stg_eob(eob_id),
            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,
            coding_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 4. CARE TEAM
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_care_team (
            care_team_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            eob_id TEXT NOT NULL REFERENCES stg_eob(eob_id),
            sequence INTEGER,
            provider_reference TEXT,
            provider_display TEXT
        )
        """,

        # -----------------------------------------------------
        # 5. CARE TEAM ROLE CODINGS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_care_team_role_codings (
            coding_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            care_team_id BIGINT NOT NULL
                REFERENCES stg_eob_care_team(care_team_id),
            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,
            coding_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 6. DIAGNOSES
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_diagnoses (
            diagnosis_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            eob_id TEXT NOT NULL REFERENCES stg_eob(eob_id),
            sequence INTEGER,
            diagnosis_reference TEXT,
            diagnosis_display TEXT
        )
        """,

        # -----------------------------------------------------
        # 7. DIAGNOSIS TYPE CODINGS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_diagnosis_type_codings (
            coding_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            diagnosis_id BIGINT NOT NULL
                REFERENCES stg_eob_diagnoses(diagnosis_id),
            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,
            coding_position INTEGER,
            type_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 8. EOB ITEMS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_items (
            item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            eob_id TEXT NOT NULL REFERENCES stg_eob(eob_id),

            sequence INTEGER NOT NULL,

            product_text TEXT,

            serviced_period_start TIMESTAMPTZ,
            serviced_period_end TIMESTAMPTZ,

            net_value NUMERIC,
            net_currency TEXT
        )
        """,

        # -----------------------------------------------------
        # 9. ITEM CATEGORY CODINGS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_item_category_codings (
            coding_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            item_id BIGINT NOT NULL REFERENCES stg_eob_items(item_id),
            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,
            coding_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 10. ITEM PRODUCT CODINGS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_item_product_codings (
            coding_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            item_id BIGINT NOT NULL REFERENCES stg_eob_items(item_id),
            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,
            coding_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 11. ITEM LOCATION CODINGS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_item_location_codings (
            coding_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            item_id BIGINT NOT NULL REFERENCES stg_eob_items(item_id),
            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,
            coding_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 12. ITEM ENCOUNTERS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_item_encounters (
            encounter_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            item_id BIGINT NOT NULL REFERENCES stg_eob_items(item_id),
            encounter_reference TEXT,
            encounter_display TEXT,
            encounter_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 13. INFORMATION SEQUENCES
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_item_information_sequences (
            sequence_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            item_id BIGINT NOT NULL REFERENCES stg_eob_items(item_id),
            information_sequence INTEGER
        )
        """,

        # -----------------------------------------------------
        # 14. DIAGNOSIS SEQUENCES
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_item_diagnosis_sequences (
            sequence_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            item_id BIGINT NOT NULL REFERENCES stg_eob_items(item_id),
            diagnosis_sequence INTEGER
        )
        """,

        # -----------------------------------------------------
        # 15. ITEM ADJUDICATIONS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_item_adjudications (
            adjudication_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            item_id BIGINT NOT NULL REFERENCES stg_eob_items(item_id),

            amount_value NUMERIC,
            amount_currency TEXT,

            adjudication_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 16. ADJUDICATION CATEGORY CODINGS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_item_adjudication_category_codings (
            coding_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            adjudication_id BIGINT NOT NULL
                REFERENCES stg_eob_item_adjudications(adjudication_id),

            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,
            coding_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 17. TOTALS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_totals (
            total_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            eob_id TEXT NOT NULL REFERENCES stg_eob(eob_id),

            amount_value NUMERIC,
            amount_currency TEXT,

            category_text TEXT,
            total_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 18. TOTAL CATEGORY CODINGS
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_total_category_codings (
            coding_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            total_id BIGINT NOT NULL REFERENCES stg_eob_totals(total_id),

            coding_system TEXT,
            coding_code TEXT,
            coding_display TEXT,
            coding_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 19. INSURANCE
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_insurance (
            insurance_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            eob_id TEXT NOT NULL REFERENCES stg_eob(eob_id),

            focal BOOLEAN,

            coverage_reference TEXT,
            coverage_display TEXT,

            insurance_position INTEGER
        )
        """,

        # -----------------------------------------------------
        # 20. CONTAINED RESOURCES
        # -----------------------------------------------------

        """
        CREATE TABLE IF NOT EXISTS stg_eob_contained_resources (
            contained_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            eob_id TEXT NOT NULL REFERENCES stg_eob(eob_id),

            contained_resource_id TEXT,
            contained_resource_type TEXT,

            contained_resource JSONB NOT NULL,

            contained_position INTEGER
        )
        """,

    ]

    indexes = [

        "CREATE INDEX IF NOT EXISTS idx_eob_patient "
        "ON stg_eob(patient_reference)",

        "CREATE INDEX IF NOT EXISTS idx_eob_claim "
        "ON stg_eob(claim_reference)",

        "CREATE INDEX IF NOT EXISTS idx_eob_provider "
        "ON stg_eob(provider_reference)",

        "CREATE INDEX IF NOT EXISTS idx_eob_facility "
        "ON stg_eob(facility_reference)",

        "CREATE INDEX IF NOT EXISTS idx_eob_items_parent "
        "ON stg_eob_items(eob_id)",

        "CREATE INDEX IF NOT EXISTS idx_eob_items_sequence "
        "ON stg_eob_items(eob_id, sequence)",

        "CREATE INDEX IF NOT EXISTS idx_eob_adjudications_item "
        "ON stg_eob_item_adjudications(item_id)",

        "CREATE INDEX IF NOT EXISTS idx_eob_diagnoses_parent "
        "ON stg_eob_diagnoses(eob_id)",

        "CREATE INDEX IF NOT EXISTS idx_eob_identifiers_value "
        "ON stg_eob_identifiers(identifier_value)",

        "CREATE INDEX IF NOT EXISTS idx_eob_contained_parent "
        "ON stg_eob_contained_resources(eob_id)",

    ]

    with engine.begin() as connection:

        for statement in statements:
            connection.execute(text(statement))

        for statement in indexes:
            connection.execute(text(statement))

    print("\n" + "=" * 65)
    print("EXPLANATION OF BENEFIT STAGING SCHEMA")
    print("=" * 65)

    with engine.connect() as connection:

        result = connection.execute(
            text("""
                SELECT
                    table_name,
                    COUNT(*) AS column_count
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name LIKE 'stg_eob%'
                GROUP BY table_name
                ORDER BY table_name
            """)
        ).fetchall()

    for table_name, column_count in result:
        print(f"{table_name:<55} {column_count:>3} columns")

    print("-" * 65)
    print(f"Total EOB staging tables: {len(result)}")
    print("Schema creation completed successfully.")


if __name__ == "__main__":
    create_eob_schema()
