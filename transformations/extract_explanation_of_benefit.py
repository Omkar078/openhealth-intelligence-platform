
import json
import re

from sqlalchemy import text

from ingestion.database import engine




def get_codings(concept):
    """Return coding entries from a FHIR CodeableConcept."""

    if not isinstance(concept, dict):
        return []

    codings = concept.get("coding", [])

    return codings if isinstance(codings, list) else []


def get_reference(value):
    """Extract reference and display from a FHIR Reference."""

    if not isinstance(value, dict):
        return None, None

    return value.get("reference"), value.get("display")



import re


def bulk_insert(connection, statement, rows, batch_size=250):
    """Insert multiple rows using multi-row SQL statements."""

    if not rows:
        return

    values_match = re.search(r"\bVALUES\s*", statement, re.IGNORECASE)

    if not values_match:
        raise ValueError("INSERT statement does not contain VALUES.")

    opening = values_match.end()

    if statement[opening] != "(":
        raise ValueError("Could not locate VALUES parameter block.")

    depth = 0
    closing = None

    for index in range(opening, len(statement)):
        if statement[index] == "(":
            depth += 1
        elif statement[index] == ")":
            depth -= 1

            if depth == 0:
                closing = index
                break

    if closing is None:
        raise ValueError("Could not parse INSERT VALUES block.")

    values_template = statement[opening:closing + 1]
    prefix = statement[:opening]
    suffix = statement[closing + 1:]

    parameter_names = re.findall(
        r"(?<!:):([A-Za-z_][A-Za-z0-9_]*)",
        values_template
    )

    if not parameter_names:
        raise ValueError("No named parameters found in INSERT statement.")

    total = len(rows)

    table_name = statement.split("INSERT INTO", 1)[1].split("(", 1)[0].strip()

    print(f"\nInserting into {table_name}: {total:,} rows", flush=True)

    for batch_start in range(0, total, batch_size):

        batch = rows[batch_start:batch_start + batch_size]

        parameter_values = {}
        value_blocks = []

        for row_index, row in enumerate(batch):

            def replace_parameter(match):
                name = match.group(1)
                new_name = f"{name}_{row_index}"

                parameter_values[new_name] = row[name]

                return f":{new_name}"

            row_sql = re.sub(
                r"(?<!:):([A-Za-z_][A-Za-z0-9_]*)",
                replace_parameter,
                values_template
            )

            value_blocks.append(row_sql)

        batch_statement = (
            prefix
            + ", ".join(value_blocks)
            + suffix
        )

        connection.execute(
            text(batch_statement),
            parameter_values
        )

        inserted = min(batch_start + len(batch), total)

        print(
            f"  Progress: {inserted:,}/{total:,}",
            flush=True
        )

    print(f"Completed {table_name}.", flush=True)



def get_parent_mapping(connection, table, id_column, key_columns):
    """
    Retrieve generated identity IDs and map them to natural keys.

    Example:
    (eob_id, sequence) -> item_id
    """

    columns = ", ".join([id_column] + key_columns)

    result = connection.execute(
        text(f"SELECT {columns} FROM {table}")
    ).fetchall()

    mapping = {}

    for row in result:
        generated_id = row[0]
        key = tuple(row[index + 1] for index in range(len(key_columns)))

        mapping[key] = generated_id

    return mapping


