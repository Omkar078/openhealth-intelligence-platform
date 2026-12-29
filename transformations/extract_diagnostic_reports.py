
from sqlalchemy import text

from ingestion.database import engine


def extract_diagnostic_reports():
    report_query = text("""
        INSERT INTO stg_diagnostic_report (
            source_resource_id,
            diagnostic_report_id,
            patient_reference,
            encounter_reference,
            status,
            code_text,
            effective_datetime,
            issued,
            resource
        )
        SELECT
            id,
            resource->>'id',
            resource->'subject'->>'reference',
            resource->'encounter'->>'reference',
            resource->>'status',
            resource->'code'->>'text',
            (resource->>'effectiveDateTime')::TIMESTAMPTZ,
            (resource->>'issued')::TIMESTAMPTZ,
            resource
        FROM fhir_resources
        WHERE resource_type = 'DiagnosticReport'
        ON CONFLICT (source_resource_id)
        DO UPDATE SET
            diagnostic_report_id = EXCLUDED.diagnostic_report_id,
            patient_reference = EXCLUDED.patient_reference,
            encounter_reference = EXCLUDED.encounter_reference,
            status = EXCLUDED.status,
            code_text = EXCLUDED.code_text,
            effective_datetime = EXCLUDED.effective_datetime,
            issued = EXCLUDED.issued,
            resource = EXCLUDED.resource,
            staged_at = CURRENT_TIMESTAMP
    """)

    coding_query = text("""
        INSERT INTO stg_diagnostic_report_codings (
            source_resource_id,
            diagnostic_report_id,
            coding_sequence,
            coding_system,
            coding_code,
            coding_display
        )
        SELECT
            fr.id,
            fr.resource->>'id',
            coding.ordinality::INTEGER,
            coding.item->>'system',
            coding.item->>'code',
            coding.item->>'display'
        FROM fhir_resources fr
        CROSS JOIN LATERAL
            jsonb_array_elements(
                fr.resource->'code'->'coding'
            ) WITH ORDINALITY AS coding(item, ordinality)
        WHERE fr.resource_type = 'DiagnosticReport'
        ON CONFLICT (source_resource_id, coding_sequence)
        DO UPDATE SET
            diagnostic_report_id = EXCLUDED.diagnostic_report_id,
            coding_system = EXCLUDED.coding_system,
            coding_code = EXCLUDED.coding_code,
            coding_display = EXCLUDED.coding_display,
            staged_at = CURRENT_TIMESTAMP
    """)

    result_query = text("""
        INSERT INTO stg_diagnostic_report_results (
            source_resource_id,
            diagnostic_report_id,
            result_sequence,
            observation_reference
        )
        SELECT
            fr.id,
            fr.resource->>'id',
            result.ordinality::INTEGER,
            result.item->>'reference'
        FROM fhir_resources fr
        CROSS JOIN LATERAL
            jsonb_array_elements(
                fr.resource->'result'
            ) WITH ORDINALITY AS result(item, ordinality)
        WHERE fr.resource_type = 'DiagnosticReport'
        ON CONFLICT (source_resource_id, result_sequence)
        DO UPDATE SET
            diagnostic_report_id = EXCLUDED.diagnostic_report_id,
            observation_reference = EXCLUDED.observation_reference,
            staged_at = CURRENT_TIMESTAMP
    """)

    count_queries = {
        "source_reports": text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'DiagnosticReport'
        """),
        "source_codings": text("""
            SELECT COUNT(*)
            FROM fhir_resources fr
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    fr.resource->'code'->'coding'
                ) AS coding(item)
            WHERE fr.resource_type = 'DiagnosticReport'
        """),
        "source_results": text("""
            SELECT COUNT(*)
            FROM fhir_resources fr
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    fr.resource->'result'
                ) AS result(item)
            WHERE fr.resource_type = 'DiagnosticReport'
        """),
        "staged_reports": text("""
            SELECT COUNT(*) FROM stg_diagnostic_report
        """),
        "staged_codings": text("""
            SELECT COUNT(*) FROM stg_diagnostic_report_codings
        """),
        "staged_results": text("""
            SELECT COUNT(*) FROM stg_diagnostic_report_results
        """),
    }

    with engine.begin() as connection:
        connection.execute(report_query)
        connection.execute(coding_query)
        connection.execute(result_query)

        counts = {
            name: connection.execute(query).scalar_one()
            for name, query in count_queries.items()
        }

    print("\nDIAGNOSTIC REPORT EXTRACTION SUMMARY")
    print("------------------------------------")
    print(f"Source reports:       {counts['source_reports']}")
    print(f"Staged reports:       {counts['staged_reports']}")
    print(f"Source codings:       {counts['source_codings']}")
    print(f"Staged codings:       {counts['staged_codings']}")
    print(f"Source result links:  {counts['source_results']}")
    print(f"Staged result links:  {counts['staged_results']}")

    report_pass = (
        counts["source_reports"] == counts["staged_reports"]
    )
    coding_pass = (
        counts["source_codings"] == counts["staged_codings"]
    )
    result_pass = (
        counts["source_results"] == counts["staged_results"]
    )

    print("\nRECONCILIATION")
    print("--------------")
    print(f"Report reconciliation: {'PASS' if report_pass else 'FAIL'}")
    print(f"Coding reconciliation: {'PASS' if coding_pass else 'FAIL'}")
    print(f"Result reconciliation: {'PASS' if result_pass else 'FAIL'}")

    overall_pass = report_pass and coding_pass and result_pass
    print(f"\nOverall extraction status: {'PASS' if overall_pass else 'FAIL'}")


if __name__ == "__main__":
    extract_diagnostic_reports()
