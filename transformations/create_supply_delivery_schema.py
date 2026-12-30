
from sqlalchemy import text

from ingestion.database import engine


def create_supply_delivery_schema():
    create_table_query = text("""
        CREATE TABLE IF NOT EXISTS stg_supply_delivery (
            id BIGSERIAL PRIMARY KEY,

            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),

            supply_delivery_id VARCHAR(255) NOT NULL UNIQUE,

            patient_reference TEXT NOT NULL,
            status VARCHAR(50) NOT NULL,

            supply_type_code VARCHAR(100) NOT NULL,
            supply_type_display TEXT NOT NULL,
            supply_type_system TEXT NOT NULL,

            item_code VARCHAR(100) NOT NULL,
            item_display TEXT NOT NULL,
            item_system TEXT NOT NULL,

            quantity_value NUMERIC NOT NULL,
            quantity_unit TEXT NULL,
            quantity_system TEXT NULL,
            quantity_code TEXT NULL,

            occurrence_datetime TIMESTAMPTZ NOT NULL,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_supply_delivery_source
                UNIQUE (source_resource_id)
        );
    """)

    indexes = [
        """
        CREATE INDEX IF NOT EXISTS idx_supply_delivery_patient
        ON stg_supply_delivery(patient_reference);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_supply_delivery_status
        ON stg_supply_delivery(status);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_supply_delivery_item_code
        ON stg_supply_delivery(item_code);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_supply_delivery_occurrence
        ON stg_supply_delivery(occurrence_datetime);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_supply_delivery_type_code
        ON stg_supply_delivery(supply_type_code);
        """
    ]

    with engine.begin() as connection:
        connection.execute(create_table_query)

        for index_query in indexes:
            connection.execute(text(index_query))

    print("SupplyDelivery staging schema created successfully.")

    with engine.connect() as connection:
        result = connection.execute(text("""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_name = 'stg_supply_delivery'
            ORDER BY ordinal_position;
        """))

        print("\nSTG_SUPPLY_DELIVERY TABLE STRUCTURE")
        print("=" * 65)

        for row in result:
            print(
                f"{row.column_name:<25} "
                f"{row.data_type:<20} "
                f"Nullable: {row.is_nullable}"
            )


if __name__ == "__main__":
    create_supply_delivery_schema()
