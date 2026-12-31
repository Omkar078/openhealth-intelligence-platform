
import json
from collections import Counter
from pathlib import Path

from sqlalchemy import text

from ingestion.database import engine


def inspect_claims():

    print("\nCLAIM RESOURCE INSPECTION")
    print("=" * 75)

    with engine.connect() as connection:

        total_claims = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Claim'
        """)).scalar_one()

        print(f"Total Claim records: {total_claims}")

        if total_claims == 0:
            print("No Claim resources found.")
            return

        # Inspect top-level field completeness
        rows = connection.execute(text("""
            SELECT resource
            FROM fhir_resources
            WHERE resource_type = 'Claim'
        """)).fetchall()

        field_counts = Counter()
        status_counts = Counter()
        use_counts = Counter()
        type_codings = Counter()
        priority_codings = Counter()
        provider_types = Counter()
        facility_types = Counter()

        nested_counts = Counter()
        identifier_systems = Counter()
        diagnosis_codings = Counter()
        procedure_codings = Counter()
        item_codings = Counter()
        supporting_info_codings = Counter()
        care_team_roles = Counter()
        references = Counter()

        sample_claims = []

        for row in rows:

            resource = row[0]

            if isinstance(resource, str):
                resource = json.loads(resource)

            for key in resource:
                field_counts[key] += 1

            status_counts[resource.get("status")] += 1
            use_counts[resource.get("use")] += 1

            for item in resource.get("type", {}).get("coding", []):
                type_codings[
                    (
                        item.get("system"),
                        item.get("code"),
                        item.get("display"),
                    )
                ] += 1

            for item in resource.get("priority", {}).get("coding", []):
                priority_codings[
                    (
                        item.get("system"),
                        item.get("code"),
                        item.get("display"),
                    )
                ] += 1

            for item in resource.get("provider", {}).get("reference", []):
                provider_types[item] += 1

            if resource.get("facility"):
                for item in resource["facility"].get("coding", []):
                    facility_types[
                        (
                            item.get("system"),
                            item.get("code"),
                            item.get("display"),
                        )
                    ] += 1

            # Identifiers
            for identifier in resource.get("identifier", []):
                nested_counts["identifier"] += 1
                identifier_systems[identifier.get("system")] += 1

            # Diagnoses
            for diagnosis in resource.get("diagnosis", []):
                nested_counts["diagnosis"] += 1

                for coding in diagnosis.get("diagnosisCodeableConcept", {}).get(
                    "coding", []
                ):
                    diagnosis_codings[
                        (
                            coding.get("system"),
                            coding.get("code"),
                            coding.get("display"),
                        )
                    ] += 1

            # Procedures
            for procedure in resource.get("procedure", []):
                nested_counts["procedure"] += 1

                for coding in procedure.get("procedureCodeableConcept", {}).get(
                    "coding", []
                ):
                    procedure_codings[
                        (
                            coding.get("system"),
                            coding.get("code"),
                            coding.get("display"),
                        )
                    ] += 1

            # Items
            for item in resource.get("item", []):
                nested_counts["item"] += 1

                for coding in item.get("productOrService", {}).get("coding", []):
                    item_codings[
                        (
                            coding.get("system"),
                            coding.get("code"),
                            coding.get("display"),
                        )
                    ] += 1

            # Supporting information
            for supporting in resource.get("supportingInfo", []):
                nested_counts["supportingInfo"] += 1

                for coding in supporting.get("category", {}).get("coding", []):
                    supporting_info_codings[
                        (
                            coding.get("system"),
                            coding.get("code"),
                            coding.get("display"),
                        )
                    ] += 1

            # Care team
            for member in resource.get("careTeam", []):
                nested_counts["careTeam"] += 1

                for coding in member.get("role", {}).get("coding", []):
                    care_team_roles[
                        (
                            coding.get("system"),
                            coding.get("code"),
                            coding.get("display"),
                        )
                    ] += 1

            # References
            for key in [
                "patient",
                "provider",
                "insurer",
                "enterer",
                "facility",
                "referral",
                "prescription",
                "originalPrescription",
                "payee",
                "claim",
            ]:
                value = resource.get(key)

                if isinstance(value, dict) and value.get("reference"):
                    references[key] += 1

            for key in [
                "insurance",
                "item",
                "diagnosis",
                "procedure",
                "supportingInfo",
                "careTeam",
                "accident",
                "related",
            ]:
                if key in resource:
                    nested_counts[f"{key}_records"] += len(
                        resource.get(key, [])
                    )

            if len(sample_claims) < 3:
                sample_claims.append(resource)

        # Field completeness
        print("\nFIELD COMPLETENESS")
        print("-" * 75)

        for field in sorted(field_counts):
            populated = field_counts[field]
            missing = total_claims - populated

            print(
                f"{field}: {populated} populated, "
                f"{missing} missing"
            )

        # Status distribution
        print("\nSTATUS DISTRIBUTION")
        print("-" * 75)

        for status, count in status_counts.most_common():
            print(f"{status}: {count}")

        # Use distribution
        print("\nUSE DISTRIBUTION")
        print("-" * 75)

        for use, count in use_counts.most_common():
            print(f"{use}: {count}")

        # Nested record counts
        print("\nNESTED RECORD COUNTS")
        print("-" * 75)

        for name, count in sorted(nested_counts.items()):
            print(f"{name}: {count}")

        # Identifier systems
        print("\nIDENTIFIER SYSTEM DISTRIBUTION")
        print("-" * 75)

        for system, count in identifier_systems.most_common():
            print(f"{system}: {count}")

        # Claim type
        print("\nCLAIM TYPE CODINGS")
        print("-" * 75)

        for coding, count in type_codings.most_common(20):
            print(f"{coding} | Count: {count}")

        # Priority
        print("\nPRIORITY CODINGS")
        print("-" * 75)

        for coding, count in priority_codings.most_common(20):
            print(f"{coding} | Count: {count}")

        # Provider
        print("\nPROVIDER REFERENCE DISTRIBUTION")
        print("-" * 75)

        for provider, count in provider_types.most_common(20):
            print(f"{provider}: {count}")

        # Facility
        print("\nFACILITY CODINGS")
        print("-" * 75)

        for coding, count in facility_types.most_common(20):
            print(f"{coding} | Count: {count}")

        # Diagnosis
        print("\nDIAGNOSIS CODINGS")
        print("-" * 75)

        for coding, count in diagnosis_codings.most_common(20):
            print(f"{coding} | Count: {count}")

        # Procedure
        print("\nPROCEDURE CODINGS")
        print("-" * 75)

        for coding, count in procedure_codings.most_common(20):
            print(f"{coding} | Count: {count}")

        # Item
        print("\nITEM CODINGS")
        print("-" * 75)

        for coding, count in item_codings.most_common(20):
            print(f"{coding} | Count: {count}")

        # Supporting information
        print("\nSUPPORTING INFORMATION CODINGS")
        print("-" * 75)

        for coding, count in supporting_info_codings.most_common(20):
            print(f"{coding} | Count: {count}")

        # Care team roles
        print("\nCARE TEAM ROLE CODINGS")
        print("-" * 75)

        for coding, count in care_team_roles.most_common(20):
            print(f"{coding} | Count: {count}")

        # Reference distribution
        print("\nREFERENCE FIELD DISTRIBUTION")
        print("-" * 75)

        for name, count in references.most_common():
            print(f"{name}: {count}")

        # Sample resources
        print("\nSAMPLE CLAIM RESOURCES")
        print("=" * 75)

        for index, claim in enumerate(sample_claims, start=1):
            print(f"\nSAMPLE {index}")
            print("-" * 75)
            print(json.dumps(claim, indent=4, ensure_ascii=False))

        print("\nCLAIM INSPECTION SUMMARY")
        print("=" * 75)
        print(f"Total Claim records: {total_claims}")
        print(f"Top-level fields: {len(field_counts)}")
        print(f"Nested record categories: {len(nested_counts)}")
        print(f"Unique identifier systems: {len(identifier_systems)}")
        print(f"Unique diagnosis codings: {len(diagnosis_codings)}")
        print(f"Unique procedure codings: {len(procedure_codings)}")
        print(f"Unique item codings: {len(item_codings)}")

        print("\nInspection completed successfully.")


if __name__ == "__main__":
    inspect_claims()
