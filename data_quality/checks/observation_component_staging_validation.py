
from sqlalchemy import text
from ingestion.database import engine


def validate_observation_components():
    print("\nOBSERVATION COMPONENT STAGING VALIDATION")
    print("----------------------------------------")

    checks = {}

    with engine.connect() as connection:

        # 1. Compare source and staged component counts
        source_count = connection.execute(text("""
            SELECT COALESCE(SUM(
                jsonb_array_length(resource->'component')
            ), 0)
            FROM fhir_resources
            WHERE resource_type = 'Observation'
              AND jsonb_typeof(resource->'component') = 'array';
        """)).scalar_one()

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_observation_components;
        """)).scalar_one()

        checks["Component count reconciliation"] = (
            source_count == staged_count
        )

        # 2. Check missing component identifiers
        missing_codes = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_observation_components
            WHERE component_code IS NULL
               OR component_code = '';
        """)).scalar_one()

        checks["Missing component codes"] = missing_codes == 0

        # 3. Check missing component displays
        missing_displays = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_observation_components
            WHERE component_display IS NULL
               OR component_display = '';
        """)).scalar_one()

        checks["Missing component displays"] = missing_displays == 0

        # 4. Check duplicate component positions
        duplicate_positions = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT source_resource_id, component_sequence
                FROM stg_observation_components
                GROUP BY source_resource_id, component_sequence
                HAVING COUNT(*) > 1
            ) duplicates;
        """)).scalar_one()

        checks["Duplicate component positions"] = (
            duplicate_positions == 0
        )

        # 5. Check parent Observation references
        invalid_parents = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_observation_components c
            LEFT JOIN stg_observation o
                ON c.source_resource_id = o.source_resource_id
            WHERE o.source_resource_id IS NULL;
        """)).scalar_one()

        checks["Invalid parent Observation references"] = (
            invalid_parents == 0
        )

        # 6. Check whether component values were extracted
        missing_values = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_observation_components
            WHERE value_quantity IS NULL
              AND value_string IS NULL
              AND value_code IS NULL
              AND value_display IS NULL;
        """)).scalar_one()

        # 7. Value type distribution
        value_distribution = connection.execute(text("""
            SELECT
                CASE
                    WHEN resource ? 'valueCodeableConcept'
                        THEN 'valueCodeableConcept'
                    WHEN resource ? 'valueQuantity'
                        THEN 'valueQuantity'
                    WHEN resource ? 'valueString'
                        THEN 'valueString'
                    ELSE 'other'
                END AS value_type,
                COUNT(*) AS record_count
            FROM stg_observation_components
            GROUP BY value_type
            ORDER BY record_count DESC;
        """)).fetchall()

    # Print reconciliation
    print(f"Source component count: {source_count}")
    print(f"Staged component count: {staged_count}")
    print(f"Missing component codes: {missing_codes}")
    print(f"Missing component displays: {missing_displays}")
    print(f"Duplicate component positions: {duplicate_positions}")
    print(f"Invalid parent references: {invalid_parents}")
    print(f"Components without extracted values: {missing_values}")

    print("\nCOMPONENT VALUE DISTRIBUTION")
    print("----------------------------")

    for row in value_distribution:
        print(f"{row.value_type}: {row.record_count}")

    print("\nVALIDATION RESULTS")
    print("------------------")

    for check_name, passed in checks.items():
        print(f"{check_name}: {'PASS' if passed else 'FAIL'}")

    overall_status = all(checks.values())

    print(
        f"\nOverall status: {'PASS' if overall_status else 'FAIL'}"
    )


if __name__ == "__main__":
    validate_observation_components()
