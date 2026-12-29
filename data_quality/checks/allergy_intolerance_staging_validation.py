
from sqlalchemy import text

from ingestion.database import engine


def validate_allergy_intolerance_staging():

    print("\nALLERGY INTOLERANCE STAGING VALIDATION")
    print("=" * 55)

    with engine.connect() as connection:

        # 1. Source and staging reconciliation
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

        # 2. Main allergy field validation
        field_errors = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (
                    WHERE allergy_id IS NULL OR allergy_id = ''
                ) AS missing_allergy_ids,

                COUNT(*) FILTER (
                    WHERE patient_reference IS NULL
                       OR patient_reference = ''
                ) AS missing_patient_references,

                COUNT(*) FILTER (
                    WHERE allergen_code IS NULL OR allergen_code = ''
                ) AS missing_allergen_codes,

                COUNT(*) FILTER (
                    WHERE allergen_display IS NULL
                       OR allergen_display = ''
                ) AS missing_allergen_displays,

                COUNT(*) FILTER (
                    WHERE allergen_system IS NULL
                       OR allergen_system = ''
                ) AS missing_allergen_systems,

                COUNT(*) FILTER (
                    WHERE recorded_date IS NULL
                ) AS missing_recorded_dates
            FROM stg_allergy_intolerance;
        """)).mappings().one()

        duplicate_allergy_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT allergy_id
                FROM stg_allergy_intolerance
                GROUP BY allergy_id
                HAVING COUNT(*) > 1
            ) duplicates;
        """)).scalar_one()

        # 3. Reaction validation
        reaction_errors = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (
                    WHERE severity IS NULL OR severity = ''
                ) AS missing_reaction_severity,

                COUNT(*) FILTER (
                    WHERE allergy_id IS NULL OR allergy_id = ''
                ) AS missing_reaction_allergy_ids
            FROM stg_allergy_reactions;
        """)).mappings().one()

        duplicate_reaction_positions = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT source_resource_id, reaction_sequence
                FROM stg_allergy_reactions
                GROUP BY source_resource_id, reaction_sequence
                HAVING COUNT(*) > 1
            ) duplicates;
        """)).scalar_one()

        # 4. Manifestation validation
        manifestation_errors = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (
                    WHERE manifestation_code IS NULL
                       OR manifestation_code = ''
                ) AS missing_manifestation_codes,

                COUNT(*) FILTER (
                    WHERE manifestation_display IS NULL
                       OR manifestation_display = ''
                ) AS missing_manifestation_displays,

                COUNT(*) FILTER (
                    WHERE manifestation_system IS NULL
                       OR manifestation_system = ''
                ) AS missing_manifestation_systems
            FROM stg_allergy_manifestations;
        """)).mappings().one()

        duplicate_manifestation_positions = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT
                    source_resource_id,
                    reaction_sequence,
                    manifestation_sequence
                FROM stg_allergy_manifestations
                GROUP BY
                    source_resource_id,
                    reaction_sequence,
                    manifestation_sequence
                HAVING COUNT(*) > 1
            ) duplicates;
        """)).scalar_one()

        # 5. Validate Patient references against staged Patients
        invalid_patient_references = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_allergy_intolerance allergy
            WHERE NOT EXISTS (
                SELECT 1
                FROM fhir_resources patient
                WHERE patient.resource_type = 'Patient'
                  AND allergy.patient_reference =
                      'urn:uuid:' || patient.full_url
            )
            AND NOT EXISTS (
                SELECT 1
                FROM fhir_resources patient
                WHERE patient.resource_type = 'Patient'
                  AND allergy.patient_reference = patient.full_url
            );
        """)).scalar_one()

        # 6. Validate source-resource links
        invalid_source_links = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_allergy_intolerance staging
            LEFT JOIN fhir_resources source
                ON staging.source_resource_id = source.id
            WHERE source.id IS NULL
               OR source.resource_type <> 'AllergyIntolerance';
        """)).scalar_one()

        invalid_reaction_source_links = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_allergy_reactions reaction
            LEFT JOIN fhir_resources source
                ON reaction.source_resource_id = source.id
            WHERE source.id IS NULL
               OR source.resource_type <> 'AllergyIntolerance';
        """)).scalar_one()

        invalid_manifestation_source_links = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_allergy_manifestations manifestation
            LEFT JOIN fhir_resources source
                ON manifestation.source_resource_id = source.id
            WHERE source.id IS NULL
               OR source.resource_type <> 'AllergyIntolerance';
        """)).scalar_one()

        # 7. Validate child-to-parent relationships
        invalid_reaction_parents = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_allergy_reactions reaction
            LEFT JOIN stg_allergy_intolerance allergy
                ON reaction.source_resource_id =
                   allergy.source_resource_id
            WHERE allergy.source_resource_id IS NULL
               OR reaction.allergy_id <> allergy.allergy_id;
        """)).scalar_one()

        invalid_manifestation_parents = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_allergy_manifestations manifestation
            LEFT JOIN stg_allergy_reactions reaction
                ON manifestation.source_resource_id =
                   reaction.source_resource_id
               AND manifestation.reaction_sequence =
                   reaction.reaction_sequence
            WHERE reaction.id IS NULL
               OR manifestation.allergy_id <> reaction.allergy_id;
        """)).scalar_one()

    # 8. Print validation report
    print("\nRECORD RECONCILIATION")
    print("-" * 55)
    print(f"Source allergies: {source_count}")
    print(f"Staged allergies: {staged_count}")
    print(f"Source reactions: {source_reactions}")
    print(f"Staged reactions: {staged_reactions}")
    print(f"Source manifestation codings: {source_manifestations}")
    print(f"Staged manifestation codings: {staged_manifestations}")

    print("\nFIELD VALIDATION")
    print("-" * 55)

    for field, count in field_errors.items():
        print(f"{field}: {count}")

    print(f"duplicate_allergy_ids: {duplicate_allergy_ids}")
    print(f"invalid_patient_references: {invalid_patient_references}")

    print("\nREACTION VALIDATION")
    print("-" * 55)

    for field, count in reaction_errors.items():
        print(f"{field}: {count}")

    print(
        f"duplicate_reaction_positions: "
        f"{duplicate_reaction_positions}"
    )

    print("\nMANIFESTATION VALIDATION")
    print("-" * 55)

    for field, count in manifestation_errors.items():
        print(f"{field}: {count}")

    print(
        f"duplicate_manifestation_positions: "
        f"{duplicate_manifestation_positions}"
    )

    print("\nRELATIONSHIP VALIDATION")
    print("-" * 55)
    print(f"Invalid allergy source links: {invalid_source_links}")
    print(f"Invalid reaction source links: {invalid_reaction_source_links}")
    print(
        f"Invalid manifestation source links: "
        f"{invalid_manifestation_source_links}"
    )
    print(f"Invalid reaction parents: {invalid_reaction_parents}")
    print(
        f"Invalid manifestation parents: "
        f"{invalid_manifestation_parents}"
    )

    # Missing reaction or onset information is not automatically an error.
    passed = (
        source_count == staged_count
        and source_reactions == staged_reactions
        and source_manifestations == staged_manifestations
        and all(value == 0 for value in field_errors.values())
        and duplicate_allergy_ids == 0
        and invalid_patient_references == 0
        and all(value == 0 for value in reaction_errors.values())
        and duplicate_reaction_positions == 0
        and all(value == 0 for value in manifestation_errors.values())
        and duplicate_manifestation_positions == 0
        and invalid_source_links == 0
        and invalid_reaction_source_links == 0
        and invalid_manifestation_source_links == 0
        and invalid_reaction_parents == 0
        and invalid_manifestation_parents == 0
    )

    print("\nOVERALL VALIDATION STATUS")
    print("-" * 55)
    print("PASS" if passed else "FAIL")

    return {
        "check_name": "allergy_intolerance_staging_validation",
        "status": "PASS" if passed else "FAIL",
        "source_records": source_count,
        "staged_records": staged_count,
        "source_reactions": source_reactions,
        "staged_reactions": staged_reactions,
        "source_manifestations": source_manifestations,
        "staged_manifestations": staged_manifestations,
        "passed": passed,
    }


if __name__ == "__main__":
    validate_allergy_intolerance_staging()