def extract_explanation_of_benefit():

    print("\n" + "=" * 75)
    print("EXPLANATION OF BENEFIT EXTRACTION")
    print("=" * 75)

    with engine.connect() as connection:

        source_records = connection.execute(
            text("""
                SELECT
                    id::TEXT AS source_resource_id,
                    resource
                FROM fhir_resources
                WHERE resource_type = 'ExplanationOfBenefit'
                ORDER BY id
            """)
        ).fetchall()

    print(f"\nSource EOB records: {len(source_records):,}")

    if not source_records:
        print("No ExplanationOfBenefit resources found.")
        return

    # ---------------------------------------------------------
    # RECORD COLLECTIONS
    # ---------------------------------------------------------

    eob_rows = []
    identifier_rows = []
    type_coding_rows = []

    care_team_rows = []
    care_team_coding_rows = []

    diagnosis_rows = []
    diagnosis_type_coding_rows = []

    item_rows = []
    item_category_coding_rows = []
    item_product_coding_rows = []
    item_location_coding_rows = []
    item_encounter_rows = []
    item_information_sequence_rows = []
    item_diagnosis_sequence_rows = []

    adjudication_rows = []
    adjudication_coding_rows = []

    total_rows = []
    total_coding_rows = []

    insurance_rows = []
    contained_rows = []

    # ---------------------------------------------------------
    # 1. PROCESS SOURCE RESOURCES
    # ---------------------------------------------------------

    for source_record in source_records:

        source_resource_id = source_record.source_resource_id
        resource = source_record.resource

        eob_id = resource.get("id")

        if not eob_id:
            raise ValueError(
                f"Missing EOB resource ID for source record "
                f"{source_resource_id}"
            )

        patient_reference, patient_display = get_reference(
            resource.get("patient")
        )

        provider_reference, provider_display = get_reference(
            resource.get("provider")
        )

        insurer_reference, insurer_display = get_reference(
            resource.get("insurer")
        )

        facility_reference, facility_display = get_reference(
            resource.get("facility")
        )

        claim_reference, claim_display = get_reference(
            resource.get("claim")
        )

        referral_reference, _ = get_reference(
            resource.get("referral")
        )

        created = resource.get("created")

        billable_period = resource.get("billablePeriod") or {}

        payment = resource.get("payment") or {}
        payment_amount = payment.get("amount") or {}

        # -----------------------------------------------------
        # MAIN EOB
        # -----------------------------------------------------

        eob_rows.append({
            "eob_id": eob_id,
            "source_resource_id": source_resource_id,
            "status": resource.get("status"),
            "use_type": resource.get("use"),
            "outcome": resource.get("outcome"),
            "patient_reference": patient_reference,
            "patient_display": patient_display,
            "provider_reference": provider_reference,
            "provider_display": provider_display,
            "insurer_reference": insurer_reference,
            "insurer_display": insurer_display,
            "facility_reference": facility_reference,
            "facility_display": facility_display,
            "claim_reference": claim_reference,
            "claim_display": claim_display,
            "referral_reference": referral_reference,
            "created": created,
            "billable_period_start": billable_period.get("start"),
            "billable_period_end": billable_period.get("end"),
            "payment_value": payment_amount.get("value"),
            "payment_currency": payment_amount.get("currency"),
            "source_resource": json.dumps(resource),
        })

        # -----------------------------------------------------
        # 2. IDENTIFIERS
        # -----------------------------------------------------

        for position, identifier in enumerate(
            resource.get("identifier", []), start=1
        ):

            identifier_rows.append({
                "eob_id": eob_id,
                "identifier_system": identifier.get("system"),
                "identifier_value": identifier.get("value"),
                "identifier_position": position,
            })

        # -----------------------------------------------------
        # 3. EOB TYPE CODINGS
        # -----------------------------------------------------

        for position, coding in enumerate(
            get_codings(resource.get("type")), start=1
        ):

            type_coding_rows.append({
                "eob_id": eob_id,
                "coding_system": coding.get("system"),
                "coding_code": coding.get("code"),
                "coding_display": coding.get("display"),
                "coding_position": position,
            })

        # -----------------------------------------------------
        # 4. CARE TEAM
        # -----------------------------------------------------

        for care_team in resource.get("careTeam", []):

            provider_ref, provider_disp = get_reference(
                care_team.get("provider")
            )

            care_team_rows.append({
                "eob_id": eob_id,
                "sequence": care_team.get("sequence"),
                "provider_reference": provider_ref,
                "provider_display": provider_disp,
            })

        # -----------------------------------------------------
        # 5. DIAGNOSES
        # -----------------------------------------------------

        for diagnosis in resource.get("diagnosis", []):

            diagnosis_ref, diagnosis_disp = get_reference(
                diagnosis.get("diagnosisReference")
            )

            diagnosis_rows.append({
                "eob_id": eob_id,
                "sequence": diagnosis.get("sequence"),
                "diagnosis_reference": diagnosis_ref,
                "diagnosis_display": diagnosis_disp,
            })

        # -----------------------------------------------------
        # 6. EOB ITEMS
        # -----------------------------------------------------

        for item in resource.get("item", []):

            sequence = item.get("sequence")

            if sequence is None:
                raise ValueError(
                    f"Missing item sequence in EOB {eob_id}"
                )

            serviced_period = item.get("servicedPeriod") or {}
            net = item.get("net") or {}
            product = item.get("productOrService") or {}

            item_rows.append({
                "eob_id": eob_id,
                "sequence": sequence,
                "product_text": product.get("text"),
                "serviced_period_start": serviced_period.get("start"),
                "serviced_period_end": serviced_period.get("end"),
                "net_value": net.get("value"),
                "net_currency": net.get("currency"),
            })

        # -----------------------------------------------------
        # 7. TOTALS
        # -----------------------------------------------------

        for position, total in enumerate(
            resource.get("total", []), start=1
        ):

            amount = total.get("amount") or {}
            category = total.get("category") or {}

            total_rows.append({
                "eob_id": eob_id,
                "amount_value": amount.get("value"),
                "amount_currency": amount.get("currency"),
                "category_text": category.get("text"),
                "total_position": position,
            })

        # -----------------------------------------------------
        # 8. INSURANCE
        # -----------------------------------------------------

        for position, insurance in enumerate(
            resource.get("insurance", []), start=1
        ):

            coverage_ref, coverage_disp = get_reference(
                insurance.get("coverage")
            )

            insurance_rows.append({
                "eob_id": eob_id,
                "focal": insurance.get("focal"),
                "coverage_reference": coverage_ref,
                "coverage_display": coverage_disp,
                "insurance_position": position,
            })

        # -----------------------------------------------------
        # 9. CONTAINED RESOURCES
        # -----------------------------------------------------

        for position, contained in enumerate(
            resource.get("contained", []), start=1
        ):

            contained_rows.append({
                "eob_id": eob_id,
                "contained_resource_id": contained.get("id"),
                "contained_resource_type": contained.get("resourceType"),
                "contained_resource": json.dumps(contained),
                "contained_position": position,
            })

    print("\nSource parsing completed.")

    # ---------------------------------------------------------
    # INSERT INTO DATABASE
    # ---------------------------------------------------------

    with engine.begin() as connection:

        # -----------------------------------------------------
        # 1. MAIN EOB
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob (
                eob_id,
                source_resource_id,
                status,
                use_type,
                outcome,
                patient_reference,
                patient_display,
                provider_reference,
                provider_display,
                insurer_reference,
                insurer_display,
                facility_reference,
                facility_display,
                claim_reference,
                claim_display,
                referral_reference,
                created,
                billable_period_start,
                billable_period_end,
                payment_value,
                payment_currency,
                source_resource
            )
            VALUES (
                :eob_id,
                :source_resource_id,
                :status,
                :use_type,
                :outcome,
                :patient_reference,
                :patient_display,
                :provider_reference,
                :provider_display,
                :insurer_reference,
                :insurer_display,
                :facility_reference,
                :facility_display,
                :claim_reference,
                :claim_display,
                :referral_reference,
                :created,
                :billable_period_start,
                :billable_period_end,
                :payment_value,
                :payment_currency,
                CAST(:source_resource AS JSONB)
            )
            """,
            eob_rows,
        )

        # -----------------------------------------------------
        # 2. IDENTIFIERS
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_identifiers (
                eob_id,
                identifier_system,
                identifier_value,
                identifier_position
            )
            VALUES (
                :eob_id,
                :identifier_system,
                :identifier_value,
                :identifier_position
            )
            """,
            identifier_rows,
        )

        # -----------------------------------------------------
        # 3. TYPE CODINGS
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_type_codings (
                eob_id,
                coding_system,
                coding_code,
                coding_display,
                coding_position
            )
            VALUES (
                :eob_id,
                :coding_system,
                :coding_code,
                :coding_display,
                :coding_position
            )
            """,
            type_coding_rows,
        )

        # -----------------------------------------------------
        # 4. CARE TEAM
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_care_team (
                eob_id,
                sequence,
                provider_reference,
                provider_display
            )
            VALUES (
                :eob_id,
                :sequence,
                :provider_reference,
                :provider_display
            )
            """,
            care_team_rows,
        )

        care_team_mapping = get_parent_mapping(
            connection,
            "stg_eob_care_team",
            "care_team_id",
            ["eob_id", "sequence"],
        )

        # -----------------------------------------------------
        # 5. DIAGNOSES
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_diagnoses (
                eob_id,
                sequence,
                diagnosis_reference,
                diagnosis_display
            )
            VALUES (
                :eob_id,
                :sequence,
                :diagnosis_reference,
                :diagnosis_display
            )
            """,
            diagnosis_rows,
        )

        diagnosis_mapping = get_parent_mapping(
            connection,
            "stg_eob_diagnoses",
            "diagnosis_id",
            ["eob_id", "sequence"],
        )

        # -----------------------------------------------------
        # 6. ITEMS
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_items (
                eob_id,
                sequence,
                product_text,
                serviced_period_start,
                serviced_period_end,
                net_value,
                net_currency
            )
            VALUES (
                :eob_id,
                :sequence,
                :product_text,
                :serviced_period_start,
                :serviced_period_end,
                :net_value,
                :net_currency
            )
            """,
            item_rows,
        )

        item_mapping = get_parent_mapping(
            connection,
            "stg_eob_items",
            "item_id",
            ["eob_id", "sequence"],
        )

        # -----------------------------------------------------
        # 7. ITEM NESTED COLLECTIONS
        # -----------------------------------------------------

        for source_record in source_records:

            resource = source_record.resource
            eob_id = resource["id"]

            for item in resource.get("item", []):

                item_sequence = item.get("sequence")

                item_id = item_mapping.get(
                    (eob_id, item_sequence)
                )

                if item_id is None:
                    raise ValueError(
                        f"Could not find staged item: "
                        f"{eob_id}, sequence {item_sequence}"
                    )

                # ITEM CATEGORY CODINGS

                for position, coding in enumerate(
                    get_codings(item.get("category")), start=1
                ):

                    item_category_coding_rows.append({
                        "item_id": item_id,
                        "coding_system": coding.get("system"),
                        "coding_code": coding.get("code"),
                        "coding_display": coding.get("display"),
                        "coding_position": position,
                    })

                # ITEM PRODUCT CODINGS

                for position, coding in enumerate(
                    get_codings(item.get("productOrService")), start=1
                ):

                    item_product_coding_rows.append({
                        "item_id": item_id,
                        "coding_system": coding.get("system"),
                        "coding_code": coding.get("code"),
                        "coding_display": coding.get("display"),
                        "coding_position": position,
                    })

                # ITEM LOCATION CODINGS

                for position, coding in enumerate(
                    get_codings(item.get("locationCodeableConcept")),
                    start=1,
                ):

                    item_location_coding_rows.append({
                        "item_id": item_id,
                        "coding_system": coding.get("system"),
                        "coding_code": coding.get("code"),
                        "coding_display": coding.get("display"),
                        "coding_position": position,
                    })

                # ITEM ENCOUNTERS

                for position, encounter in enumerate(
                    item.get("encounter", []), start=1
                ):

                    encounter_ref, encounter_disp = get_reference(
                        encounter
                    )

                    item_encounter_rows.append({
                        "item_id": item_id,
                        "encounter_reference": encounter_ref,
                        "encounter_display": encounter_disp,
                        "encounter_position": position,
                    })

                # INFORMATION SEQUENCES

                for sequence in item.get("informationSequence", []):

                    item_information_sequence_rows.append({
                        "item_id": item_id,
                        "information_sequence": sequence,
                    })

                # DIAGNOSIS SEQUENCES

                for sequence in item.get("diagnosisSequence", []):

                    item_diagnosis_sequence_rows.append({
                        "item_id": item_id,
                        "diagnosis_sequence": sequence,
                    })

                # ADJUDICATIONS

                for position, adjudication in enumerate(
                    item.get("adjudication", []), start=1
                ):

                    amount = adjudication.get("amount") or {}

                    adjudication_rows.append({
                        "item_id": item_id,
                        "amount_value": amount.get("value"),
                        "amount_currency": amount.get("currency"),
                        "adjudication_position": position,
                    })

        # -----------------------------------------------------
        # 8. ADJUDICATIONS
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_item_adjudications (
                item_id,
                amount_value,
                amount_currency,
                adjudication_position
            )
            VALUES (
                :item_id,
                :amount_value,
                :amount_currency,
                :adjudication_position
            )
            """,
            adjudication_rows,
        )

        adjudication_mapping = get_parent_mapping(
            connection,
            "stg_eob_item_adjudications",
            "adjudication_id",
            ["item_id", "adjudication_position"],
        )

        # -----------------------------------------------------
        # 9. ADJUDICATION CATEGORY CODINGS
        # -----------------------------------------------------

        for source_record in source_records:

            resource = source_record.resource
            eob_id = resource["id"]

            for item in resource.get("item", []):

                item_id = item_mapping[
                    (eob_id, item["sequence"])
                ]

                for position, adjudication in enumerate(
                    item.get("adjudication", []), start=1
                ):

                    adjudication_id = adjudication_mapping.get(
                        (item_id, position)
                    )

                    if adjudication_id is None:
                        raise ValueError(
                            f"Missing adjudication ID for item "
                            f"{item_id}, position {position}"
                        )

                    for coding_position, coding in enumerate(
                        get_codings(adjudication.get("category")),
                        start=1,
                    ):

                        adjudication_coding_rows.append({
                            "adjudication_id": adjudication_id,
                            "coding_system": coding.get("system"),
                            "coding_code": coding.get("code"),
                            "coding_display": coding.get("display"),
                            "coding_position": coding_position,
                        })

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_item_adjudication_category_codings (
                adjudication_id,
                coding_system,
                coding_code,
                coding_display,
                coding_position
            )
            VALUES (
                :adjudication_id,
                :coding_system,
                :coding_code,
                :coding_display,
                :coding_position
            )
            """,
            adjudication_coding_rows,
        )

        # -----------------------------------------------------
        # 10. TOTALS
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_totals (
                eob_id,
                amount_value,
                amount_currency,
                category_text,
                total_position
            )
            VALUES (
                :eob_id,
                :amount_value,
                :amount_currency,
                :category_text,
                :total_position
            )
            """,
            total_rows,
        )

        total_mapping = get_parent_mapping(
            connection,
            "stg_eob_totals",
            "total_id",
            ["eob_id", "total_position"],
        )

        # -----------------------------------------------------
        # 11. TOTAL CATEGORY CODINGS
        # -----------------------------------------------------

        for source_record in source_records:

            resource = source_record.resource
            eob_id = resource["id"]

            for position, total in enumerate(
                resource.get("total", []), start=1
            ):

                total_id = total_mapping.get(
                    (eob_id, position)
                )

                if total_id is None:
                    raise ValueError(
                        f"Missing total ID for EOB {eob_id}"
                    )

                for coding_position, coding in enumerate(
                    get_codings(total.get("category")),
                    start=1,
                ):

                    total_coding_rows.append({
                        "total_id": total_id,
                        "coding_system": coding.get("system"),
                        "coding_code": coding.get("code"),
                        "coding_display": coding.get("display"),
                        "coding_position": coding_position,
                    })

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_total_category_codings (
                total_id,
                coding_system,
                coding_code,
                coding_display,
                coding_position
            )
            VALUES (
                :total_id,
                :coding_system,
                :coding_code,
                :coding_display,
                :coding_position
            )
            """,
            total_coding_rows,
        )

        # -----------------------------------------------------
        # 12. INSURANCE
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_insurance (
                eob_id,
                focal,
                coverage_reference,
                coverage_display,
                insurance_position
            )
            VALUES (
                :eob_id,
                :focal,
                :coverage_reference,
                :coverage_display,
                :insurance_position
            )
            """,
            insurance_rows,
        )

        # -----------------------------------------------------
        # 13. CONTAINED RESOURCES
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_contained_resources (
                eob_id,
                contained_resource_id,
                contained_resource_type,
                contained_resource,
                contained_position
            )
            VALUES (
                :eob_id,
                :contained_resource_id,
                :contained_resource_type,
                CAST(:contained_resource AS JSONB),
                :contained_position
            )
            """,
            contained_rows,
        )

        # -----------------------------------------------------
        # 14. CARE TEAM ROLE CODINGS
        # -----------------------------------------------------

        for source_record in source_records:

            resource = source_record.resource
            eob_id = resource["id"]

            for care_team in resource.get("careTeam", []):

                sequence = care_team.get("sequence")

                care_team_id = care_team_mapping.get(
                    (eob_id, sequence)
                )

                if care_team_id is None:
                    raise ValueError(
                        f"Missing care team ID for EOB {eob_id}"
                    )

                for position, coding in enumerate(
                    get_codings(care_team.get("role")), start=1
                ):

                    care_team_coding_rows.append({
                        "care_team_id": care_team_id,
                        "coding_system": coding.get("system"),
                        "coding_code": coding.get("code"),
                        "coding_display": coding.get("display"),
                        "coding_position": position,
                    })

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_care_team_role_codings (
                care_team_id,
                coding_system,
                coding_code,
                coding_display,
                coding_position
            )
            VALUES (
                :care_team_id,
                :coding_system,
                :coding_code,
                :coding_display,
                :coding_position
            )
            """,
            care_team_coding_rows,
        )

        # -----------------------------------------------------
        # 15. DIAGNOSIS TYPE CODINGS
        # -----------------------------------------------------

        for source_record in source_records:

            resource = source_record.resource
            eob_id = resource["id"]

            for diagnosis in resource.get("diagnosis", []):

                sequence = diagnosis.get("sequence")

                diagnosis_id = diagnosis_mapping.get(
                    (eob_id, sequence)
                )

                if diagnosis_id is None:
                    raise ValueError(
                        f"Missing diagnosis ID for EOB {eob_id}"
                    )

                diagnosis_types = diagnosis.get("type", [])

                for type_position, diagnosis_type in enumerate(
                    diagnosis_types, start=1
                ):

                    for coding_position, coding in enumerate(
                        get_codings(diagnosis_type), start=1
                    ):

                        diagnosis_type_coding_rows.append({
                            "diagnosis_id": diagnosis_id,
                            "coding_system": coding.get("system"),
                            "coding_code": coding.get("code"),
                            "coding_display": coding.get("display"),
                            "coding_position": coding_position,
                            "type_position": type_position,
                        })

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_diagnosis_type_codings (
                diagnosis_id,
                coding_system,
                coding_code,
                coding_display,
                coding_position,
                type_position
            )
            VALUES (
                :diagnosis_id,
                :coding_system,
                :coding_code,
                :coding_display,
                :coding_position,
                :type_position
            )
            """,
            diagnosis_type_coding_rows,
        )

        # -----------------------------------------------------
        # 16. INSERT ITEM CODING AND SEQUENCE TABLES
        # -----------------------------------------------------

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_item_category_codings (
                item_id,
                coding_system,
                coding_code,
                coding_display,
                coding_position
            )
            VALUES (
                :item_id,
                :coding_system,
                :coding_code,
                :coding_display,
                :coding_position
            )
            """,
            item_category_coding_rows,
        )

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_item_product_codings (
                item_id,
                coding_system,
                coding_code,
                coding_display,
                coding_position
            )
            VALUES (
                :item_id,
                :coding_system,
                :coding_code,
                :coding_display,
                :coding_position
            )
            """,
            item_product_coding_rows,
        )

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_item_location_codings (
                item_id,
                coding_system,
                coding_code,
                coding_display,
                coding_position
            )
            VALUES (
                :item_id,
                :coding_system,
                :coding_code,
                :coding_display,
                :coding_position
            )
            """,
            item_location_coding_rows,
        )

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_item_encounters (
                item_id,
                encounter_reference,
                encounter_display,
                encounter_position
            )
            VALUES (
                :item_id,
                :encounter_reference,
                :encounter_display,
                :encounter_position
            )
            """,
            item_encounter_rows,
        )

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_item_information_sequences (
                item_id,
                information_sequence
            )
            VALUES (
                :item_id,
                :information_sequence
            )
            """,
            item_information_sequence_rows,
        )

        bulk_insert(
            connection,
            """
            INSERT INTO stg_eob_item_diagnosis_sequences (
                item_id,
                diagnosis_sequence
            )
            VALUES (
                :item_id,
                :diagnosis_sequence
            )
            """,
            item_diagnosis_sequence_rows,
        )

    # ---------------------------------------------------------
    # EXTRACTION SUMMARY
    # ---------------------------------------------------------

    extraction_counts = {
        "EOB records": len(eob_rows),
        "Identifiers": len(identifier_rows),
        "Type codings": len(type_coding_rows),
        "Care teams": len(care_team_rows),
        "Care team role codings": len(care_team_coding_rows),
        "Diagnoses": len(diagnosis_rows),
        "Diagnosis type codings": len(diagnosis_type_coding_rows),
        "Items": len(item_rows),
        "Item category codings": len(item_category_coding_rows),
        "Item product codings": len(item_product_coding_rows),
        "Item location codings": len(item_location_coding_rows),
        "Item encounters": len(item_encounter_rows),
        "Information sequences": len(item_information_sequence_rows),
        "Diagnosis sequences": len(item_diagnosis_sequence_rows),
        "Adjudications": len(adjudication_rows),
        "Adjudication category codings": len(adjudication_coding_rows),
        "Totals": len(total_rows),
        "Total category codings": len(total_coding_rows),
        "Insurance": len(insurance_rows),
        "Contained resources": len(contained_rows),
    }

    print("\n" + "=" * 75)
    print("EXPLANATION OF BENEFIT EXTRACTION SUMMARY")
    print("=" * 75)

    for label, count in extraction_counts.items():
        print(f"{label:<40} {count:>12,}")

    print("-" * 75)
    print(f"Total staging tables populated: {len(extraction_counts)}")
    print("EOB extraction completed successfully.")


if __name__ == "__main__":
    extract_explanation_of_benefit()
