
from collections import Counter
from sqlalchemy import text

from ingestion.database import engine


def inspect_explanation_of_benefit():

    print("\n" + "=" * 75)
    print("EXPLANATION OF BENEFIT RESOURCE INSPECTION")
    print("=" * 75)

    with engine.connect() as connection:

        # ---------------------------------------------------------
        # 1. TOTAL SOURCE RECORDS
        # ---------------------------------------------------------

        total = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM fhir_resources
                WHERE resource_type = 'ExplanationOfBenefit'
            """)
        ).scalar_one()

        print(f"\nTotal ExplanationOfBenefit records: {total:,}")

        if total == 0:
            print("No ExplanationOfBenefit records found.")
            return

        # ---------------------------------------------------------
        # 2. FIELD COMPLETENESS
        # ---------------------------------------------------------

        print("\nFIELD COMPLETENESS")
        print("-" * 75)

        fields = [
            "id",
            "identifier",
            "status",
            "type",
            "use",
            "patient",
            "billablePeriod",
            "created",
            "enterer",
            "insurer",
            "provider",
            "facility",
            "claim",
            "claimResponse",
            "outcome",
            "decision",
            "disposition",
            "preAuthRef",
            "preAuthPeriod",
            "careTeam",
            "supportingInfo",
            "diagnosis",
            "procedure",
            "precedence",
            "insurance",
            "item",
            "addItem",
            "total",
            "payment",
            "form",
            "processNote",
            "benefitPeriod",
        ]

        query = text("""
            SELECT resource
            FROM fhir_resources
            WHERE resource_type = 'ExplanationOfBenefit'
        """)

        resources = connection.execute(query).scalars().all()

        for field in fields:

            populated = sum(
                1 for resource in resources
                if resource.get(field) is not None
            )

            missing = total - populated

            print(
                f"{field:<25} "
                f"Populated: {populated:>8,} "
                f"Missing: {missing:>8,}"
            )

        # ---------------------------------------------------------
        # 3. STATUS, USE AND OUTCOME DISTRIBUTION
        # ---------------------------------------------------------

        print("\nSTATUS DISTRIBUTION")
        print("-" * 75)

        print(Counter(
            resource.get("status")
            for resource in resources
        ))

        print("\nUSE DISTRIBUTION")
        print("-" * 75)

        print(Counter(
            resource.get("use")
            for resource in resources
        ))

        print("\nOUTCOME DISTRIBUTION")
        print("-" * 75)

        print(Counter(
            resource.get("outcome")
            for resource in resources
        ))

        # ---------------------------------------------------------
        # 4. NESTED COLLECTION COUNTS
        # ---------------------------------------------------------

        print("\nNESTED COLLECTION COUNTS")
        print("-" * 75)

        nested_fields = [
            "identifier",
            "careTeam",
            "supportingInfo",
            "diagnosis",
            "procedure",
            "insurance",
            "item",
            "addItem",
            "total",
            "processNote",
        ]

        for field in nested_fields:

            count = sum(
                len(resource.get(field, []))
                if isinstance(resource.get(field), list)
                else 0
                for resource in resources
            )

            populated = sum(
                1 for resource in resources
                if isinstance(resource.get(field), list)
                and len(resource.get(field, [])) > 0
            )

            print(
                f"{field:<25} "
                f"Total entries: {count:>10,} "
                f"Records populated: {populated:>8,}"
            )

        # ---------------------------------------------------------
        # 5. CODEABLE CONCEPT INSPECTION
        # ---------------------------------------------------------

        print("\nCODEABLE CONCEPT CODINGS")
        print("-" * 75)

        coding_fields = [
            "type",
            "subType",
            "form",
            "outcome",
        ]

        coding_summary = {}

        for field in coding_fields:

            codings = Counter()

            for resource in resources:

                concept = resource.get(field, {})

                if not isinstance(concept, dict):
                    continue

                for coding in concept.get("coding", []):

                    key = (
                        coding.get("system"),
                        coding.get("code"),
                        coding.get("display"),
                    )

                    codings[key] += 1

            coding_summary[field] = codings

            print(f"\n{field}:")

            for (system, code, display), count in codings.most_common(15):

                print(
                    f"  {count:>7,} | "
                    f"{system} | {code} | {display}"
                )

        # ---------------------------------------------------------
        # 6. ITEM DETAIL INSPECTION
        # ---------------------------------------------------------

        print("\nITEM STRUCTURE")
        print("-" * 75)

        item_fields = Counter()
        item_adjudication_categories = Counter()
        item_adjudication_amounts = Counter()
        item_adjudication_values = Counter()
        item_codings = Counter()

        total_items = 0
        total_adjudications = 0
        item_component_count = 0

        for resource in resources:

            for item in resource.get("item", []):

                total_items += 1

                for field in item:
                    item_fields[field] += 1

                for concept in item.get("category", []):
                    if isinstance(concept, dict):
                        for coding in concept.get("coding", []):
                            item_codings[
                                (
                                    coding.get("system"),
                                    coding.get("code"),
                                    coding.get("display"),
                                )
                            ] += 1

                product = item.get("productOrService", {})

                if isinstance(product, dict):
                    for coding in product.get("coding", []):
                        item_codings[
                            (
                                coding.get("system"),
                                coding.get("code"),
                                coding.get("display"),
                            )
                        ] += 1

                for adjudication in item.get("adjudication", []):

                    total_adjudications += 1

                    category = adjudication.get("category", {})

                    if isinstance(category, dict):
                        for coding in category.get("coding", []):
                            item_adjudication_categories[
                                (
                                    coding.get("system"),
                                    coding.get("code"),
                                    coding.get("display"),
                                )
                            ] += 1

                    if adjudication.get("amount") is not None:
                        item_adjudication_amounts[
                            str(adjudication.get("amount"))
                        ] += 1

                    if adjudication.get("value") is not None:
                        item_adjudication_values[
                            str(adjudication.get("value"))
                        ] += 1

                item_component_count += len(item.get("detail", []))

        print(f"Total items: {total_items:,}")
        print(f"Total adjudications: {total_adjudications:,}")
        print(f"Total item details: {item_component_count:,}")

        print("\nItem fields:")
        print(item_fields)

        print("\nAdjudication categories:")
        print(item_adjudication_categories.most_common(20))

        print("\nProduct and service codings:")
        print(item_codings.most_common(20))

        # ---------------------------------------------------------
        # 7. DIAGNOSIS AND PROCEDURE DETAILS
        # ---------------------------------------------------------

        print("\nDIAGNOSIS AND PROCEDURE STRUCTURE")
        print("-" * 75)

        diagnosis_fields = Counter()
        procedure_fields = Counter()

        total_diagnoses = 0
        total_procedures = 0

        for resource in resources:

            for diagnosis in resource.get("diagnosis", []):
                total_diagnoses += 1

                for field in diagnosis:
                    diagnosis_fields[field] += 1

            for procedure in resource.get("procedure", []):
                total_procedures += 1

                for field in procedure:
                    procedure_fields[field] += 1

        print(f"Total diagnoses: {total_diagnoses:,}")
        print(f"Diagnosis fields: {diagnosis_fields}")

        print(f"\nTotal procedures: {total_procedures:,}")
        print(f"Procedure fields: {procedure_fields}")

        # ---------------------------------------------------------
        # 8. INSURANCE STRUCTURE
        # ---------------------------------------------------------

        print("\nINSURANCE STRUCTURE")
        print("-" * 75)

        insurance_fields = Counter()
        insurance_focal = Counter()

        total_insurance = 0

        for resource in resources:

            for insurance in resource.get("insurance", []):

                total_insurance += 1

                for field in insurance:
                    insurance_fields[field] += 1

                insurance_focal[
                    insurance.get("focal")
                ] += 1

        print(f"Total insurance entries: {total_insurance:,}")
        print(f"Insurance fields: {insurance_fields}")
        print(f"Focal distribution: {insurance_focal}")

        # ---------------------------------------------------------
        # 9. TOTAL AND PAYMENT STRUCTURE
        # ---------------------------------------------------------

        print("\nTOTAL AND PAYMENT STRUCTURE")
        print("-" * 75)

        total_fields = Counter()
        total_categories = Counter()
        total_currencies = Counter()

        payment_fields = Counter()
        payment_types = Counter()

        for resource in resources:

            for total_entry in resource.get("total", []):

                for field in total_entry:
                    total_fields[field] += 1

                category = total_entry.get("category", {})

                if isinstance(category, dict):
                    for coding in category.get("coding", []):
                        total_categories[
                            (
                                coding.get("system"),
                                coding.get("code"),
                                coding.get("display"),
                            )
                        ] += 1

                amount = total_entry.get("amount", {})

                if isinstance(amount, dict):
                    total_currencies[
                        amount.get("currency")
                    ] += 1

            payment = resource.get("payment", {})

            if isinstance(payment, dict):

                for field in payment:
                    payment_fields[field] += 1

                payment_type = payment.get("type", {})

                if isinstance(payment_type, dict):
                    for coding in payment_type.get("coding", []):
                        payment_types[
                            (
                                coding.get("system"),
                                coding.get("code"),
                                coding.get("display"),
                            )
                        ] += 1

        print(f"Total fields: {total_fields}")
        print(f"Total categories: {total_categories.most_common(20)}")
        print(f"Currency distribution: {total_currencies}")
        print(f"Payment fields: {payment_fields}")
        print(f"Payment types: {payment_types}")

        # ---------------------------------------------------------
        # 10. REFERENCE PATTERN INSPECTION
        # ---------------------------------------------------------

        print("\nREFERENCE PATTERN INSPECTION")
        print("-" * 75)

        reference_fields = [
            "patient",
            "enterer",
            "insurer",
            "provider",
            "facility",
            "claim",
            "claimResponse",
        ]

        for field in reference_fields:

            references = Counter()

            for resource in resources:

                reference_object = resource.get(field)

                if not isinstance(reference_object, dict):
                    continue

                reference = reference_object.get("reference")

                if reference:

                    if reference.startswith("urn:uuid:"):
                        pattern = "UUID reference"

                    elif "?identifier=" in reference:
                        pattern = "Identifier reference"

                    elif "/" in reference:
                        pattern = "Relative reference"

                    else:
                        pattern = "Other reference"

                    references[pattern] += 1

            print(f"{field:<20}: {dict(references)}")

        # ---------------------------------------------------------
        # 11. SUPPORTING INFO STRUCTURE
        # ---------------------------------------------------------

        print("\nSUPPORTING INFO STRUCTURE")
        print("-" * 75)

        supporting_fields = Counter()
        supporting_categories = Counter()

        total_supporting = 0

        for resource in resources:

            for supporting in resource.get("supportingInfo", []):

                total_supporting += 1

                for field in supporting:
                    supporting_fields[field] += 1

                category = supporting.get("category", {})

                if isinstance(category, dict):
                    for coding in category.get("coding", []):
                        supporting_categories[
                            (
                                coding.get("system"),
                                coding.get("code"),
                                coding.get("display"),
                            )
                        ] += 1

        print(f"Total supporting information entries: {total_supporting:,}")
        print(f"Supporting info fields: {supporting_fields}")
        print(f"Supporting info categories: {supporting_categories.most_common(20)}")

        # ---------------------------------------------------------
        # 12. SAMPLE RESOURCE
        # ---------------------------------------------------------

        print("\nSAMPLE EXPLANATION OF BENEFIT")
        print("-" * 75)

        sample = resources[0]

        print(json_preview(sample))

        print("\n" + "=" * 75)
        print("EXPLANATION OF BENEFIT INSPECTION COMPLETED")
        print("=" * 75)


def json_preview(data, max_length=12000):

    import json

    output = json.dumps(data, indent=2, default=str)

    if len(output) > max_length:
        return output[:max_length] + "\n... OUTPUT TRUNCATED ..."

    return output


if __name__ == "__main__":
    inspect_explanation_of_benefit()
