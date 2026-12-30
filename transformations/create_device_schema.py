
from sqlalchemy import text

from ingestion.database import engine


def create_device_schema():
    create_table_query = text("""
        CREATE TABLE IF NOT EXISTS stg_device (
            id BIGSERIAL PRIMARY KEY,

            source_resource_id BIGINT NOT NULL
                REFERENCES fhir_resources(id),

            device_id VARCHAR(255) NOT NULL UNIQUE,

            patient_reference TEXT NOT NULL,

            status VARCHAR(50) NOT NULL,

            device_type_code VARCHAR(100) NOT NULL,
            device_type_display TEXT NOT NULL,
            device_type_system TEXT NOT NULL,

            device_name TEXT NOT NULL,

            serial_number TEXT NOT NULL,
            lot_number TEXT NOT NULL,
            distinct_identifier TEXT NOT NULL,

            manufacture_date TIMESTAMPTZ NOT NULL,
            expiration_date TIMESTAMPTZ NOT NULL,

            udi_carrier JSONB NOT NULL,

            manufacturer TEXT NULL,
            model_number TEXT NULL,
            owner_reference TEXT NULL,
            location_reference TEXT NULL,
            version JSONB NULL,

            resource JSONB NOT NULL,

            staged_at TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT uq_stg_device_source
                UNIQUE (source_resource_id)
        );
    """)

    create_indexes = [
        """
        CREATE INDEX IF NOT EXISTS idx_stg_device_patient
        ON stg_device(patient_reference);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_device_status
        ON stg_device(status);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_device_type_code
        ON stg_device(device_type_code);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_device_serial_number
        ON stg_device(serial_number);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_stg_device_expiration_date
        ON stg_device(expiration_date);
        """,
    ]

    with engine.begin() as connection:
        connection.execute(create_table_query)

        for index_query in create_indexes:
            connection.execute(text(index_query))

    print("Device staging schema created successfully.")
    print("Table: stg_device")
    print("Indexes created: 5")


if __name__ == "__main__":
    create_device_schema()
