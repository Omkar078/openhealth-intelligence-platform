
from sqlalchemy import text

from ingestion.database import engine


def profile_medication_representations():

    print("\nMEDICATION REPRESENTATION PROFILE")
    print("---------------------------------")

    query = text("""
        SELECT
            COUNT(*) AS total,

            COUNT(*) FILTER (
                WHERE resource ? 'medicationReference'
            ) AS medication_reference,

            COUNT(*) FILTER (
                WHERE resource ? 'medicationCodeableConcept'
            ) AS medication_codeable_concept,

            COUNT(*) FILTER (
                WHERE resource ? 'medicationReference'
                  AND resource ? 'medicationCodeableConcept'
            ) AS both_representations,

            COUNT(*) FILTER (
                WHERE NOT resource ? 'medicationReference'
                  AND NOT resource ? 'medicationCodeableConcept'
            ) AS neither_representation

        FROM fhir_resources
        WHERE resource_type = 'MedicationRequest';
    """)

    with engine.connect() as connection:

        result = connection.execute(query).fetchone()

        print(f"Total MedicationRequests:       {result.total}")
        print(f"MedicationReference:            {result.medication_reference}")
        print(f"MedicationCodeableConcept:      {result.medication_codeable_concept}")
        print(f"Both representations:           {result.both_representations}")
        print(f"Neither representation:         {result.neither_representation}")

        print("\nSAMPLE CODEABLE CONCEPT RECORDS")
        print("--------------------------------")

        samples = connection.execute(text("""
            SELECT
                resource->'medicationCodeableConcept' AS medication
            FROM fhir_resources
            WHERE resource_type = 'MedicationRequest'
              AND resource ? 'medicationCodeableConcept'
            LIMIT 3;
        """)).fetchall()

        if samples:
            for index, sample in enumerate(samples, start=1):
                print(f"\nSample {index}:")
                print(sample.medication)
        else:
            print("No medicationCodeableConcept records found.")


if __name__ == "__main__":
    profile_medication_representations()
