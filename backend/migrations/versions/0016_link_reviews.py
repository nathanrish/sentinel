"""what analysts think of a link

Revision ID: 0016
Revises: 0015
"""

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "link_reviews",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("relation", sa.String(), nullable=False),
        sa.Column("start_type", sa.String(), nullable=False),
        sa.Column("start_key", sa.String(), nullable=False),
        sa.Column("end_type", sa.String(), nullable=False),
        sa.Column("end_key", sa.String(), nullable=False),
        sa.Column("verdict", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "verdict IN ('supported', 'disputed', 'withdrawn')", name=op.f("ck_link_reviews_verdict")
        ),
        sa.CheckConstraint(r"reason ~ '\S'", name=op.f("ck_link_reviews_reason")),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], name=op.f("fk_link_reviews_account_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_link_reviews")),
    )
    op.create_index(op.f("ix_link_reviews_start_type_start_key"), "link_reviews", ["start_type", "start_key"])
    op.create_index(op.f("ix_link_reviews_end_type_end_key"), "link_reviews", ["end_type", "end_key"])
    op.execute(
        "CREATE TRIGGER append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON link_reviews "
        "FOR EACH STATEMENT EXECUTE FUNCTION reject_change()"
    )


def downgrade() -> None:
    op.drop_table("link_reviews")
