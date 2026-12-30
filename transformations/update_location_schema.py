
from sqlalchemy import text

from ingestion.database import engine


def update_location_schema():
    statements = [
        """
        ALTER TABLE stg_location
        ALTER COLUMN latitude TYPE NUMERIC(20, 15);
        """,
        """
        ALTER TABLE stg_location
        ALTER COLUMN longitude TYPE NUMERIC(20, 15);
        """,
        """
        ALTER TABLE stg_location
        ADD COLUMN IF NOT EXISTS
            managing_organization_identifier_system TEXT;
        """,
        """
        ALTER TABLE stg_location
        ADD COLUMN IF NOT EXISTS
            managing_organization_identifier_value TEXT;
        """
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    print("Location staging schema updated successfully.")
    print("\nSCHEMA CHANGES")
    print("------------------------------")
    print("1. Latitude precision increased to NUMERIC(20, 15)")
    print("2. Longitude precision increased to NUMERIC(20, 15)")
    print("3. ManagingOrganization identifier system added")
    print("4. ManagingOrganization identifier value added")


if __name__ == "__main__":
    update_location_schema()
