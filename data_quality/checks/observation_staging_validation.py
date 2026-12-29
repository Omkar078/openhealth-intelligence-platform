
from sqlalchemy import text

from ingestion.database import engine


def validate_observation_staging():

    print("\nOBSERVATION STAGING DATA VALIDATION")
    print("-----------------------------------")

    with engine.connect() as connection:

        # 1. Basic Observation staging checks
        checks = {
            "Source Observation count": """
                SELECT COUNT(*)
                FROM fhir_resources
                WHERE resource_type = 'Observation'
            """,

            "Staged Observation count": """
                SELECT COUNT(*)
                FROM stg_observation
            """,

            "Missing observation IDs": """
                SELECT COUNT(*)
                FROM stg_observation
                WHERE observation_id IS NULL
                   OR TRIM(observation_id) = ''
            """,

            "Missing patient references": """
                SELECT COUNT(*)
                FROM stg_observation
                WHERE patient_reference IS NULL
                   OR TRIM(patient_reference) = ''
            """,

            "Missing observation codes": """
                SELECT COUNT(*)
                FROM stg_observation
                WHERE observation_code IS NULL
                   OR TRIM(observation_code) = ''
            """,

            "Missing observation displays": """
                SELECT COUNT(*)
                FROM stg_observation
                WHERE observation_display IS NULL
                   OR TRIM(observation_display) = ''
            """,

            "Duplicate observation IDs": """
                SELECT COUNT(*)
                FROM (
                    SELECT observation_id
                    FROM stg_observation
                    GROUP BY observation_id
                    HAVING COUNT(*) > 1
                ) duplicates
            """,

            "Missing effective dates": """
                SELECT COUNT(*)
                FROM stg_observation
                WHERE effective_datetime IS NULL
            """
        }

        results = {}

        for check, query in checks.items():
            results[check] = connection.execute(
                text(query)
            ).scalar_one()

        # 2. Source and staged component reconciliation
        source_component_count = connection.execute(text("""
            SELECT COALESCE(SUM(
                jsonb_array_length(resource->'component')
            ), 0)
            FROM fhir_resources
            WHERE resource_type = 'Observation'
              AND jsonb_typeof(resource->'component') = 'array';
        """)).scalar_one()

        staged_component_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_observation_components;
        """)).scalar_one()

        component_observation_count = connection.execute(text("""
            SELECT COUNT(DISTINCT source_resource_id)
            FROM stg_observation_components;
        """)).scalar_one()

        # 3. Observation value distribution
        value_distribution = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (
                    WHERE o.value_quantity IS NOT NULL
                ) AS numeric_values,

                COUNT(*) FILTER (
                    WHERE o.value_string IS NOT NULL
                ) AS string_values,

                COUNT(*) FILTER (
                    WHERE o.value_quantity IS NULL
                      AND o.value_string IS NULL
                      AND NOT EXISTS (
                          SELECT 1
                          FROM stg_observation_components c
                          WHERE c.source_resource_id = o.source_resource_id
                      )
                ) AS unextracted_values,

                COUNT(*) FILTER (
                    WHERE o.value_quantity IS NULL
                      AND o.value_string IS NULL
                      AND EXISTS (
                          SELECT 1
                          FROM stg_observation_components c
                          WHERE c.source_resource_id = o.source_resource_id
                      )
                ) AS component_based_observations

            FROM stg_observation o;
        """)).fetchone()

        # 4. Numeric values without units
        unitless_values = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_observation
            WHERE value_quantity IS NOT NULL
              AND (
                  value_unit IS NULL
                  OR TRIM(value_unit) = ''
              );
        """)).scalar_one()

        # 5. Observation status distribution
        status_distribution = connection.execute(text("""
            SELECT status, COUNT(*)
            FROM stg_observation
            GROUP BY status
            ORDER BY status;
        """)).fetchall()

        # 6. Observation category distribution
        category_distribution = connection.execute(text("""
            SELECT category, COUNT(*)
            FROM stg_observation
            GROUP BY category
            ORDER BY category;
        """)).fetchall()

    # Print basic validation results
    print("\nVALIDATION RESULTS")
    print("------------------")

    for check, result in results.items():
        print(f"{check}: {result}")

    # Print component reconciliation
    print("\nOBSERVATION COMPONENT RECONCILIATION")
    print("------------------------------------")
    print(f"Observations with components: {component_observation_count}")
    print(f"Source component count:       {source_component_count}")
    print(f"Staged component count:       {staged_component_count}")

    # Print value distribution
    print("\nOBSERVATION VALUE DISTRIBUTION")
    print("------------------------------")
    print(f"Numeric values:                {value_distribution.numeric_values}")
    print(f"String values:                 {value_distribution.string_values}")
    print(f"Component-based observations:  {value_distribution.component_based_observations}")
    print(f"Unextracted values:            {value_distribution.unextracted_values}")

    # Print status distribution
    print("\nOBSERVATION STATUS DISTRIBUTION")
    print("--------------------------------")

    for status, count in status_distribution:
        print(f"{status}: {count}")

    # Print category distribution
    print("\nOBSERVATION CATEGORY DISTRIBUTION")
    print("----------------------------------")

    for category, count in category_distribution:
        print(f"{category}: {count}")

    # Print warnings
    print("\nDATA QUALITY WARNINGS")
    print("---------------------")
    print(f"Numeric values without units: {unitless_values}")

    # Overall validation
    passed = (
        results["Source Observation count"]
        == results["Staged Observation count"]

        and results["Missing observation IDs"] == 0
        and results["Missing patient references"] == 0
        and results["Missing observation codes"] == 0
        and results["Duplicate observation IDs"] == 0
        and results["Missing effective dates"] == 0

        and source_component_count == staged_component_count

        and value_distribution.unextracted_values == 0
    )

    print("\nOVERALL VALIDATION STATUS")
    print("-------------------------")
    print("PASS" if passed else "FAIL")


if __name__ == "__main__":
    validate_observation_staging()
