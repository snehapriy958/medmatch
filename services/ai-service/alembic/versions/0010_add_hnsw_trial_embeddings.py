"""add HNSW cosine index on trial_embeddings

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op

from app.config.settings import settings


revision: str = "0010"
down_revision: Union[str, Sequence[str], None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    m_val = int(getattr(settings, "HNSW_M", 16))
    ef_construction_val = int(getattr(settings, "HNSW_EF_CONSTRUCTION", 64))
    op.execute(
        f"""
        CREATE INDEX IF NOT EXISTS ix_trial_embeddings_embedding_hnsw
        ON trial_embeddings
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = {m_val}, ef_construction = {ef_construction_val});
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_trial_embeddings_embedding_hnsw;")
