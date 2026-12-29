
from sqlalchemy import text
from ingestion.database import engine


ALTER_TABLE = [
    """
    ALTER TABLE stg_medication_request
    ADD COLUMN IF NOT EXISTS encounter_reference VARCHAR(255);
    """,
    """
    ALTER TABLE stg_medication_request
    ADD COLUMN IF NOT EXISTS medication_reference VARCHAR(255);
    """,
    """
    ALTER TABLE stg_medication_request
    ADD COLUMN IF NOT EXISTS medication_system TEXT;
    """,
    """
    ALTER TABLE stg_medication_request
    ADD COLUMN IF NOT EXISTS requester_reference TEXT;
    """,
    """
    ALTER TABLE stg_medication_request
    ADD COLUMN IF NOT EXISTS category VARCHAR(100);
    """
]

CREATE_INDEXES = [
    """
    CREATE INDEX IF NOT EXISTS idx_medication_request_medication_ref
    ON stg_medication_request(medication_reference);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_medication_request_encounter_ref
    ON stg_medication_request(encounter_reference);
    """
]


def update_medication_request_schema():

    print("\nUPDATING MEDICATION REQUEST SCHEMA")
    print("----------------------------------")

    with engine.begin() as connection:

        for statement in ALTER_TABLE:
            connection.execute(text(statement))

        for statement in CREATE_INDEXES:
            connection.execute(text(statement))

    print("MedicationRequest schema updated successfully.")

    with engine.connect() as connection:

        result = connection.execute(text("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = 'stg_medication_request'
            ORDER BY ordinal_position;
        """))

        print("\nUPDATED TABLE COLUMNS")
        print("---------------------")

        for row in result:
            print(f"{row.column_name}: {row.data_type}")


if __name__ == "__main__":
    update_medication_request_schema()
