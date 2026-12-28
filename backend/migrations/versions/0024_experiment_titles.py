"""experiments have a title

Revision ID: 0024
Revises: 0023
"""

import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("experiments", sa.Column("title", sa.String(), nullable=False, server_default="Untitled"))
    op.alter_column("experiments", "title", server_default=None)
    op.create_check_constraint(op.f("ck_experiments_title"), "experiments", r"title ~ '\S'")


def downgrade() -> None:
    op.drop_column("experiments", "title")
