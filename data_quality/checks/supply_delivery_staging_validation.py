
from sqlalchemy import text

from ingestion.database import engine


def validate_supply_delivery_staging():
    checks = {}

    with engine.connect() as connection:

        # 1. Source and staging record counts
        checks["source_count"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'SupplyDelivery';
        """)).scalar_one()

        checks["staged_count"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery;
        """)).scalar_one()

        # 2. Missing mandatory fields
        missing_fields = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (
                    WHERE supply_delivery_id IS NULL
                ) AS missing_ids,

                COUNT(*) FILTER (
                    WHERE patient_reference IS NULL
                       OR patient_reference = ''
                ) AS missing_patient_references,

                COUNT(*) FILTER (
                    WHERE status IS NULL OR status = ''
                ) AS missing_status,

                COUNT(*) FILTER (
                    WHERE supply_type_code IS NULL
                       OR supply_type_display IS NULL
                       OR supply_type_system IS NULL
                ) AS missing_supply_types,

                COUNT(*) FILTER (
                    WHERE item_code IS NULL
                       OR item_display IS NULL
                       OR item_system IS NULL
                ) AS missing_item_codings,

                COUNT(*) FILTER (
                    WHERE quantity_value IS NULL
                ) AS missing_quantities,

                COUNT(*) FILTER (
                    WHERE occurrence_datetime IS NULL
                ) AS missing_occurrence_dates,

                COUNT(*) FILTER (
                    WHERE resource IS NULL
                ) AS missing_raw_resources

            FROM stg_supply_delivery;
        """)).mappings().one()

        checks.update(dict(missing_fields))

        # 3. Duplicate SupplyDelivery IDs
        checks["duplicate_ids"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT supply_delivery_id
                FROM stg_supply_delivery
                GROUP BY supply_delivery_id
                HAVING COUNT(*) > 1
            ) duplicates;
        """)).scalar_one()

        # 4. Invalid source resource links
        checks["invalid_source_links"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery staged
            LEFT JOIN fhir_resources source
                ON staged.source_resource_id = source.id
            WHERE source.id IS NULL
               OR source.resource_type <> 'SupplyDelivery';
        """)).scalar_one()

        # 5. Patient reference validation
        checks["invalid_patient_references"] = connection.execute(text("""
        SELECT COUNT(*)
        FROM stg_supply_delivery staged
        WHERE NOT EXISTS (
            SELECT 1
            FROM fhir_resources patient
            WHERE patient.resource_type = 'Patient'
            AND staged.patient_reference = patient.full_url
        );
    """)).scalar_one()

        # 6. Source and staged raw JSON consistency
        checks["raw_resource_mismatches"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery staged
            JOIN fhir_resources source
                ON staged.source_resource_id = source.id
            WHERE staged.resource <> source.resource;
        """)).scalar_one()

        # 7. Extracted field consistency
        checks["extraction_mismatches"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery staged
            JOIN fhir_resources source
                ON staged.source_resource_id = source.id
            WHERE
                staged.supply_delivery_id
                    IS DISTINCT FROM source.resource->>'id'

                OR staged.status
                    IS DISTINCT FROM source.resource->>'status'

                OR staged.patient_reference
                    IS DISTINCT FROM
                    source.resource->'patient'->>'reference'

                OR staged.supply_type_code
                    IS DISTINCT FROM
                    source.resource->'type'->'coding'->0->>'code'

                OR staged.supply_type_display
                    IS DISTINCT FROM
                    source.resource->'type'->'coding'->0->>'display'

                OR staged.supply_type_system
                    IS DISTINCT FROM
                    source.resource->'type'->'coding'->0->>'system'

                OR staged.item_code
                    IS DISTINCT FROM
                    source.resource->'suppliedItem'
                        ->'itemCodeableConcept'
                        ->'coding'->0->>'code'

                OR staged.item_display
                    IS DISTINCT FROM
                    source.resource->'suppliedItem'
                        ->'itemCodeableConcept'->>'text'

                OR staged.item_system
                    IS DISTINCT FROM
                    source.resource->'suppliedItem'
                        ->'itemCodeableConcept'
                        ->'coding'->0->>'system'

                OR staged.quantity_value
                    IS DISTINCT FROM
                    (source.resource->'suppliedItem'
                        ->'quantity'->>'value')::NUMERIC

                OR staged.quantity_unit
                    IS DISTINCT FROM
                    source.resource->'suppliedItem'
                        ->'quantity'->>'unit'

                OR staged.quantity_system
                    IS DISTINCT FROM
                    source.resource->'suppliedItem'
                        ->'quantity'->>'system'

                OR staged.quantity_code
                    IS DISTINCT FROM
                    source.resource->'suppliedItem'
                        ->'quantity'->>'code'

                OR staged.occurrence_datetime
                    IS DISTINCT FROM
                    (source.resource->>'occurrenceDateTime')::TIMESTAMPTZ;
        """)).scalar_one()

        # 8. Status validation
        checks["invalid_statuses"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery
            WHERE status NOT IN (
                'in-progress',
                'completed',
                'abandoned',
                'entered-in-error'
            );
        """)).scalar_one()

        # 9. Terminology system validation
        checks["invalid_supply_type_systems"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery
            WHERE supply_type_system <>
                'http://terminology.hl7.org/CodeSystem/supply-item-type';
        """)).scalar_one()

        checks["invalid_item_systems"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery
            WHERE item_system <> 'http://snomed.info/sct';
        """)).scalar_one()

        # 10. Quantity validation
        checks["invalid_quantities"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery
            WHERE quantity_value <= 0;
        """)).scalar_one()

        # 11. Missing quantity units are informational
        checks["quantities_without_units"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery
            WHERE quantity_unit IS NULL
              AND quantity_code IS NULL;
        """)).scalar_one()

        # 12. Occurrence date validation
        checks["future_occurrence_dates"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery
            WHERE occurrence_datetime > CURRENT_TIMESTAMP;
        """)).scalar_one()

        # 13. Source-to-staging reconciliation
        checks["source_records_without_staging"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources source
            WHERE source.resource_type = 'SupplyDelivery'
              AND NOT EXISTS (
                  SELECT 1
                  FROM stg_supply_delivery staged
                  WHERE staged.source_resource_id = source.id
              );
        """)).scalar_one()

        checks["staged_records_without_source"] = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_supply_delivery staged
            WHERE NOT EXISTS (
                SELECT 1
                FROM fhir_resources source
                WHERE source.id = staged.source_resource_id
                  AND source.resource_type = 'SupplyDelivery'
            );
        """)).scalar_one()

    # Required checks. Missing quantity units are informational,
    # because the source FHIR records do not provide them.
    failure_keys = [
        key
        for key in checks
        if key not in (
            "source_count",
            "staged_count",
            "quantities_without_units",
        )
    ]

    failures = [
        key
        for key in failure_keys
        if checks[key] != 0
    ]

    if checks["source_count"] != checks["staged_count"]:
        failures.append("record_count_reconciliation")

    status = "FAIL" if failures else "PASS"

    print("\nSUPPLY DELIVERY STAGING VALIDATION")
    print("=" * 65)

    print("\nRECORD RECONCILIATION")
    print("-" * 65)
    print(f"Source records: {checks['source_count']}")
    print(f"Staged records: {checks['staged_count']}")

    print("\nFIELD VALIDATION")
    print("-" * 65)

    for key in [
        "missing_ids",
        "missing_patient_references",
        "missing_status",
        "missing_supply_types",
        "missing_item_codings",
        "missing_quantities",
        "missing_occurrence_dates",
        "missing_raw_resources",
    ]:
        print(f"{key}: {checks[key]}")

    print("\nUNIQUENESS AND SOURCE VALIDATION")
    print("-" * 65)

    for key in [
        "duplicate_ids",
        "invalid_source_links",
        "invalid_patient_references",
        "raw_resource_mismatches",
        "extraction_mismatches",
    ]:
        print(f"{key}: {checks[key]}")

    print("\nTERMINOLOGY AND BUSINESS VALIDATION")
    print("-" * 65)

    for key in [
        "invalid_statuses",
        "invalid_supply_type_systems",
        "invalid_item_systems",
        "invalid_quantities",
        "future_occurrence_dates",
    ]:
        print(f"{key}: {checks[key]}")

    print("\nOPTIONAL DATA PROFILE")
    print("-" * 65)
    print(f"Quantities without units: {checks['quantities_without_units']}")

    print("\nRECORD LINKAGE VALIDATION")
    print("-" * 65)
    print(
        f"Source records without staging: "
        f"{checks['source_records_without_staging']}"
    )
    print(
        f"Staged records without source: "
        f"{checks['staged_records_without_source']}"
    )

    print("\nOVERALL VALIDATION STATUS")
    print("=" * 65)
    print(f"Status: {status}")

    if failures:
        print("\nFAILED CHECKS:")
        for failure in failures:
            print(f"- {failure}")

    return {
        "check_name": "supply_delivery_staging_validation",
        "status": status,
        "source_records": checks["source_count"],
        "staged_records": checks["staged_count"],
        "failed_checks": failures,
        "passed": status == "PASS",
    }


if __name__ == "__main__":
    validate_supply_delivery_staging()
