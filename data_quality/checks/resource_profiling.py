from sqlalchemy import text

from ingestion.database import engine


def profile_fhir_resources():
    query = text("""
        SELECT
            resource_type,
            COUNT(*) AS resource_count,
            ROUND(
                COUNT(*) * 100.0 /
                SUM(COUNT(*)) OVER (),
                2
            ) AS percentage
        FROM fhir_resources
        GROUP BY resource_type
        ORDER BY resource_count DESC;
    """)

    with engine.connect() as connection:
        results = connection.execute(query).fetchall()

        total_resources = connection.execute(
            text("SELECT COUNT(*) FROM fhir_resources")
        ).scalar_one()

        total_patients = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM fhir_resources
                WHERE resource_type = 'Patient'
            """)
        ).scalar_one()

    print("\nFHIR RESOURCE PROFILE")
    print("---------------------")
    print(f"Total resources: {total_resources:,}")
    print(f"Total patients: {total_patients}")
    print(f"Distinct resource types: {len(results)}")

    print("\nResource type breakdown:")
    print("-" * 55)

    for row in results:
        print(
            f"{row.resource_type:<30} "
            f"{row.resource_count:>10,} "
            f"{row.percentage:>8}%"
        )


if __name__ == "__main__":
    profile_fhir_resources()
