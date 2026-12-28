from sqlalchemy import text

from ingestion.database import engine


def check_bundle_reconciliation():
    query = text("""
        SELECT
            b.id,
            b.source_file,
            b.resource_count AS expected_count,
            COUNT(r.id) AS actual_count
        FROM fhir_bundles b
        LEFT JOIN fhir_resources r
            ON r.bundle_id = b.id
        GROUP BY
            b.id,
            b.source_file,
            b.resource_count
        HAVING b.resource_count <> COUNT(r.id)
        ORDER BY b.source_file;
    """)

    with engine.connect() as connection:
        results = connection.execute(query).fetchall()

        total_bundles = connection.execute(
            text("SELECT COUNT(*) FROM fhir_bundles")
        ).scalar_one()

    failed_records = len(results)
    status = "PASS" if failed_records == 0 else "FAIL"

    print("\nFHIR BUNDLE RECONCILIATION CHECK")
    print("--------------------------------")
    print(f"Total bundles: {total_bundles}")
    print(f"{status}: {failed_records} bundles with count mismatches.")

    for row in results[:20]:
        print(
            f"{row.source_file}: "
            f"Expected={row.expected_count}, "
            f"Actual={row.actual_count}"
        )

    return {
        "name": "FHIR Bundle Reconciliation",
        "status": status,
        "total_bundles": total_bundles,
        "failed_records": failed_records
    }


if __name__ == "__main__":
    check_bundle_reconciliation()