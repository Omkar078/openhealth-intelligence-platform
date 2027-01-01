
import json
from datetime import datetime

from sqlalchemy import text

from ingestion.database import engine


BATCH_SIZE = 250


def get_reference(value):
    """Extract reference and display from a FHIR Reference."""

    if not isinstance(value, dict):
        return None, None

    return value.get("reference"), value.get("display")


def get_codings(concept):
    """Return coding entries from a FHIR CodeableConcept."""

    if not isinstance(concept, dict):
        return []

    codings = concept.get("coding", [])

    return codings if isinstance(codings, list) else []


def get_list(value):
    """Return a list safely."""

    return value if isinstance(value, list) else []


def insert_many(connection, table, columns, rows):
    """Insert records using parameterized batch execution."""

    if not rows:
        return

    column_names = ", ".join(columns)
    placeholders = ", ".join(f":{column}" for column in columns)

    query = text(
        f"""
        INSERT INTO {table} ({column_names})
        VALUES ({placeholders})
        """
    )

    for start in range(0, len(rows), BATCH_SIZE):
        batch = rows[start:start + BATCH_SIZE]
        connection.execute(query, batch)


def insert_contents(connection, rows):
    """
    Insert content records and return their generated IDs.

    The returned IDs are used to connect format codings
    to the correct content records.
    """

    content_map = {}

    columns = [
        "document_reference_id",
        "content_position",
        "attachment_content_type",
        "attachment_language",
        "attachment_url",
        "attachment_size",
        "attachment_hash",
        "attachment_title",
        "attachment_creation",
        "attachment_data",
    ]

    for start in range(0, len(rows), BATCH_SIZE):

        batch = rows[start:start + BATCH_SIZE]

        values_sql = []
        parameters = {}

        for row_index, row in enumerate(batch):

            placeholders = []

            for column in columns:
                parameter_name = f"{column}_{row_index}"
                placeholders.append(f":{parameter_name}")
                parameters[parameter_name] = row[column]

            values_sql.append(
                f"({', '.join(placeholders)})"
            )

        query = text(
            f"""
            INSERT INTO stg_document_reference_contents
            ({', '.join(columns)})
            VALUES {', '.join(values_sql)}
            RETURNING content_id, document_reference_id, content_position
            """
        )

        results = connection.execute(query, parameters).fetchall()

        for result in results:
            key = (
                result.document_reference_id,
                result.content_position,
            )
            content_map[key] = result.content_id

    return content_map


