
import json
from decimal import Decimal

from sqlalchemy import text

from ingestion.database import engine


def get_reference(value):
    """Extract reference and display from a FHIR Reference object."""
    if not isinstance(value, dict):
        return None, None

    return value.get("reference"), value.get("display")


def get_codeable_concept(value):
    """Extract text from a FHIR CodeableConcept."""
    if not isinstance(value, dict):
        return None

    return value.get("text")


def get_codings(value):
    """Return all codings from a CodeableConcept."""
    if not isinstance(value, dict):
        return []

    codings = value.get("coding", [])

    return codings if isinstance(codings, list) else []


def get_money(value):
    if not isinstance(value, dict):
        return None, None

    return value.get("value"), value.get("currency")


def get_quantity(value):
    if not isinstance(value, dict):
        return None, None

    return value.get("value"), value.get("unit") or value.get("code")


def get_supporting_value(info):
    """Extract supported value[x] fields from Claim supportingInfo."""
    result = {
        "value_reference": None,
        "value_string": None,
        "value_boolean": None,
        "value_quantity": None,
        "value_date": None,
        "value_datetime": None,
    }

    for key, value in info.items():

        if key == "valueReference" and isinstance(value, dict):
            result["value_reference"] = value.get("reference")

        elif key == "valueString":
            result["value_string"] = str(value)

        elif key == "valueBoolean":
            result["value_boolean"] = value

        elif key == "valueQuantity" and isinstance(value, dict):
            result["value_quantity"] = value.get("value")

        elif key == "valueDate":
            result["value_date"] = value

        elif key == "valueDateTime":
            result["value_datetime"] = value

    return result


