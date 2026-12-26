"""F6: the item table holds everything the Reviewer checks. Writing items comes in M2b."""

from sqlalchemy import Engine, inspect


def test_f6_migrations_create_the_item_table(engine: Engine) -> None:
    columns = {c["name"]: c for c in inspect(engine).get_columns("item")}
    assert set(columns) == {
        "id",
        "created_at",
        "concept_id",
        "segment_id",
        "question",
        "options",
        "key_index",
        "cited_start_s",
        "cited_end_s",
        "cited_quote",
        "distractor_concepts",
        "status",
        "review_log",
        "prompt_version",
        "model",
        "screenshot_id",  # F21 (0032): the screenshot an image-based question rests on
        "note_id",  # F29 (0041): the learner's note a question was written from
        "planted",  # F19 (0045): what a "Spot the error" question changed
    }
    # Untimed transcripts have no timestamps, so the cited span's times may be empty.
    assert columns["cited_start_s"]["nullable"] and columns["cited_end_s"]["nullable"]
    assert all(c["default"] is None for c in columns.values())  # values come from Python (rules P4, P5)


def test_f6_live_items_for_a_concept_are_indexed(engine: Engine) -> None:
    indexes = {i["name"]: i["column_names"] for i in inspect(engine).get_indexes("item")}
    assert indexes["ix_item_concept_id_status"] == ["concept_id", "status"]
