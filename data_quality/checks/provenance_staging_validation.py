
from sqlalchemy import text

from ingestion.database import engine


def validate_provenance_staging():

    print("\nPROVENANCE STAGING DATA QUALITY VALIDATION")
    print("=" * 75)

    checks = []

    def run_check(connection, name, query, expected=0):
        actual = connection.execute(text(query)).scalar_one()
        passed = actual == expected

        checks.append({
            "name": name,
            "expected": expected,
            "actual": actual,
            "status": "PASS" if passed else "FAIL",
        })

        print(
            f"{'PASS' if passed else 'FAIL'}: {name:<53} "
            f"Actual: {actual:,} | Expected: {expected:,}"
        )

    with engine.connect() as connection:

        # --------------------------------------------------
        # 1. SOURCE RECONCILIATION
        # --------------------------------------------------

        print("\n1. SOURCE RECONCILIATION")
        print("-" * 75)

        run_check(
            connection,
            "Main Provenance record count mismatch",
            """
            SELECT ABS(
                (SELECT COUNT(*) FROM fhir_resources
                 WHERE resource_type = 'Provenance')
                -
                (SELECT COUNT(*) FROM stg_provenance)
            )
            """
        )

        run_check(
            connection,
            "Target reference count mismatch",
            """
            SELECT ABS(
                (
                    SELECT COALESCE(SUM(
                        jsonb_array_length(
                            CASE
                                WHEN jsonb_typeof(resource->'target') = 'array'
                                THEN resource->'target'
                                ELSE '[]'::jsonb
                            END
                        )
                    ), 0)
                    FROM fhir_resources
                    WHERE resource_type = 'Provenance'
                )
                -
                (SELECT COUNT(*) FROM stg_provenance_targets)
            )
            """
        )

        run_check(
            connection,
            "Agent record count mismatch",
            """
            SELECT ABS(
                (
                    SELECT COALESCE(SUM(
                        jsonb_array_length(
                            CASE
                                WHEN jsonb_typeof(resource->'agent') = 'array'
                                THEN resource->'agent'
                                ELSE '[]'::jsonb
                            END
                        )
                    ), 0)
                    FROM fhir_resources
                    WHERE resource_type = 'Provenance'
                )
                -
                (SELECT COUNT(*) FROM stg_provenance_agents)
            )
            """
        )

        run_check(
            connection,
            "Agent type coding count mismatch",
            """
            SELECT ABS(
                (
                    SELECT COUNT(*)
                    FROM fhir_resources fr
                    CROSS JOIN LATERAL jsonb_array_elements(
                        CASE
                            WHEN jsonb_typeof(fr.resource->'agent') = 'array'
                            THEN fr.resource->'agent'
                            ELSE '[]'::jsonb
                        END
                    ) agent
                    CROSS JOIN LATERAL jsonb_array_elements(
                        CASE
                            WHEN jsonb_typeof(agent->'type'->'coding') = 'array'
                            THEN agent->'type'->'coding'
                            ELSE '[]'::jsonb
                        END
                    ) coding
                    WHERE fr.resource_type = 'Provenance'
                )
                -
                (SELECT COUNT(*)
                 FROM stg_provenance_agent_type_codings)
            )
            """
        )

        run_check(
            connection,
            "Meta profile count mismatch",
            """
            SELECT ABS(
                (
                    SELECT COALESCE(SUM(
                        jsonb_array_length(
                            CASE
                                WHEN jsonb_typeof(resource->'meta'->'profile') = 'array'
                                THEN resource->'meta'->'profile'
                                ELSE '[]'::jsonb
                            END
                        )
                    ), 0)
                    FROM fhir_resources
                    WHERE resource_type = 'Provenance'
                )
                -
                (SELECT COUNT(*) FROM stg_provenance_meta_profiles)
            )
            """
        )

        # --------------------------------------------------
        # 2. DUPLICATE CHECKS
        # --------------------------------------------------

        print("\n2. DUPLICATE CHECKS")
        print("-" * 75)

        duplicate_queries = [
            (
                "Duplicate source resource IDs",
                """
                SELECT COUNT(*)
                FROM (
                    SELECT source_resource_id
                    FROM stg_provenance
                    GROUP BY source_resource_id
                    HAVING COUNT(*) > 1
                ) d
                """
            ),
            (
                "Duplicate target positions",
                """
                SELECT COUNT(*)
                FROM (
                    SELECT provenance_id, target_position
                    FROM stg_provenance_targets
                    GROUP BY provenance_id, target_position
                    HAVING COUNT(*) > 1
                ) d
                """
            ),
            (
                "Duplicate agent positions",
                """
                SELECT COUNT(*)
                FROM (
                    SELECT provenance_id, agent_position
                    FROM stg_provenance_agents
                    GROUP BY provenance_id, agent_position
                    HAVING COUNT(*) > 1
                ) d
                """
            ),
            (
                "Duplicate agent coding positions",
                """
                SELECT COUNT(*)
                FROM (
                    SELECT agent_id, coding_position
                    FROM stg_provenance_agent_type_codings
                    GROUP BY agent_id, coding_position
                    HAVING COUNT(*) > 1
                ) d
                """
            ),
            (
                "Duplicate meta profile positions",
                """
                SELECT COUNT(*)
                FROM (
                    SELECT provenance_id, profile_position
                    FROM stg_provenance_meta_profiles
                    GROUP BY provenance_id, profile_position
                    HAVING COUNT(*) > 1
                ) d
                """
            ),
        ]

        for name, query in duplicate_queries:
            run_check(connection, name, query)

        # --------------------------------------------------
        # 3. REQUIRED FIELD CHECKS
        # --------------------------------------------------

        print("\n3. REQUIRED FIELD CHECKS")
        print("-" * 75)

        missing_queries = [
            (
                "Missing source resource IDs",
                """
                SELECT COUNT(*) FROM stg_provenance
                WHERE source_resource_id IS NULL
                """
            ),
            (
                "Missing recorded timestamps",
                """
                SELECT COUNT(*) FROM stg_provenance
                WHERE recorded IS NULL
                """
            ),
            (
                "Missing original JSON resources",
                """
                SELECT COUNT(*) FROM stg_provenance
                WHERE source_resource IS NULL
                """
            ),
            (
                "Missing target references",
                """
                SELECT COUNT(*) FROM stg_provenance_targets
                WHERE target_reference IS NULL
                   OR TRIM(target_reference) = ''
                """
            ),
            (
                "Missing agent who references",
                """
                SELECT COUNT(*) FROM stg_provenance_agents
                WHERE who_reference IS NULL
                   OR TRIM(who_reference) = ''
                """
            ),
            (
                "Missing agent who displays",
                """
                SELECT COUNT(*) FROM stg_provenance_agents
                WHERE who_display IS NULL
                   OR TRIM(who_display) = ''
                """
            ),
            (
                "Missing onBehalfOf references",
                """
                SELECT COUNT(*) FROM stg_provenance_agents
                WHERE on_behalf_of_reference IS NULL
                   OR TRIM(on_behalf_of_reference) = ''
                """
            ),
            (
                "Missing onBehalfOf displays",
                """
                SELECT COUNT(*) FROM stg_provenance_agents
                WHERE on_behalf_of_display IS NULL
                   OR TRIM(on_behalf_of_display) = ''
                """
            ),
            (
                "Missing agent coding systems",
                """
                SELECT COUNT(*) FROM stg_provenance_agent_type_codings
                WHERE system IS NULL OR TRIM(system) = ''
                """
            ),
            (
                "Missing agent coding codes",
                """
                SELECT COUNT(*) FROM stg_provenance_agent_type_codings
                WHERE code IS NULL OR TRIM(code) = ''
                """
            ),
            (
                "Missing agent coding displays",
                """
                SELECT COUNT(*) FROM stg_provenance_agent_type_codings
                WHERE display IS NULL OR TRIM(display) = ''
                """
            ),
            (
                "Missing meta profile URLs",
                """
                SELECT COUNT(*) FROM stg_provenance_meta_profiles
                WHERE profile_url IS NULL OR TRIM(profile_url) = ''
                """
            ),
        ]

        for name, query in missing_queries:
            run_check(connection, name, query)

        # --------------------------------------------------
        # 4. FOREIGN KEY INTEGRITY
        # --------------------------------------------------

        print("\n4. FOREIGN KEY INTEGRITY")
        print("-" * 75)

        orphan_queries = [
            (
                "Targets without parent Provenance",
                """
                SELECT COUNT(*)
                FROM stg_provenance_targets c
                LEFT JOIN stg_provenance p
                    ON c.provenance_id = p.provenance_id
                WHERE p.provenance_id IS NULL
                """
            ),
            (
                "Agents without parent Provenance",
                """
                SELECT COUNT(*)
                FROM stg_provenance_agents c
                LEFT JOIN stg_provenance p
                    ON c.provenance_id = p.provenance_id
                WHERE p.provenance_id IS NULL
                """
            ),
            (
                "Codings without parent agent",
                """
                SELECT COUNT(*)
                FROM stg_provenance_agent_type_codings c
                LEFT JOIN stg_provenance_agents a
                    ON c.agent_id = a.agent_id
                WHERE a.agent_id IS NULL
                """
            ),
            (
                "Profiles without parent Provenance",
                """
                SELECT COUNT(*)
                FROM stg_provenance_meta_profiles c
                LEFT JOIN stg_provenance p
                    ON c.provenance_id = p.provenance_id
                WHERE p.provenance_id IS NULL
                """
            ),
        ]

        for name, query in orphan_queries:
            run_check(connection, name, query)

        # --------------------------------------------------
        # 5. SOURCE JSON CONSISTENCY
        # --------------------------------------------------

        print("\n5. SOURCE JSON CONSISTENCY")
        print("-" * 75)

        run_check(
            connection,
            "Original Provenance JSON mismatches",
            """
            SELECT COUNT(*)
            FROM stg_provenance s
            JOIN fhir_resources f
                ON s.source_resource_id = f.id
            WHERE f.resource_type = 'Provenance'
              AND s.source_resource IS DISTINCT FROM f.resource
            """
        )

        run_check(
            connection,
            "Missing source Provenance records",
            """
            SELECT COUNT(*)
            FROM fhir_resources f
            LEFT JOIN stg_provenance s
                ON f.id = s.source_resource_id
            WHERE f.resource_type = 'Provenance'
              AND s.provenance_id IS NULL
            """
        )

        run_check(
            connection,
            "Invalid staged resource types",
            """
            SELECT COUNT(*)
            FROM stg_provenance
            WHERE source_resource->>'resourceType' <> 'Provenance'
               OR source_resource->>'resourceType' IS NULL
            """
        )

        # --------------------------------------------------
        # 6. AGENT ROLE VALIDATION
        # --------------------------------------------------

        print("\n6. AGENT ROLE VALIDATION")
        print("-" * 75)

        run_check(
            connection,
            "Unexpected agent role codes",
            """
            SELECT COUNT(*)
            FROM stg_provenance_agent_type_codings
            WHERE code NOT IN ('author', 'transmitter')
               OR code IS NULL
            """
        )

        run_check(
            connection,
            "Incorrect agent role distribution",
            """
            SELECT ABS(
                (
                    SELECT COUNT(*)
                    FROM stg_provenance_agent_type_codings
                    WHERE code = 'author'
                ) - 115
            )
            +
            ABS(
                (
                    SELECT COUNT(*)
                    FROM stg_provenance_agent_type_codings
                    WHERE code = 'transmitter'
                ) - 115
            )
            """
        )

        # --------------------------------------------------
        # 7. FINAL SUMMARY
        # --------------------------------------------------

    total_checks = len(checks)
    passed_checks = sum(
        1 for check in checks if check["status"] == "PASS"
    )
    failed_checks = total_checks - passed_checks

    status = "PASS" if failed_checks == 0 else "FAIL"

    print("\nPROVENANCE VALIDATION SUMMARY")
    print("=" * 75)
    print(f"Total checks : {total_checks}")
    print(f"Passed       : {passed_checks}")
    print(f"Failed       : {failed_checks}")
    print(f"Status       : {status}")

    print("=" * 75)

    return {
        "validator": "Provenance Staging Validation",
        "status": status,
        "total_checks": total_checks,
        "passed": passed_checks,
        "failed": failed_checks,
        "checks": checks,
    }


if __name__ == "__main__":
    validate_provenance_staging()
