
from sqlalchemy import text

from ingestion.database import engine


def extract_allergy_intolerances():

    print("\nALLERGY INTOLERANCE EXTRACTION")
    print("=" * 55)

    with engine.begin() as connection:

        # 1. Extract the main AllergyIntolerance records.
        connection.execute(text("""
            INSERT INTO stg_allergy_intolerance (
                source_resource_id,
                allergy_id,
                patient_reference,
                clinical_status,
                verification_status,
                allergy_type,
                category,
                criticality,
                allergen_code,
                allergen_display,
                allergen_system,
                recorded_date,
                onset_datetime,
                resource,
                staged_at
            )
            SELECT
                fr.id,
                fr.resource->>'id',
                fr.resource->'patient'->>'reference',
                fr.resource->'clinicalStatus'->'coding'->0->>'code',
                fr.resource->'verificationStatus'->'coding'->0->>'code',
                fr.resource->>'type',
                fr.resource->'category'->>0,
                fr.resource->>'criticality',
                fr.resource->'code'->'coding'->0->>'code',
                COALESCE(
                    fr.resource->'code'->'coding'->0->>'display',
                    fr.resource->'code'->>'text'
                ),
                fr.resource->'code'->'coding'->0->>'system',
                NULLIF(fr.resource->>'recordedDate', '')::TIMESTAMPTZ,
                NULLIF(fr.resource->>'onsetDateTime', '')::TIMESTAMPTZ,
                fr.resource,
                CURRENT_TIMESTAMP
            FROM fhir_resources fr
            WHERE fr.resource_type = 'AllergyIntolerance'
            ON CONFLICT (source_resource_id)
            DO UPDATE SET
                allergy_id = EXCLUDED.allergy_id,
                patient_reference = EXCLUDED.patient_reference,
                clinical_status = EXCLUDED.clinical_status,
                verification_status = EXCLUDED.verification_status,
                allergy_type = EXCLUDED.allergy_type,
                category = EXCLUDED.category,
                criticality = EXCLUDED.criticality,
                allergen_code = EXCLUDED.allergen_code,
                allergen_display = EXCLUDED.allergen_display,
                allergen_system = EXCLUDED.allergen_system,
                recorded_date = EXCLUDED.recorded_date,
                onset_datetime = EXCLUDED.onset_datetime,
                resource = EXCLUDED.resource,
                staged_at = CURRENT_TIMESTAMP;
        """))

        # 2. Refresh reaction records for the source allergies.
        connection.execute(text("""
            DELETE FROM stg_allergy_manifestations
            WHERE source_resource_id IN (
                SELECT id
                FROM fhir_resources
                WHERE resource_type = 'AllergyIntolerance'
            );
        """))

        connection.execute(text("""
            DELETE FROM stg_allergy_reactions
            WHERE source_resource_id IN (
                SELECT id
                FROM fhir_resources
                WHERE resource_type = 'AllergyIntolerance'
            );
        """))

        # 3. Extract each reaction with its original array position.
        connection.execute(text("""
            INSERT INTO stg_allergy_reactions (
                source_resource_id,
                allergy_id,
                reaction_sequence,
                severity,
                staged_at
            )
            SELECT
                fr.id,
                fr.resource->>'id',
                reaction.ordinality::INTEGER,
                reaction.item->>'severity',
                CURRENT_TIMESTAMP
            FROM fhir_resources fr
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(fr.resource->'reaction', '[]'::JSONB)
                ) WITH ORDINALITY AS reaction(item, ordinality)
            WHERE fr.resource_type = 'AllergyIntolerance';
        """))

        # 4. Extract each manifestation and its coding.
        connection.execute(text("""
            INSERT INTO stg_allergy_manifestations (
                source_resource_id,
                allergy_id,
                reaction_sequence,
                manifestation_sequence,
                manifestation_code,
                manifestation_display,
                manifestation_system,
                staged_at
            )
            SELECT
                fr.id,
                fr.resource->>'id',
                reaction.ordinality::INTEGER,
                manifestation.ordinality::INTEGER,
                coding.item->>'code',
                COALESCE(
                    coding.item->>'display',
                    manifestation.item->>'text'
                ),
                coding.item->>'system',
                CURRENT_TIMESTAMP
            FROM fhir_resources fr
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(fr.resource->'reaction', '[]'::JSONB)
                ) WITH ORDINALITY AS reaction(item, ordinality)
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        reaction.item->'manifestation',
                        '[]'::JSONB
                    )
                ) WITH ORDINALITY AS manifestation(item, ordinality)
            LEFT JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        manifestation.item->'coding',
                        '[]'::JSONB
                    )
                ) AS coding(item)
                ON TRUE
            WHERE fr.resource_type = 'AllergyIntolerance';
        """))

        # 5. Reconcile source and staging counts.
        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'AllergyIntolerance';
        """)).scalar_one()

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_allergy_intolerance;
        """)).scalar_one()

        source_reactions = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources fr
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(fr.resource->'reaction', '[]'::JSONB)
                ) AS reaction(item)
            WHERE fr.resource_type = 'AllergyIntolerance';
        """)).scalar_one()

        staged_reactions = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_allergy_reactions;
        """)).scalar_one()

        source_manifestations = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources fr
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(fr.resource->'reaction', '[]'::JSONB)
                ) AS reaction(item)
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        reaction.item->'manifestation',
                        '[]'::JSONB
                    )
                ) AS manifestation(item)
            CROSS JOIN LATERAL
                jsonb_array_elements(
                    COALESCE(
                        manifestation.item->'coding',
                        '[]'::JSONB
                    )
                ) AS coding(item)
            WHERE fr.resource_type = 'AllergyIntolerance';
        """)).scalar_one()

        staged_manifestations = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_allergy_manifestations;
        """)).scalar_one()

    print("\nEXTRACTION SUMMARY")
    print("-" * 55)
    print(f"Source allergy records:       {source_count}")
    print(f"Staged allergy records:       {staged_count}")
    print(f"Source reactions:             {source_reactions}")
    print(f"Staged reactions:             {staged_reactions}")
    print(f"Source manifestation codings: {source_manifestations}")
    print(f"Staged manifestation codings: {staged_manifestations}")

    allergy_status = source_count == staged_count
    reaction_status = source_reactions == staged_reactions
    manifestation_status = (
        source_manifestations == staged_manifestations
    )

    print("\nRECONCILIATION")
    print("-" * 55)
    print(f"Allergy reconciliation:       {'PASS' if allergy_status else 'FAIL'}")
    print(f"Reaction reconciliation:      {'PASS' if reaction_status else 'FAIL'}")
    print(f"Manifestation reconciliation:  {'PASS' if manifestation_status else 'FAIL'}")

    overall_status = (
        allergy_status
        and reaction_status
        and manifestation_status
    )

    print(f"\nOverall extraction status: {'PASS' if overall_status else 'FAIL'}")

    if not overall_status:
        raise RuntimeError("AllergyIntolerance extraction reconciliation failed.")


if __name__ == "__main__":
    extract_allergy_intolerances()
