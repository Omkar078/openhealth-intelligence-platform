
from sqlalchemy import text

from ingestion.database import engine


def validate_procedure_staging():

    print("\nPROCEDURE STAGING VALIDATION")
    print("----------------------------")

    with engine.connect() as connection:

        source_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM fhir_resources
            WHERE resource_type = 'Procedure';
        """)).scalar_one()

        staged_count = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure;
        """)).scalar_one()

        missing_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE procedure_id IS NULL
               OR TRIM(procedure_id) = '';
        """)).scalar_one()

        missing_patients = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE patient_reference IS NULL
               OR TRIM(patient_reference) = '';
        """)).scalar_one()

        missing_encounters = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE encounter_reference IS NULL
               OR TRIM(encounter_reference) = '';
        """)).scalar_one()

        missing_codes = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE procedure_code IS NULL
               OR TRIM(procedure_code) = '';
        """)).scalar_one()

        missing_displays = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE procedure_display IS NULL
               OR TRIM(procedure_display) = '';
        """)).scalar_one()

        missing_systems = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE procedure_system IS NULL
               OR TRIM(procedure_system) = '';
        """)).scalar_one()

        duplicate_ids = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT procedure_id
                FROM stg_procedure
                GROUP BY procedure_id
                HAVING COUNT(*) > 1
            ) duplicates;
        """)).scalar_one()

        missing_start_dates = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE performed_start IS NULL;
        """)).scalar_one()

        missing_end_dates = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE performed_end IS NULL;
        """)).scalar_one()

        invalid_date_ranges = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE performed_start > performed_end;
        """)).scalar_one()

        missing_reasons = connection.execute(text("""
            SELECT COUNT(*)
            FROM stg_procedure
            WHERE reason_code IS NULL;
        """)).scalar_one()

        status_distribution = connection.execute(text("""
            SELECT status, COUNT(*)
            FROM stg_procedure
            GROUP BY status
            ORDER BY status;
        """)).fetchall()

    print("\nRECORD RECONCILIATION")
    print("---------------------")
    print(f"Source records: {source_count}")
    print(f"Staged records: {staged_count}")

    print("\nFIELD VALIDATION")
    print("----------------")
    print(f"Missing procedure IDs: {missing_ids}")
    print(f"Missing patient references: {missing_patients}")
    print(f"Missing encounter references: {missing_encounters}")
    print(f"Missing procedure codes: {missing_codes}")
    print(f"Missing procedure displays: {missing_displays}")
    print(f"Missing coding systems: {missing_systems}")
    print(f"Duplicate procedure IDs: {duplicate_ids}")

    print("\nPERFORMED DATE VALIDATION")
    print("-------------------------")
    print(f"Missing start dates: {missing_start_dates}")
    print(f"Missing end dates: {missing_end_dates}")
    print(f"Invalid date ranges: {invalid_date_ranges}")

    print("\nOPTIONAL REASON CODE VALIDATION")
    print("--------------------------------")
    print(f"Records without reason codes: {missing_reasons}")

    print("\nSTATUS DISTRIBUTION")
    print("-------------------")
    for status, count in status_distribution:
        print(f"{status}: {count}")

    passed = (
        source_count == staged_count
        and missing_ids == 0
        and missing_patients == 0
        and missing_encounters == 0
        and missing_codes == 0
        and missing_displays == 0
        and missing_systems == 0
        and duplicate_ids == 0
        and missing_start_dates == 0
        and missing_end_dates == 0
        and invalid_date_ranges == 0
    )

    result = {
        "check_name": "procedure_staging_validation",
        "status": "PASS" if passed else "FAIL",
        "source_records": source_count,
        "staged_records": staged_count,
        "missing_procedure_ids": missing_ids,
        "missing_patient_references": missing_patients,
        "missing_encounter_references": missing_encounters,
        "missing_procedure_codes": missing_codes,
        "missing_procedure_displays": missing_displays,
        "missing_coding_systems": missing_systems,
        "duplicate_procedure_ids": duplicate_ids,
        "missing_start_dates": missing_start_dates,
        "missing_end_dates": missing_end_dates,
        "invalid_date_ranges": invalid_date_ranges,
        "records_without_reason_codes": missing_reasons,
    }

    print("\nOVERALL VALIDATION STATUS")
    print("-------------------------")
    print(result["status"])

    return result


if __name__ == "__main__":
    validate_procedure_staging()
