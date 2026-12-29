
from sqlalchemy import text

from ingestion.database import engine


def update_procedure_schema():

    print("\nUPDATING PROCEDURE STAGING SCHEMA")
    print("---------------------------------")

    statements = [
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS procedure_id VARCHAR(255)
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS patient_reference VARCHAR(255)
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS status VARCHAR(100)
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS procedure_code VARCHAR(255)
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS procedure_display TEXT
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS procedure_system TEXT
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS encounter_reference VARCHAR(255)
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS performed_start TIMESTAMPTZ
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS performed_end TIMESTAMPTZ
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS reason_code VARCHAR(255)
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS reason_display TEXT
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS reason_system TEXT
        """,
        """
        ALTER TABLE stg_procedure
        ADD COLUMN IF NOT EXISTS location_reference TEXT
        """,
        """
        CREATE UNIQUE INDEX IF NOT EXISTS
        uq_stg_procedure_source_resource
        ON stg_procedure(source_resource_id)
        """,
        """
        CREATE INDEX IF NOT EXISTS
        idx_stg_procedure_encounter
        ON stg_procedure(encounter_reference)
        """,
        """
        CREATE INDEX IF NOT EXISTS
        idx_stg_procedure_code
        ON stg_procedure(procedure_code)
        """
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

        columns = connection.execute(text("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = 'stg_procedure'
            ORDER BY ordinal_position;
        """)).fetchall()

    print("\nPROCEDURE STAGING COLUMNS")
    print("-------------------------")

    for column, data_type in columns:
        print(f"{column}: {data_type}")

    print("\nSchema update completed successfully.")


if __name__ == "__main__":
    update_procedure_schema()
