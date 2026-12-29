
from collections import Counter
from sqlalchemy import text

from ingestion.database import engine


def inspect_diagnostic_reports():
    query = text("""
        SELECT resource
        FROM fhir_resources
        WHERE resource_type = 'DiagnosticReport'
        LIMIT 10
    """)

    with engine.connect() as connection:
        samples = connection.execute(query).fetchall()

    print("\nDIAGNOSTIC REPORT STRUCTURE INSPECTION")
    print("--------------------------------------")
    print(f"Sample records inspected: {len(samples)}")

    for index, row in enumerate(samples, start=1):
        resource = row[0]

        print(f"\nSAMPLE {index}")
        print("-" * 40)

        print("ID:", resource.get("id"))
        print("Status:", resource.get("status"))
        print("Subject:", resource.get("subject", {}).get("reference"))
        print("Encounter:", resource.get("encounter", {}).get("reference"))

        code = resource.get("code", {})
        print("Report code:", code.get("text"))

        for coding in code.get("coding", []):
            print("Coding system:", coding.get("system"))
            print("Coding code:", coding.get("code"))
            print("Coding display:", coding.get("display"))

        print("Effective DateTime:", resource.get("effectiveDateTime"))
        print("Effective Period:", resource.get("effectivePeriod"))
        print("Issued:", resource.get("issued"))

        results = resource.get("result", [])
        print("Result references:", len(results))

        for result in results[:5]:
            print("  -", result.get("reference"))

        presented_forms = resource.get("presentedForm", [])
        print("Presented forms:", len(presented_forms))

        print("Available fields:", list(resource.keys()))

    status_query = text("""
        SELECT
            resource->>'status' AS status,
            COUNT(*) AS record_count
        FROM fhir_resources
        WHERE resource_type = 'DiagnosticReport'
        GROUP BY resource->>'status'
        ORDER BY record_count DESC
    """)

    with engine.connect() as connection:
        statuses = connection.execute(status_query).fetchall()

    print("\nSTATUS DISTRIBUTION")
    print("-------------------")

    for status, count in statuses:
        print(f"{status}: {count}")


if __name__ == "__main__":
    inspect_diagnostic_reports()
