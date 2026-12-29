
from sqlalchemy import text

from ingestion.database import engine


def inspect_procedures():

    print("\nFHIR PROCEDURE RESOURCE INSPECTION")
    print("----------------------------------")

    with engine.connect() as connection:

        # 1. Total source records
        total = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Procedure';
        """)).scalar_one()

        print(f"\nTotal Procedure resources: {total}")

        # 2. Procedure status distribution
        print("\nPROCEDURE STATUS DISTRIBUTION")
        print("-----------------------------")

        statuses = connection.execute(text("""
            SELECT
                resource->>'status' AS status,
                COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Procedure'
            GROUP BY resource->>'status'
            ORDER BY COUNT(*) DESC;
        """)).fetchall()

        for status, count in statuses:
            print(f"{status}: {count}")

        # 3. Procedure category and code availability
        print("\nFIELD AVAILABILITY")
        print("------------------")

        availability = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (
                    WHERE resource ? 'subject'
                ) AS subject,

                COUNT(*) FILTER (
                    WHERE resource ? 'encounter'
                ) AS encounter,

                COUNT(*) FILTER (
                    WHERE resource ? 'code'
                ) AS code,

                COUNT(*) FILTER (
                    WHERE resource ? 'performedDateTime'
                ) AS performed_datetime,

                COUNT(*) FILTER (
                    WHERE resource ? 'performedPeriod'
                ) AS performed_period,

                COUNT(*) FILTER (
                    WHERE resource ? 'performedString'
                ) AS performed_string,

                COUNT(*) FILTER (
                    WHERE resource ? 'performedAge'
                ) AS performed_age,

                COUNT(*) FILTER (
                    WHERE resource ? 'performedRange'
                ) AS performed_range,

                COUNT(*) FILTER (
                    WHERE resource ? 'category'
                ) AS category,

                COUNT(*) FILTER (
                    WHERE resource ? 'reasonCode'
                ) AS reason_code,

                COUNT(*) FILTER (
                    WHERE resource ? 'bodySite'
                ) AS body_site,

                COUNT(*) FILTER (
                    WHERE resource ? 'performer'
                ) AS performer

            FROM fhir_resources
            WHERE resource_type = 'Procedure';
        """)).fetchone()

        for field, value in zip(
            [
                "Subject",
                "Encounter",
                "Code",
                "PerformedDateTime",
                "PerformedPeriod",
                "PerformedString",
                "PerformedAge",
                "PerformedRange",
                "Category",
                "ReasonCode",
                "BodySite",
                "Performer"
            ],
            availability
        ):
            print(f"{field}: {value}")

        # 4. Procedure code samples
        print("\nPROCEDURE CODE SAMPLES")
        print("----------------------")

        code_samples = connection.execute(text("""
            SELECT
                resource->'code' AS procedure_code
            FROM fhir_resources
            WHERE resource_type = 'Procedure'
              AND resource ? 'code'
            LIMIT 5;
        """)).fetchall()

        for index, sample in enumerate(code_samples, start=1):
            print(f"\nSample {index}:")
            print(sample.procedure_code)

        # 5. Performed date samples
        print("\nPERFORMED DATE SAMPLES")
        print("---------------------")

        date_samples = connection.execute(text("""
            SELECT
                resource->'performedDateTime' AS performed_datetime,
                resource->'performedPeriod' AS performed_period
            FROM fhir_resources
            WHERE resource_type = 'Procedure'
              AND (
                  resource ? 'performedDateTime'
                  OR resource ? 'performedPeriod'
              )
            LIMIT 5;
        """)).fetchall()

        for index, sample in enumerate(date_samples, start=1):
            print(f"\nSample {index}:")
            print(f"DateTime: {sample.performed_datetime}")
            print(f"Period: {sample.performed_period}")

        # 6. Complete resource samples
        print("\nCOMPLETE PROCEDURE RESOURCE SAMPLES")
        print("------------------------------------")

        resource_samples = connection.execute(text("""
            SELECT resource
            FROM fhir_resources
            WHERE resource_type = 'Procedure'
            LIMIT 3;
        """)).fetchall()

        for index, sample in enumerate(resource_samples, start=1):
            print(f"\nProcedure Resource {index}:")
            print(sample.resource)


if __name__ == "__main__":
    inspect_procedures()
