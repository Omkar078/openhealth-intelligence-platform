
from sqlalchemy import text

from ingestion.database import engine


def validate_diagnostic_report_staging():
    queries = {
        "source_reports": """
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'DiagnosticReport'
        """,
        "staged_reports": """
            SELECT COUNT(*) FROM stg_diagnostic_report
        """,
        "source_codings": """
            SELECT COUNT(*)
            FROM fhir_resources fr
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    fr.resource->'code'->'coding'
                ) AS coding(item)
            WHERE fr.resource_type = 'DiagnosticReport'
        """,
        "staged_codings": """
            SELECT COUNT(*) FROM stg_diagnostic_report_codings
        """,
        "source_results": """
            SELECT COUNT(*)
            FROM fhir_resources fr
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    fr.resource->'result'
                ) AS result(item)
            WHERE fr.resource_type = 'DiagnosticReport'
        """,
        "staged_results": """
            SELECT COUNT(*) FROM stg_diagnostic_report_results
        """,
        "missing_report_ids": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report
            WHERE diagnostic_report_id IS NULL
               OR TRIM(diagnostic_report_id) = ''
        """,
        "missing_patient_references": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report
            WHERE patient_reference IS NULL
               OR TRIM(patient_reference) = ''
        """,
        "missing_encounter_references": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report
            WHERE encounter_reference IS NULL
               OR TRIM(encounter_reference) = ''
        """,
        "missing_statuses": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report
            WHERE status IS NULL OR TRIM(status) = ''
        """,
        "missing_effective_dates": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report
            WHERE effective_datetime IS NULL
        """,
        "missing_issued_dates": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report
            WHERE issued IS NULL
        """,
        "duplicate_report_ids": """
            SELECT COUNT(*)
            FROM (
                SELECT diagnostic_report_id
                FROM stg_diagnostic_report
                GROUP BY diagnostic_report_id
                HAVING COUNT(*) > 1
            ) duplicates
        """,
        "missing_coding_systems": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report_codings
            WHERE coding_system IS NULL
               OR TRIM(coding_system) = ''
        """,
        "missing_coding_codes": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report_codings
            WHERE coding_code IS NULL
               OR TRIM(coding_code) = ''
        """,
        "missing_coding_displays": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report_codings
            WHERE coding_display IS NULL
               OR TRIM(coding_display) = ''
        """,
        "duplicate_coding_positions": """
            SELECT COUNT(*)
            FROM (
                SELECT source_resource_id, coding_sequence
                FROM stg_diagnostic_report_codings
                GROUP BY source_resource_id, coding_sequence
                HAVING COUNT(*) > 1
            ) duplicates
        """,
        "missing_result_references": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report_results
            WHERE observation_reference IS NULL
               OR TRIM(observation_reference) = ''
        """,
        "duplicate_result_positions": """
            SELECT COUNT(*)
            FROM (
                SELECT source_resource_id, result_sequence
                FROM stg_diagnostic_report_results
                GROUP BY source_resource_id, result_sequence
                HAVING COUNT(*) > 1
            ) duplicates
        """,
        "unresolved_observation_references": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report_results dr
            WHERE NOT EXISTS (
                SELECT 1
                FROM fhir_resources fr
                WHERE fr.resource_type = 'Observation'
                  AND fr.full_url = dr.observation_reference
            )
        """,
        "invalid_source_links": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report dr
            LEFT JOIN fhir_resources fr
                ON fr.id = dr.source_resource_id
            WHERE fr.id IS NULL
               OR fr.resource_type <> 'DiagnosticReport'
        """,
        "invalid_coding_parent_links": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report_codings c
            LEFT JOIN stg_diagnostic_report r
                ON r.source_resource_id = c.source_resource_id
            WHERE r.source_resource_id IS NULL
        """,
        "invalid_result_parent_links": """
            SELECT COUNT(*)
            FROM stg_diagnostic_report_results result
            LEFT JOIN stg_diagnostic_report r
                ON r.source_resource_id = result.source_resource_id
            WHERE r.source_resource_id IS NULL
        """
    }

    with engine.connect() as connection:
        results = {
            name: connection.execute(text(query)).scalar_one()
            for name, query in queries.items()
        }

    mandatory_checks = [
        "missing_report_ids",
        "missing_patient_references",
        "missing_encounter_references",
        "missing_statuses",
        "missing_effective_dates",
        "missing_issued_dates",
        "duplicate_report_ids",
        "missing_coding_systems",
        "missing_coding_codes",
        "missing_coding_displays",
        "duplicate_coding_positions",
        "missing_result_references",
        "duplicate_result_positions",
        "unresolved_observation_references",
        "invalid_source_links",
        "invalid_coding_parent_links",
        "invalid_result_parent_links"
    ]

    reconciliation_pass = (
        results["source_reports"] == results["staged_reports"]
        and results["source_codings"] == results["staged_codings"]
        and results["source_results"] == results["staged_results"]
    )

    passed = (
        reconciliation_pass
        and all(results[check] == 0 for check in mandatory_checks)
    )

    print("\nDIAGNOSTIC REPORT STAGING VALIDATION")
    print("------------------------------------")

    print("\nRECORD RECONCILIATION")
    print("---------------------")
    print(f"Source reports: {results['source_reports']}")
    print(f"Staged reports: {results['staged_reports']}")
    print(f"Source codings: {results['source_codings']}")
    print(f"Staged codings: {results['staged_codings']}")
    print(f"Source result links: {results['source_results']}")
    print(f"Staged result links: {results['staged_results']}")

    print("\nFIELD VALIDATION")
    print("----------------")
    for check in mandatory_checks:
        print(f"{check}: {results[check]}")

    print("\nOVERALL VALIDATION STATUS")
    print("-------------------------")
    print("PASS" if passed else "FAIL")

    return {
        "check_name": "diagnostic_report_staging_validation",
        "status": "PASS" if passed else "FAIL",
        "source_reports": results["source_reports"],
        "staged_reports": results["staged_reports"],
        "source_codings": results["source_codings"],
        "staged_codings": results["staged_codings"],
        "source_results": results["source_results"],
        "staged_results": results["staged_results"],
        "passed": passed
    }


if __name__ == "__main__":
    validate_diagnostic_report_staging()
