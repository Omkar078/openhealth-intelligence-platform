
from sqlalchemy import text

from ingestion.database import engine


def inspect_staged_organizations():

    print("\nSTAGED ORGANIZATION INSPECTION")
    print("=" * 70)

    with engine.connect() as connection:

        # 1. Main Organization records
        print("\n1. ORGANIZATION RECORDS")
        print("-" * 70)

        organizations = connection.execute(
            text("""
                SELECT
                    organization_id,
                    source_resource_id,
                    active,
                    name
                FROM stg_organization
                ORDER BY name
                LIMIT 5
            """)
        ).fetchall()

        for index, organization in enumerate(organizations, start=1):
            print(f"\nSAMPLE {index}")
            print(f"Organization ID: {organization.organization_id}")
            print(f"Source Resource ID: {organization.source_resource_id}")
            print(f"Active: {organization.active}")
            print(f"Name: {organization.name}")

        # 2. Identifiers
        print("\n\n2. ORGANIZATION IDENTIFIERS")
        print("-" * 70)

        identifiers = connection.execute(
            text("""
                SELECT organization_id, identifier_system, identifier_value
                FROM stg_organization_identifiers
                ORDER BY organization_id
                LIMIT 5
            """)
        ).fetchall()

        for identifier in identifiers:
            print(
                f"Organization: {identifier.organization_id} | "
                f"System: {identifier.identifier_system} | "
                f"Value: {identifier.identifier_value}"
            )

        # 3. Type codings
        print("\n\n3. ORGANIZATION TYPE CODINGS")
        print("-" * 70)

        codings = connection.execute(
            text("""
                SELECT
                    organization_id,
                    coding_system,
                    coding_code,
                    coding_display
                FROM stg_organization_type_codings
                ORDER BY organization_id
                LIMIT 5
            """)
        ).fetchall()

        for coding in codings:
            print(
                f"Organization: {coding.organization_id} | "
                f"System: {coding.coding_system} | "
                f"Code: {coding.coding_code} | "
                f"Display: {coding.coding_display}"
            )

        # 4. Addresses
        print("\n\n4. ORGANIZATION ADDRESSES")
        print("-" * 70)

        addresses = connection.execute(
            text("""
                SELECT
                    organization_id,
                    address_use,
                    address_type,
                    address_lines,
                    city,
                    state,
                    postal_code,
                    country
                FROM stg_organization_addresses
                ORDER BY organization_id
                LIMIT 5
            """)
        ).fetchall()

        for address in addresses:
            print(f"\nOrganization: {address.organization_id}")
            print(f"Use: {address.address_use}")
            print(f"Type: {address.address_type}")
            print(f"Lines: {address.address_lines}")
            print(f"City: {address.city}")
            print(f"State: {address.state}")
            print(f"Postal Code: {address.postal_code}")
            print(f"Country: {address.country}")

        # 5. Telecom
        print("\n\n5. ORGANIZATION TELECOM")
        print("-" * 70)

        telecom_entries = connection.execute(
            text("""
                SELECT
                    organization_id,
                    telecom_system,
                    telecom_value,
                    telecom_use,
                    rank
                FROM stg_organization_telecom
                ORDER BY organization_id
                LIMIT 5
            """)
        ).fetchall()

        for telecom in telecom_entries:
            print(
                f"Organization: {telecom.organization_id} | "
                f"System: {telecom.telecom_system} | "
                f"Value: {telecom.telecom_value} | "
                f"Use: {telecom.telecom_use} | "
                f"Rank: {telecom.rank}"
            )

        # 6. Extensions
        print("\n\n6. ORGANIZATION EXTENSIONS")
        print("-" * 70)

        extensions = connection.execute(
            text("""
                SELECT
                    organization_id,
                    extension_url,
                    value_type,
                    value_integer
                FROM stg_organization_extensions
                ORDER BY organization_id, extension_url
                LIMIT 15
            """)
        ).fetchall()

        for extension in extensions:
            print(
                f"Organization: {extension.organization_id} | "
                f"Extension: {extension.extension_url.rsplit('/', 1)[-1]} | "
                f"Type: {extension.value_type} | "
                f"Value: {extension.value_integer}"
            )

        # 7. Child record distribution
        print("\n\n7. CHILD RECORD DISTRIBUTION")
        print("-" * 70)

        child_tables = [
            "stg_organization_identifiers",
            "stg_organization_type_codings",
            "stg_organization_addresses",
            "stg_organization_telecom",
            "stg_organization_extensions",
        ]

        for table in child_tables:
            result = connection.execute(
                text(f"SELECT COUNT(*) FROM {table}")
            ).scalar_one()

            print(f"{table}: {result}")

        # 8. Organization-to-child relationship check
        print("\n\n8. ORGANIZATION RELATIONSHIP CHECK")
        print("-" * 70)

        relationship_tables = {
            "identifiers": "stg_organization_identifiers",
            "type codings": "stg_organization_type_codings",
            "addresses": "stg_organization_addresses",
            "telecom": "stg_organization_telecom",
            "extensions": "stg_organization_extensions",
        }

        for label, table in relationship_tables.items():

            orphan_count = connection.execute(
                text(f"""
                    SELECT COUNT(*)
                    FROM {table} child
                    LEFT JOIN stg_organization parent
                        ON child.organization_id = parent.organization_id
                    WHERE parent.organization_id IS NULL
                """)
            ).scalar_one()

            print(f"{label} orphan records: {orphan_count}")

        # 9. Utilization extension summary
        print("\n\n9. UTILIZATION EXTENSION SUMMARY")
        print("-" * 70)

        summaries = connection.execute(
            text("""
                SELECT
                    extension_url,
                    COUNT(*) AS record_count,
                    MIN(value_integer) AS minimum_value,
                    MAX(value_integer) AS maximum_value,
                    SUM(value_integer) AS total_value
                FROM stg_organization_extensions
                GROUP BY extension_url
                ORDER BY extension_url
            """)
        ).fetchall()

        for summary in summaries:
            print(f"\nExtension: {summary.extension_url.rsplit('/', 1)[-1]}")
            print(f"Records: {summary.record_count}")
            print(f"Minimum: {summary.minimum_value}")
            print(f"Maximum: {summary.maximum_value}")
            print(f"Total: {summary.total_value}")

    print("\n\nOrganization inspection completed.")


if __name__ == "__main__":
    inspect_staged_organizations()
