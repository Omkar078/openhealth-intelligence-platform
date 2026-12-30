
import json

from sqlalchemy import text

from ingestion.database import engine


def run_device_staging_validation():
    checks = {}

    with engine.connect() as connection:

        # 1. Source and staging record counts
        checks["source_count"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM fhir_resources
                WHERE resource_type = 'Device'
            """)
        ).scalar_one()

        checks["staged_count"] = connection.execute(
            text("SELECT COUNT(*) FROM stg_device")
        ).scalar_one()

        # 2. Missing required fields
        required_fields = [
            "device_id",
            "patient_reference",
            "status",
            "device_type_code",
            "device_type_display",
            "device_type_system",
            "device_name",
            "serial_number",
            "lot_number",
            "distinct_identifier",
            "manufacture_date",
            "expiration_date",
        ]

        checks["missing_required_fields"] = {}

        for field in required_fields:
            count = connection.execute(
                text(f"""
                    SELECT COUNT(*)
                    FROM stg_device
                    WHERE {field} IS NULL
                       OR TRIM(CAST({field} AS TEXT)) = ''
                """)
            ).scalar_one()

            checks["missing_required_fields"][field] = count

        # 3. Duplicate Device IDs
        checks["duplicate_device_ids"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM (
                    SELECT device_id
                    FROM stg_device
                    GROUP BY device_id
                    HAVING COUNT(*) > 1
                ) duplicates
            """)
        ).scalar_one()

        # 4. Invalid source resource links
        checks["invalid_source_links"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_device staged
                LEFT JOIN fhir_resources source
                    ON staged.source_resource_id = source.id
                WHERE source.id IS NULL
                   OR source.resource_type <> 'Device'
            """)
        ).scalar_one()

        # 5. Patient references must resolve to Patient resources
        checks["invalid_patient_references"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_device staged
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM fhir_resources patient
                    WHERE patient.resource_type = 'Patient'
                      AND staged.patient_reference = patient.full_url
                )
            """)
        ).scalar_one()

        # 6. Raw JSON consistency
        checks["raw_resource_mismatches"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_device staged
                JOIN fhir_resources source
                    ON staged.source_resource_id = source.id
                WHERE staged.resource IS DISTINCT FROM source.resource
            """)
        ).scalar_one()

        # 7. Extracted field consistency
        checks["extraction_mismatches"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_device staged
                JOIN fhir_resources source
                    ON staged.source_resource_id = source.id
                WHERE
                    staged.device_id <> source.resource->>'id'
                    OR staged.patient_reference <>
                        source.resource->'patient'->>'reference'
                    OR staged.status <> source.resource->>'status'
                    OR staged.device_name <>
                        source.resource->'deviceName'->0->>'name'
                    OR staged.serial_number <>
                        source.resource->>'serialNumber'
                    OR staged.lot_number <>
                        source.resource->>'lotNumber'
                    OR staged.distinct_identifier <>
                        source.resource->>'distinctIdentifier'
                    OR staged.device_type_code <>
                        source.resource->'type'->'coding'->0->>'code'
                    OR staged.device_type_display <>
                        source.resource->'type'->'coding'->0->>'display'
                    OR staged.device_type_system <>
                        source.resource->'type'->'coding'->0->>'system'
                    OR staged.udi_carrier IS DISTINCT FROM
                        source.resource->'udiCarrier'
                    OR staged.manufacture_date IS DISTINCT FROM
                        (source.resource->>'manufactureDate')::TIMESTAMPTZ
                    OR staged.expiration_date IS DISTINCT FROM
                        (source.resource->>'expirationDate')::TIMESTAMPTZ
            """)
        ).scalar_one()

        # 8. Valid FHIR Device statuses
        checks["invalid_statuses"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_device
                WHERE status NOT IN (
                    'active',
                    'inactive',
                    'entered-in-error',
                    'unknown'
                )
            """)
        ).scalar_one()

        # 9. SNOMED CT terminology system
        checks["invalid_device_type_systems"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_device
                WHERE device_type_system <> 'http://snomed.info/sct'
            """)
        ).scalar_one()

        # 10. Duplicate serial numbers
        checks["duplicate_serial_numbers"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM (
                    SELECT serial_number
                    FROM stg_device
                    GROUP BY serial_number
                    HAVING COUNT(*) > 1
                ) duplicates
            """)
        ).scalar_one()

        # 11. Invalid manufacture and expiration date ranges
        checks["invalid_date_ranges"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_device
                WHERE expiration_date < manufacture_date
            """)
        ).scalar_one()

        # 12. Devices with UDI carrier
        checks["missing_udi_carrier"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_device
                WHERE udi_carrier IS NULL
                   OR jsonb_array_length(udi_carrier) = 0
            """)
        ).scalar_one()

        # 13. Informational: expired devices
        checks["expired_devices"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_device
                WHERE expiration_date < CURRENT_TIMESTAMP
            """)
        ).scalar_one()

        # 14. Source-to-staging reconciliation
        checks["source_records_without_staging"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM fhir_resources source
                WHERE source.resource_type = 'Device'
                  AND NOT EXISTS (
                      SELECT 1
                      FROM stg_device staged
                      WHERE staged.source_resource_id = source.id
                  )
            """)
        ).scalar_one()

        checks["staged_records_without_source"] = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_device staged
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM fhir_resources source
                    WHERE source.id = staged.source_resource_id
                      AND source.resource_type = 'Device'
                )
            """)
        ).scalar_one()

    # Evaluate validation failures
    failures = []

    if checks["source_count"] != checks["staged_count"]:
        failures.append("Source and staging counts do not match")

    for field, count in checks["missing_required_fields"].items():
        if count > 0:
            failures.append(f"Missing required field: {field}")

    failure_checks = [
        "duplicate_device_ids",
        "invalid_source_links",
        "invalid_patient_references",
        "raw_resource_mismatches",
        "extraction_mismatches",
        "invalid_statuses",
        "invalid_device_type_systems",
        "duplicate_serial_numbers",
        "invalid_date_ranges",
        "missing_udi_carrier",
        "source_records_without_staging",
        "staged_records_without_source",
    ]

    for check in failure_checks:
        if checks[check] > 0:
            failures.append(f"{check}: {checks[check]}")

    status = "FAIL" if failures else "PASS"

    # Print validation report
    print("\nDEVICE STAGING VALIDATION")
    print("=" * 65)

    print("\nRECORD RECONCILIATION")
    print("-" * 65)
    print(f"Source Device records:  {checks['source_count']}")
    print(f"Staged Device records:  {checks['staged_count']}")

    print("\nMISSING REQUIRED FIELDS")
    print("-" * 65)

    for field, count in checks["missing_required_fields"].items():
        print(f"{field}: {count}")

    print("\nDATA QUALITY CHECKS")
    print("-" * 65)

    for check in failure_checks:
        print(f"{check}: {checks[check]}")

    print("\nINFORMATIONAL METRICS")
    print("-" * 65)
    print(f"Expired devices: {checks['expired_devices']}")

    print("\nOVERALL VALIDATION STATUS")
    print("-" * 65)
    print(f"Status: {status}")

    if failures:
        print("\nFAILED CHECKS")
        for failure in failures:
            print(f"- {failure}")

    return {
        "check_name": "device_staging_validation",
        "status": status,
        "source_records": checks["source_count"],
        "staged_records": checks["staged_count"],
        "expired_devices": checks["expired_devices"],
        "failed_checks": failures,
        "passed": not failures,
    }


if __name__ == "__main__":
    run_device_staging_validation()
