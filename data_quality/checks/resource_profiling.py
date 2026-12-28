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

    resource_breakdown = [
        {
            "resource_type": row.resource_type,
            "count": row.resource_count,
            "percentage": float(row.percentage)
        }
        for row in results
    ]

    print("\nFHIR RESOURCE PROFILE")
    print("---------------------")
    print(f"Total resources: {total_resources:,}")
    print(f"Total patients: {total_patients}")
    print(f"Distinct resource types: {len(results)}")

    for row in resource_breakdown:
        print(
            f"{row['resource_type']:<30} "
            f"{row['count']:>10,} "
            f"{row['percentage']:>8.2f}%"
        )

    return {
        "name": "FHIR Resource Profiling",
        "status": "INFO",
        "total_resources": total_resources,
        "total_patients": total_patients,
        "distinct_resource_types": len(results),
        "resource_breakdown": resource_breakdown
    }


if __name__ == "__main__":
    profile_fhir_resources()