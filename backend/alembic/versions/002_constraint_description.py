"""add constraint description

Revision ID: 002
Revises: 001
Create Date: 2026-06-11
"""

from alembic import op
import sqlalchemy as sa

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("constraints", sa.Column("description", sa.Text(), nullable=False, server_default=""))
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TYPE constrainttype ADD VALUE IF NOT EXISTS 'natural_language'")


def downgrade() -> None:
    op.drop_column("constraints", "description")
