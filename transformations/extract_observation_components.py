
from sqlalchemy import text
from ingestion.database import engine


EXTRACT_COMPONENTS = text("""
    INSERT INTO stg_observation_components (
        source_resource_id,
        observation_id,
        component_sequence,
        component_code,
        component_display,
        value_quantity,
        value_unit,
        value_string,
        value_code,
        value_display,
        resource
    )
    SELECT
        f.id,
        f.resource->>'id',
        component.ordinality::INTEGER,
        component.item->'code'->'coding'->0->>'code',
        COALESCE(
            component.item->'code'->'coding'->0->>'display',
            component.item->'code'->>'text'
        ),
        NULLIF(
            component.item->'valueQuantity'->>'value', ''
        )::NUMERIC,
        COALESCE(
            component.item->'valueQuantity'->>'unit',
            component.item->'valueQuantity'->>'code'
        ),
        component.item->>'valueString',
        component.item->'valueCodeableConcept'->'coding'->0->>'code',
        COALESCE(
            component.item->'valueCodeableConcept'->'coding'->0->>'display',
            component.item->'valueCodeableConcept'->>'text'
        ),
        component.item
    FROM fhir_resources f
    CROSS JOIN LATERAL jsonb_array_elements(
        COALESCE(f.resource->'component', '[]'::JSONB)
    ) WITH ORDINALITY AS component(item, ordinality)
    WHERE f.resource_type = 'Observation'

    ON CONFLICT (source_resource_id, component_sequence)
    DO UPDATE SET
        observation_id = EXCLUDED.observation_id,
        component_code = EXCLUDED.component_code,
        component_display = EXCLUDED.component_display,
        value_quantity = EXCLUDED.value_quantity,
        value_unit = EXCLUDED.value_unit,
        value_string = EXCLUDED.value_string,
        value_code = EXCLUDED.value_code,
        value_display = EXCLUDED.value_display,
        resource = EXCLUDED.resource;
""")


def extract_observation_components():
    print("\nFHIR OBSERVATION COMPONENT EXTRACTION")
    print("-------------------------------------")

    with engine.begin() as connection:
        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Observation'
              AND jsonb_typeof(resource->'component') = 'array';
        """)).scalar_one()

        expected_components = connection.execute(text("""
            SELECT COALESCE(SUM(
                jsonb_array_length(resource->'component')
            ), 0)
            FROM fhir_resources
            WHERE resource_type = 'Observation'
              AND jsonb_typeof(resource->'component') = 'array';
        """)).scalar_one()

        connection.execute(EXTRACT_COMPONENTS)

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_observation_components;
        """)).scalar_one()

    print(f"Source Observations with components: {source_count}")
    print(f"Expected component records:           {expected_components}")
    print(f"Staged component records:             {staged_count}")

    if expected_components == staged_count:
        print("Status: PASS")
    else:
        print("Status: FAIL")


if __name__ == "__main__":
    extract_observation_components()
