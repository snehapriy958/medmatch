"""add search_vector tsvector and GIN index for hybrid trial retrieval

Revision ID: 0009
Revises: 6f0604b23df6
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0009"
down_revision: Union[str, Sequence[str], None] = "6f0604b23df6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "trials",
        sa.Column("search_vector", postgresql.TSVECTOR(), nullable=True),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION trials_search_vector_trigger()
        RETURNS trigger AS $$
        BEGIN
            NEW.search_vector := to_tsvector(
                'english',
                coalesce(NEW.title, '') || ' ' ||
                coalesce(NEW.condition, '') || ' ' ||
                coalesce(NEW.brief_summary, '') || ' ' ||
                coalesce(NEW.phase, '') || ' ' ||
                coalesce(NEW.status, '')
            );
            RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
        """
    )

    op.execute(
        """
        CREATE TRIGGER trg_trials_search_vector
        BEFORE INSERT OR UPDATE OF title, condition, brief_summary, phase, status
        ON trials
        FOR EACH ROW
        EXECUTE FUNCTION trials_search_vector_trigger();
        """
    )

    op.execute(
        """
        UPDATE trials t
        SET search_vector = to_tsvector(
            'english',
            coalesce(t.title, '') || ' ' ||
            coalesce(t.condition, '') || ' ' ||
            coalesce(t.brief_summary, '') || ' ' ||
            coalesce(t.phase, '') || ' ' ||
            coalesce(t.status, '') || ' ' ||
            coalesce((
                SELECT string_agg(tc.description, ' ')
                FROM trial_criteria tc
                WHERE tc.trial_id = t.id
            ), '')
        );
        """
    )

    op.create_index(
        "ix_trials_search_vector",
        "trials",
        ["search_vector"],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index("ix_trials_search_vector", table_name="trials")
    op.execute("DROP TRIGGER IF EXISTS trg_trials_search_vector ON trials;")
    op.execute("DROP FUNCTION IF EXISTS trials_search_vector_trigger();")
    op.drop_column("trials", "search_vector")
