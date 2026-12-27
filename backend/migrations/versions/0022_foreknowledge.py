"""experiments say whether their author may know the outcomes

Revision ID: 0022
Revises: 0021
"""

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Until now only people could submit an experiment.
    op.add_column(
        "experiments", sa.Column("foreknowledge", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.alter_column("experiments", "foreknowledge", server_default=None)


def downgrade() -> None:
    op.drop_column("experiments", "foreknowledge")