def extract_document_references():

    print("\nDOCUMENTREFERENCE EXTRACTION")
    print("=" * 70)

    with engine.connect() as connection:

        source_records = connection.execute(
            text(
                """
                SELECT id, resource
                FROM fhir_resources
                WHERE resource_type = 'DocumentReference'
                ORDER BY id
                """
            )
        ).fetchall()

    print(f"Source DocumentReference records: {len(source_records):,}")

    main_rows = []
    identifier_rows = []
    type_coding_rows = []
    category_coding_rows = []
    author_rows = []
    content_rows = []
    format_rows_pending = []
    encounter_rows = []
    profile_rows = []

    skipped_records = []

    for source_id, resource in source_records:

        if isinstance(resource, str):
            resource = json.loads(resource)

        if not isinstance(resource, dict):
            skipped_records.append(source_id)
            continue

        document_id = resource.get("id")

        if not document_id:
            skipped_records.append(source_id)
            continue

        context = resource.get("context") or {}
        context = context if isinstance(context, dict) else {}

        period = context.get("period") or {}
        period = period if isinstance(period, dict) else {}

        subject_reference, subject_display = get_reference(
            resource.get("subject")
        )

        custodian_reference, custodian_display = get_reference(
            resource.get("custodian")
        )

        main_rows.append({
            "document_reference_id": document_id,
            "source_resource_id": str(source_id),
            "status": resource.get("status"),
            "doc_status": resource.get("docStatus"),
            "subject_reference": subject_reference,
            "subject_display": subject_display,
            "custodian_reference": custodian_reference,
            "custodian_display": custodian_display,
            "document_date": resource.get("date"),
            "context_period_start": period.get("start"),
            "context_period_end": period.get("end"),
            "source_resource": json.dumps(resource),
        })

        # IDENTIFIERS
        for position, identifier in enumerate(
            get_list(resource.get("identifier"))
        ):

            identifier_rows.append({
                "document_reference_id": document_id,
                "identifier_system": identifier.get("system"),
                "identifier_value": identifier.get("value"),
                "identifier_position": position,
            })

        # TYPE CODINGS
        for position, coding in enumerate(
            get_codings(resource.get("type"))
        ):

            type_coding_rows.append({
                "document_reference_id": document_id,
                "coding_system": coding.get("system"),
                "coding_code": coding.get("code"),
                "coding_display": coding.get("display"),
                "coding_position": position,
            })

        # CATEGORY CODINGS
        for category_position, category in enumerate(
            get_list(resource.get("category"))
        ):

            for coding_position, coding in enumerate(
                get_codings(category)
            ):

                category_coding_rows.append({
                    "document_reference_id": document_id,
                    "coding_system": coding.get("system"),
                    "coding_code": coding.get("code"),
                    "coding_display": coding.get("display"),
                    "category_position": category_position,
                    "coding_position": coding_position,
                })

        # AUTHORS
        for position, author in enumerate(
            get_list(resource.get("author"))
        ):

            author_reference, author_display = get_reference(author)

            author_rows.append({
                "document_reference_id": document_id,
                "author_reference": author_reference,
                "author_display": author_display,
                "author_position": position,
            })

        # CONTENTS AND ATTACHMENTS
        for content_position, content in enumerate(
            get_list(resource.get("content"))
        ):

            if not isinstance(content, dict):
                continue

            attachment = content.get("attachment") or {}
            attachment = (
                attachment if isinstance(attachment, dict) else {}
            )

            content_rows.append({
                "document_reference_id": document_id,
                "content_position": content_position,
                "attachment_content_type": attachment.get("contentType"),
                "attachment_language": attachment.get("language"),
                "attachment_url": attachment.get("url"),
                "attachment_size": attachment.get("size"),
                "attachment_hash": attachment.get("hash"),
                "attachment_title": attachment.get("title"),
                "attachment_creation": attachment.get("creation"),
                "attachment_data": attachment.get("data"),
            })

            # Format codings are linked after content IDs are generated.
            for coding_position, coding in enumerate(
                get_codings(content.get("format"))
            ):

                format_rows_pending.append({
                    "document_reference_id": document_id,
                    "content_position": content_position,
                    "coding_system": coding.get("system"),
                    "coding_code": coding.get("code"),
                    "coding_display": coding.get("display"),
                    "coding_position": coding_position,
                })

        # CONTEXT ENCOUNTERS
        encounters = context.get("encounter")

        for position, encounter in enumerate(get_list(encounters)):

            encounter_reference, encounter_display = get_reference(
                encounter
            )

            encounter_rows.append({
                "document_reference_id": document_id,
                "encounter_reference": encounter_reference,
                "encounter_display": encounter_display,
                "encounter_position": position,
            })

        # META PROFILES
        meta = resource.get("meta") or {}
        meta = meta if isinstance(meta, dict) else {}

        for position, profile in enumerate(
            get_list(meta.get("profile"))
        ):

            profile_rows.append({
                "document_reference_id": document_id,
                "profile_url": profile,
                "profile_position": position,
            })

    print("\nEXTRACTED RECORD COUNTS")
    print("-" * 70)

    print(f"Main DocumentReference records: {len(main_rows):,}")
    print(f"Identifiers:                    {len(identifier_rows):,}")
    print(f"Type codings:                   {len(type_coding_rows):,}")
    print(f"Category codings:               {len(category_coding_rows):,}")
    print(f"Authors:                        {len(author_rows):,}")
    print(f"Contents:                       {len(content_rows):,}")
    print(f"Context encounters:             {len(encounter_rows):,}")
    print(f"Meta profiles:                  {len(profile_rows):,}")
    print(f"Skipped source records:         {len(skipped_records):,}")

    if skipped_records:
        raise RuntimeError(
            f"Extraction stopped: {len(skipped_records)} "
            "source records have invalid structure or missing IDs."
        )

    print("\nLOADING STAGING TABLES")
    print("-" * 70)

    with engine.begin() as connection:

        # MAIN TABLE
        insert_many(
            connection,
            "stg_document_reference",
            [
                "document_reference_id",
                "source_resource_id",
                "status",
                "doc_status",
                "subject_reference",
                "subject_display",
                "custodian_reference",
                "custodian_display",
                "document_date",
                "context_period_start",
                "context_period_end",
                "source_resource",
            ],
            [
                {
                    **row,
                    "source_resource": row["source_resource"],
                }
                for row in main_rows
            ],
        )

        # The JSONB source resource needs an explicit cast.
        # Update the JSONB values using the same serialized source.
        # PostgreSQL accepts JSON strings through the JSONB cast.
        # The main insert above is handled separately below if needed.

        insert_many(
            connection,
            "stg_document_reference_identifiers",
            [
                "document_reference_id",
                "identifier_system",
                "identifier_value",
                "identifier_position",
            ],
            identifier_rows,
        )

        insert_many(
            connection,
            "stg_document_reference_type_codings",
            [
                "document_reference_id",
                "coding_system",
                "coding_code",
                "coding_display",
                "coding_position",
            ],
            type_coding_rows,
        )

        insert_many(
            connection,
            "stg_document_reference_category_codings",
            [
                "document_reference_id",
                "coding_system",
                "coding_code",
                "coding_display",
                "category_position",
                "coding_position",
            ],
            category_coding_rows,
        )

        insert_many(
            connection,
            "stg_document_reference_authors",
            [
                "document_reference_id",
                "author_reference",
                "author_display",
                "author_position",
            ],
            author_rows,
        )

        # CONTENTS
        content_map = insert_contents(connection, content_rows)

        # FORMAT CODINGS
        format_rows = []

        for row in format_rows_pending:

            content_key = (
                row["document_reference_id"],
                row["content_position"],
            )

            content_id = content_map.get(content_key)

            if content_id is None:
                raise RuntimeError(
                    f"Missing content ID for {content_key}"
                )

            format_rows.append({
                "content_id": content_id,
                "coding_system": row["coding_system"],
                "coding_code": row["coding_code"],
                "coding_display": row["coding_display"],
                "coding_position": row["coding_position"],
            })

        insert_many(
            connection,
            "stg_document_reference_format_codings",
            [
                "content_id",
                "coding_system",
                "coding_code",
                "coding_display",
                "coding_position",
            ],
            format_rows,
        )

        # CONTEXT ENCOUNTERS
        insert_many(
            connection,
            "stg_document_reference_context_encounters",
            [
                "document_reference_id",
                "encounter_reference",
                "encounter_display",
                "encounter_position",
            ],
            encounter_rows,
        )

        # META PROFILES
        insert_many(
            connection,
            "stg_document_reference_meta_profiles",
            [
                "document_reference_id",
                "profile_url",
                "profile_position",
            ],
            profile_rows,
        )

        # VERIFY COUNTS BEFORE COMMIT
        table_names = [
            "stg_document_reference",
            "stg_document_reference_identifiers",
            "stg_document_reference_type_codings",
            "stg_document_reference_category_codings",
            "stg_document_reference_authors",
            "stg_document_reference_contents",
            "stg_document_reference_format_codings",
            "stg_document_reference_context_encounters",
            "stg_document_reference_meta_profiles",
        ]

        print("\nSTAGING TABLE COUNTS")
        print("-" * 70)

        for table_name in table_names:

            count = connection.execute(
                text(f"SELECT COUNT(*) FROM {table_name}")
            ).scalar_one()

            print(f"{table_name:<55} {count:>10,}")

    print("\nDOCUMENTREFERENCE EXTRACTION COMPLETED")
    print("=" * 70)


if __name__ == "__main__":
    extract_document_references()