def extract_claims():

    print("\nCLAIM EXTRACTION")
    print("=" * 70)

    with engine.begin() as connection:

        # Clear previous extracted records in dependency order.
        # Source FHIR records are never deleted.
        child_tables = [
            "stg_claim_item_procedure_sequences",
            "stg_claim_item_encounters",
            "stg_claim_item_codings",
            "stg_claim_supporting_info",
            "stg_claim_insurance",
            "stg_claim_procedures",
            "stg_claim_diagnoses",
            "stg_claim_type_codings",
            "stg_claim_items",
            "stg_claim",
        ]

        for table in child_tables:
            connection.execute(
                text(f"DELETE FROM {table}")
            )

        source_rows = connection.execute(
            text("""
                SELECT id, resource
                FROM fhir_resources
                WHERE resource_type = 'Claim'
                ORDER BY id
            """)
        ).fetchall()

        print(f"Source Claim records: {len(source_rows)}")

        counts = {
            "claims": 0,
            "type_codings": 0,
            "items": 0,
            "item_codings": 0,
            "diagnoses": 0,
            "procedures": 0,
            "supporting_info": 0,
            "insurance": 0,
            "item_encounters": 0,
            "item_procedure_sequences": 0,
        }

        for source_row in source_rows:

            source_resource_id = str(source_row.id)
            resource = source_row.resource

            if isinstance(resource, str):
                resource = json.loads(resource)

            claim_id = resource.get("id")

            if not claim_id:
                raise ValueError(
                    f"Claim resource missing ID: {source_resource_id}"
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

            prescription_reference, prescription_display = get_reference(
                resource.get("prescription")
            )

            billable_period = resource.get("billablePeriod") or {}

            total_value, total_currency = get_money(
                resource.get("total")
            )

            # 1. Main Claim
            connection.execute(
                text("""
                    INSERT INTO stg_claim (
                        claim_id,
                        source_resource_id,
                        status,
                        use_type,
                        patient_reference,
                        patient_display,
                        provider_reference,
                        provider_display,
                        insurer_reference,
                        insurer_display,
                        facility_reference,
                        facility_display,
                        prescription_reference,
                        prescription_display,
                        created,
                        billable_period_start,
                        billable_period_end,
                        total_value,
                        total_currency,
                        source_resource
                    )
                    VALUES (
                        :claim_id,
                        :source_resource_id,
                        :status,
                        :use_type,
                        :patient_reference,
                        :patient_display,
                        :provider_reference,
                        :provider_display,
                        :insurer_reference,
                        :insurer_display,
                        :facility_reference,
                        :facility_display,
                        :prescription_reference,
                        :prescription_display,
                        :created,
                        :period_start,
                        :period_end,
                        :total_value,
                        :total_currency,
                        CAST(:source_resource AS JSONB)
                    )
                """),
                {
                    "claim_id": claim_id,
                    "source_resource_id": source_resource_id,
                    "status": resource.get("status"),
                    "use_type": resource.get("use"),
                    "patient_reference": patient_reference,
                    "patient_display": patient_display,
                    "provider_reference": provider_reference,
                    "provider_display": provider_display,
                    "insurer_reference": insurer_reference,
                    "insurer_display": insurer_display,
                    "facility_reference": facility_reference,
                    "facility_display": facility_display,
                    "prescription_reference": prescription_reference,
                    "prescription_display": prescription_display,
                    "created": resource.get("created"),
                    "period_start": billable_period.get("start"),
                    "period_end": billable_period.get("end"),
                    "total_value": total_value,
                    "total_currency": total_currency,
                    "source_resource": json.dumps(resource),
                },
            )

            counts["claims"] += 1

            # 2. Claim type and priority codings
            for category in ["type", "priority"]:

                concept = resource.get(category) or {}

                for position, coding in enumerate(
                    get_codings(concept), start=1
                ):

                    connection.execute(
                        text("""
                            INSERT INTO stg_claim_type_codings (
                                claim_id,
                                coding_category,
                                coding_system,
                                coding_code,
                                coding_display,
                                coding_position
                            )
                            VALUES (
                                :claim_id,
                                :category,
                                :system,
                                :code,
                                :display,
                                :position
                            )
                        """),
                        {
                            "claim_id": claim_id,
                            "category": category,
                            "system": coding.get("system"),
                            "code": coding.get("code"),
                            "display": coding.get("display"),
                            "position": position,
                        },
                    )

                    counts["type_codings"] += 1

            # 3. Claim items
            for item in resource.get("item", []):

                sequence = item.get("sequence")

                if sequence is None:
                    raise ValueError(
                        f"Claim {claim_id} contains item without sequence"
                    )

                net_value, net_currency = get_money(item.get("net"))

                quantity_value, quantity_unit = get_quantity(
                    item.get("quantity")
                )

                unit_price_value, unit_price_currency = get_money(
                    item.get("unitPrice")
                )

                product_concept = item.get("productOrService") or {}

                connection.execute(
                    text("""
                        INSERT INTO stg_claim_items (
                            claim_id,
                            sequence,
                            product_or_service_text,
                            net_value,
                            net_currency,
                            quantity_value,
                            quantity_unit,
                            unit_price_value,
                            unit_price_currency,
                            source_item
                        )
                        VALUES (
                            :claim_id,
                            :sequence,
                            :product_text,
                            :net_value,
                            :net_currency,
                            :quantity_value,
                            :quantity_unit,
                            :unit_price_value,
                            :unit_price_currency,
                            CAST(:source_item AS JSONB)
                        )
                    """),
                    {
                        "claim_id": claim_id,
                        "sequence": sequence,
                        "product_text": get_codeable_concept(
                            product_concept
                        ),
                        "net_value": net_value,
                        "net_currency": net_currency,
                        "quantity_value": quantity_value,
                        "quantity_unit": quantity_unit,
                        "unit_price_value": unit_price_value,
                        "unit_price_currency": unit_price_currency,
                        "source_item": json.dumps(item),
                    },
                )

                counts["items"] += 1

                # 4. Product/service codings
                for position, coding in enumerate(
                    get_codings(product_concept), start=1
                ):

                    connection.execute(
                        text("""
                            INSERT INTO stg_claim_item_codings (
                                claim_id,
                                item_sequence,
                                coding_system,
                                coding_code,
                                coding_display,
                                coding_position
                            )
                            VALUES (
                                :claim_id,
                                :sequence,
                                :system,
                                :code,
                                :display,
                                :position
                            )
                        """),
                        {
                            "claim_id": claim_id,
                            "sequence": sequence,
                            "system": coding.get("system"),
                            "code": coding.get("code"),
                            "display": coding.get("display"),
                            "position": position,
                        },
                    )

                    counts["item_codings"] += 1

                # 9. Item encounter references
                encounters = item.get("encounter", [])

                if isinstance(encounters, dict):
                    encounters = [encounters]

                for position, encounter in enumerate(
                    encounters, start=1
                ):

                    reference, display = get_reference(encounter)

                    connection.execute(
                        text("""
                            INSERT INTO stg_claim_item_encounters (
                                claim_id,
                                item_sequence,
                                encounter_position,
                                encounter_reference,
                                encounter_display
                            )
                            VALUES (
                                :claim_id,
                                :sequence,
                                :position,
                                :reference,
                                :display
                            )
                        """),
                        {
                            "claim_id": claim_id,
                            "sequence": sequence,
                            "position": position,
                            "reference": reference,
                            "display": display,
                        },
                    )

                    counts["item_encounters"] += 1

                # 10. Item procedure sequence links
                for procedure_sequence in item.get(
                    "procedureSequence", []
                ):

                    connection.execute(
                        text("""
                            INSERT INTO stg_claim_item_procedure_sequences (
                                claim_id,
                                item_sequence,
                                procedure_sequence
                            )
                            VALUES (
                                :claim_id,
                                :item_sequence,
                                :procedure_sequence
                            )
                        """),
                        {
                            "claim_id": claim_id,
                            "item_sequence": sequence,
                            "procedure_sequence": procedure_sequence,
                        },
                    )

                    counts["item_procedure_sequences"] += 1

            # 5. Claim diagnoses
            for diagnosis in resource.get("diagnosis", []):

                sequence = diagnosis.get("sequence")

                if sequence is None:
                    raise ValueError(
                        f"Claim {claim_id} contains diagnosis without sequence"
                    )

                diagnosis_reference, diagnosis_display = get_reference(
                    diagnosis.get("diagnosisReference")
                )

                diagnosis_concept = (
                    diagnosis.get("diagnosisCodeableConcept") or {}
                )

                connection.execute(
                    text("""
                        INSERT INTO stg_claim_diagnoses (
                            claim_id,
                            sequence,
                            diagnosis_reference,
                            diagnosis_display,
                            diagnosis_code_text,
                            source_diagnosis
                        )
                        VALUES (
                            :claim_id,
                            :sequence,
                            :reference,
                            :display,
                            :code_text,
                            CAST(:source_diagnosis AS JSONB)
                        )
                    """),
                    {
                        "claim_id": claim_id,
                        "sequence": sequence,
                        "reference": diagnosis_reference,
                        "display": diagnosis_display,
                        "code_text": get_codeable_concept(
                            diagnosis_concept
                        ),
                        "source_diagnosis": json.dumps(diagnosis),
                    },
                )

                counts["diagnoses"] += 1

            # 6. Claim procedures
            for procedure in resource.get("procedure", []):

                sequence = procedure.get("sequence")

                if sequence is None:
                    raise ValueError(
                        f"Claim {claim_id} contains procedure without sequence"
                    )

                procedure_reference, procedure_display = get_reference(
                    procedure.get("procedureReference")
                )

                procedure_concept = (
                    procedure.get("procedureCodeableConcept") or {}
                )

                connection.execute(
                    text("""
                        INSERT INTO stg_claim_procedures (
                            claim_id,
                            sequence,
                            procedure_reference,
                            procedure_display,
                            procedure_code_text,
                            source_procedure
                        )
                        VALUES (
                            :claim_id,
                            :sequence,
                            :reference,
                            :display,
                            :code_text,
                            CAST(:source_procedure AS JSONB)
                        )
                    """),
                    {
                        "claim_id": claim_id,
                        "sequence": sequence,
                        "reference": procedure_reference,
                        "display": procedure_display,
                        "code_text": get_codeable_concept(
                            procedure_concept
                        ),
                        "source_procedure": json.dumps(procedure),
                    },
                )

                counts["procedures"] += 1

            # 7. Supporting information
            for info in resource.get("supportingInfo", []):

                sequence = info.get("sequence")

                if sequence is None:
                    raise ValueError(
                        f"Claim {claim_id} contains supportingInfo without sequence"
                    )

                category_text = get_codeable_concept(
                    info.get("category")
                )

                values = get_supporting_value(info)

                connection.execute(
                    text("""
                        INSERT INTO stg_claim_supporting_info (
                            claim_id,
                            sequence,
                            category_text,
                            value_reference,
                            value_string,
                            value_boolean,
                            value_quantity,
                            value_date,
                            value_datetime,
                            source_supporting_info
                        )
                        VALUES (
                            :claim_id,
                            :sequence,
                            :category_text,
                            :value_reference,
                            :value_string,
                            :value_boolean,
                            :value_quantity,
                            :value_date,
                            :value_datetime,
                            CAST(:source_info AS JSONB)
                        )
                    """),
                    {
                        "claim_id": claim_id,
                        "sequence": sequence,
                        "category_text": category_text,
                        **values,
                        "source_info": json.dumps(info),
                    },
                )

                counts["supporting_info"] += 1

            # 8. Insurance entries
            for insurance in resource.get("insurance", []):

                sequence = insurance.get("sequence")

                if sequence is None:
                    raise ValueError(
                        f"Claim {claim_id} contains insurance without sequence"
                    )

                coverage_reference, coverage_display = get_reference(
                    insurance.get("coverage")
                )

                connection.execute(
                    text("""
                        INSERT INTO stg_claim_insurance (
                            claim_id,
                            sequence,
                            focal,
                            coverage_reference,
                            coverage_display,
                            business_arrangement,
                            source_insurance
                        )
                        VALUES (
                            :claim_id,
                            :sequence,
                            :focal,
                            :coverage_reference,
                            :coverage_display,
                            :business_arrangement,
                            CAST(:source_insurance AS JSONB)
                        )
                    """),
                    {
                        "claim_id": claim_id,
                        "sequence": sequence,
                        "focal": insurance.get("focal"),
                        "coverage_reference": coverage_reference,
                        "coverage_display": coverage_display,
                        "business_arrangement": insurance.get(
                            "businessArrangement"
                        ),
                        "source_insurance": json.dumps(insurance),
                    },
                )

                counts["insurance"] += 1

    print("\nCLAIM EXTRACTION SUMMARY")
    print("=" * 70)

    for name, count in counts.items():
        print(f"{name.replace('_', ' ').title():35} {count:,}")

    print("\nClaim extraction completed successfully.")


if __name__ == "__main__":
    extract_claims()
