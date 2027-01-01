
from sqlalchemy import text

from ingestion.database import engine


def fix_format_codings():

    print("\nDOCUMENTREFERENCE FORMAT CODING REPAIR")
    print("=" * 65)

    with engine.begin() as connection:

        before_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_document_reference_format_codings
            """)
        ).scalar_one()

        connection.execute(
            text("""
                INSERT INTO stg_document_reference_format_codings (
                    content_id,
                    coding_system,
                    coding_code,
                    coding_display,
                    coding_position
                )
                SELECT
                    c.content_id,
                    content_item.item->'format'->>'system',
                    content_item.item->'format'->>'code',
                    content_item.item->'format'->>'display',
                    0
                FROM stg_document_reference d
                CROSS JOIN LATERAL
                    jsonb_array_elements(
                        d.source_resource->'content'
                    ) WITH ORDINALITY
                    AS content_item(item, position)
                JOIN stg_document_reference_contents c
                    ON c.document_reference_id =
                       d.document_reference_id
                   AND c.content_position =
                       content_item.position - 1
                WHERE jsonb_typeof(
                    content_item.item->'format'
                ) = 'object'
                ON CONFLICT (content_id, coding_position)
                DO NOTHING
            """)
        )

        after_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_document_reference_format_codings
            """)
        ).scalar_one()

        source_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM stg_document_reference d
                CROSS JOIN LATERAL
                    jsonb_array_elements(
                        d.source_resource->'content'
                    ) AS content_item(item)
                WHERE jsonb_typeof(
                    content_item.item->'format'
                ) = 'object'
            """)
        ).scalar_one()

    print(f"Before repair:       {before_count:,}")
    print(f"New records added:   {after_count - before_count:,}")
    print(f"After repair:        {after_count:,}")
    print(f"Expected records:    {source_count:,}")

    if after_count != source_count:
        raise RuntimeError("Format coding count does not match source.")

    print("\nPASS: Format coding records successfully repaired.")


if __name__ == "__main__":
    fix_format_codings()
