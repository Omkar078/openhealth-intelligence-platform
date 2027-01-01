
import json
from datetime import datetime, timezone
from pathlib import Path

from data_quality.checks.duplicate_resources import check_duplicate_resources
from data_quality.checks.missing_identifiers import check_missing_identifiers
from data_quality.checks.invalid_patient_references import check_invalid_patient_references
from data_quality.checks.resource_profiling import profile_fhir_resources
from data_quality.checks.bundle_reconciliation import check_bundle_reconciliation
from data_quality.checks.jsonb_consistency import check_jsonb_consistency
from data_quality.checks.uuid_reference_validation import check_uuid_references
from data_quality.checks.identifier_reference_validation import validate_identifier_references

from data_quality.checks.procedure_staging_validation import validate_procedure_staging
from data_quality.checks.diagnostic_report_staging_validation import (
    validate_diagnostic_report_staging,
)
from data_quality.checks.allergy_intolerance_staging_validation import (
    validate_allergy_intolerance_staging,
)
from data_quality.checks.immunization_staging_validation import (
    validate_immunization_staging,
)
from data_quality.checks.medication_staging_validation import (
    validate_medication_staging,
)
from data_quality.checks.medication_administration_staging_validation import (
    validate_medication_administration_staging,
)
from data_quality.checks.supply_delivery_staging_validation import (
    validate_supply_delivery_staging,
)
from data_quality.checks.device_staging_validation import (
    run_device_staging_validation,
)
from data_quality.checks.imaging_study_staging_validation import (
    validate_imaging_study_staging,
)
from data_quality.checks.care_plan_staging_validation import (
    run_care_plan_staging_validation,
)
from data_quality.checks.care_team_staging_validation import (
    run_care_team_staging_validation,
)
from data_quality.checks.location_staging_validation import (
    run_location_staging_validation,
)
from data_quality.checks.practitioner_staging_validation import (
    run_practitioner_staging_validation,
)
from data_quality.checks.practitioner_role_staging_validation import (
    validate_practitioner_role_staging,
)
from data_quality.checks.organization_staging_validation import (
    organization_staging_validation,
)
from data_quality.checks.claim_staging_validation import (
    validate_claim_staging,
)
from data_quality.checks.eob_staging_validation import (
    check_eob_staging_validation,
)
from data_quality.checks.document_reference_staging_validation import (
    validate_document_reference_staging,
)
from data_quality.checks.provenance_staging_validation import (
    validate_provenance_staging,
)


REPORT_DIRECTORY = Path("data_quality/reports")


def run_all_checks():

    print("\n" + "=" * 60)
    print("OPENHEALTH INTELLIGENCE PLATFORM")
    print("FHIR DATA QUALITY REPORT")
    print("=" * 60)

    checks = [
        check_duplicate_resources,
        check_missing_identifiers,
        check_invalid_patient_references,
        check_bundle_reconciliation,
        check_jsonb_consistency,
        check_uuid_references,
        validate_identifier_references,
        validate_procedure_staging,
        validate_diagnostic_report_staging,
        validate_allergy_intolerance_staging,
        validate_immunization_staging,
        validate_medication_staging,
        validate_medication_administration_staging,
        validate_supply_delivery_staging,
        run_device_staging_validation,
        validate_imaging_study_staging,
        run_care_plan_staging_validation,
        run_care_team_staging_validation,
        run_location_staging_validation,
        run_practitioner_staging_validation,
        validate_practitioner_role_staging,
        organization_staging_validation,
        validate_claim_staging,
        check_eob_staging_validation,
        validate_document_reference_staging,
        validate_provenance_staging,
    ]

    check_results = []

    for check_function in checks:

        print(f"\nRunning: {check_function.__name__}")

        result = check_function()
        check_results.append(result)

    profiling_result = profile_fhir_resources()

    failed_checks = sum(
        result["status"] != "PASS"
        for result in check_results
    )

    passed_checks = sum(
        result["status"] == "PASS"
        for result in check_results
    )

    report = {
        "project": "OpenHealth Intelligence Platform",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": "PASS" if failed_checks == 0 else "FAIL",
        "total_checks": len(check_results),
        "passed_checks": passed_checks,
        "failed_checks": failed_checks,
        "dataset_profile": profiling_result,
        "checks": check_results,
    }

    REPORT_DIRECTORY.mkdir(parents=True, exist_ok=True)

    report_path = REPORT_DIRECTORY / "fhir_quality_report.json"

    with report_path.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)
    print("DATA QUALITY SUMMARY")
    print("=" * 60)

    print(f"Overall status: {report['overall_status']}")
    print(f"Total validators: {report['total_checks']}")
    print(f"Passed validators: {report['passed_checks']}")
    print(f"Failed validators: {report['failed_checks']}")
    print(f"Report saved to: {report_path}")

    return report


if __name__ == "__main__":
    run_all_checks()
