
from collections import Counter
from sqlalchemy import text

from ingestion.database import engine


def profile_diagnostic_reports():
    query = text("""
        SELECT resource
        FROM fhir_resources
        WHERE resource_type = 'DiagnosticReport'
    """)

    with engine.connect() as connection:
        rows = connection.execute(query).fetchall()

    total = len(rows)

    counters = {
        "missing_patient": 0,
        "missing_encounter": 0,
        "missing_effective_date": 0,
        "missing_issued": 0,
        "missing_code_text": 0,
        "missing_code_codings": 0,
        "with_results": 0,
        "without_results": 0,
        "with_presented_form": 0,
        "without_presented_form": 0,
    }

    coding_count = Counter()
    coding_systems = Counter()
    coding_codes = Counter()
    category_codes = Counter()
    result_count = Counter()
    effective_fields = Counter()

    for row in rows:
        resource = row[0]

        if not resource.get("subject", {}).get("reference"):
            counters["missing_patient"] += 1

        if not resource.get("encounter", {}).get("reference"):
            counters["missing_encounter"] += 1

        if not (
            resource.get("effectiveDateTime")
            or resource.get("effectivePeriod")
        ):
            counters["missing_effective_date"] += 1

        if not resource.get("issued"):
            counters["missing_issued"] += 1

        code = resource.get("code", {})

        if not code.get("text"):
            counters["missing_code_text"] += 1

        codings = code.get("coding", [])
        coding_count[len(codings)] += 1

        if not codings:
            counters["missing_code_codings"] += 1

        for coding in codings:
            coding_systems[coding.get("system", "MISSING")] += 1
            coding_codes[coding.get("code", "MISSING")] += 1

        results = resource.get("result", [])

        if results:
            counters["with_results"] += 1
        else:
            counters["without_results"] += 1

        result_count[len(results)] += 1

        presented_forms = resource.get("presentedForm", [])

        if presented_forms:
            counters["with_presented_form"] += 1
        else:
            counters["without_presented_form"] += 1

        categories = resource.get("category", [])

        for category in categories:
            for coding in category.get("coding", []):
                category_codes[
                    (
                        coding.get("system", "MISSING"),
                        coding.get("code", "MISSING"),
                        coding.get("display", "MISSING"),
                    )
                ] += 1

        if resource.get("effectiveDateTime"):
            effective_fields["effectiveDateTime"] += 1
        elif resource.get("effectivePeriod"):
            effective_fields["effectivePeriod"] += 1
        else:
            effective_fields["missing"] += 1

    print("\nDIAGNOSTIC REPORT PROFILE")
    print("=" * 55)
    print(f"Total DiagnosticReport records: {total}")

    print("\nFIELD COMPLETENESS")
    print("-" * 55)

    for field, count in counters.items():
        print(f"{field}: {count}")

    print("\nCODING COUNT DISTRIBUTION")
    print("-" * 55)

    for count, records in sorted(coding_count.items()):
        print(f"{count} codings: {records} reports")

    print("\nCODING SYSTEM DISTRIBUTION")
    print("-" * 55)

    for system, count in coding_systems.most_common():
        print(f"{system}: {count}")

    print("\nMOST COMMON REPORT CODES")
    print("-" * 55)

    for code, count in coding_codes.most_common(15):
        print(f"{code}: {count}")

    print("\nRESULT REFERENCE COUNT DISTRIBUTION")
    print("-" * 55)

    for count, records in sorted(result_count.items()):
        print(f"{count} result references: {records} reports")

    print("\nEFFECTIVE DATE FIELD DISTRIBUTION")
    print("-" * 55)

    for field, count in effective_fields.items():
        print(f"{field}: {count}")

    print("\nCATEGORY DISTRIBUTION")
    print("-" * 55)

    for category, count in category_codes.most_common(20):
        system, code, display = category
        print(f"{code} | {display} | {count}")

    print("\nPRESENTED FORM SUMMARY")
    print("-" * 55)

    attachment_types = Counter()

    for row in rows:
        resource = row[0]

        for form in resource.get("presentedForm", []):
            attachment_types[
                form.get("contentType", "MISSING")
            ] += 1

    for content_type, count in attachment_types.most_common():
        print(f"{content_type}: {count}")

    print("\nPROFILE COMPLETED")


if __name__ == "__main__":
    profile_diagnostic_reports()
