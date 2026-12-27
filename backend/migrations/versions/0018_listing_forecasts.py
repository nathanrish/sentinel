"""forecasts of which new CVEs enter KEV

Revision ID: 0018
Revises: 0017
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

TABLES = ("listing_forecast_days", "listing_scores", "withheld_listing_forecasts")


def upgrade() -> None:
    op.create_table(
        "listing_forecast_days",
        sa.Column("published_on", sa.Date(), nullable=False),
        sa.Column("model_version", sa.String(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("epss_model", sa.String(), nullable=False),
        sa.Column("base_rate", sa.Double(), nullable=False),
        sa.Column("forecasts", sa.LargeBinary(), nullable=False),
        sa.CheckConstraint(
            "issued_at >= ((published_on + 2)::timestamp AT TIME ZONE 'UTC')"
            " AND issued_at < ((published_on + 2)::timestamp AT TIME ZONE 'UTC') + interval '12 hours'",
            name=op.f("ck_listing_forecast_days_issued_in_time"),
        ),
        sa.ForeignKeyConstraint(["run_id"], ["source_runs.id"], name=op.f("fk_listing_forecast_days_run_id")),
        sa.PrimaryKeyConstraint("published_on", "model_version", name=op.f("pk_listing_forecast_days")),
    )
    op.create_table(
        "listing_scores",
        sa.Column("published_on", sa.Date(), nullable=False),
        sa.Column("model_version", sa.String(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("scored_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cves", sa.Integer(), nullable=False),
        sa.Column("listed", postgresql.ARRAY(sa.TEXT()), nullable=False),
        sa.Column("expected", sa.Double(), nullable=False),
        sa.Column("log_loss", sa.Double(), nullable=False),
        sa.Column("benchmark_log_loss", sa.Double(), nullable=False),
        sa.Column("base_rate_log_loss", sa.Double(), nullable=False),
        sa.ForeignKeyConstraint(
            ["published_on", "model_version"],
            ["listing_forecast_days.published_on", "listing_forecast_days.model_version"],
            name=op.f("fk_listing_scores_published_on"),
        ),
        sa.ForeignKeyConstraint(["run_id"], ["source_runs.id"], name=op.f("fk_listing_scores_run_id")),
        sa.PrimaryKeyConstraint("published_on", "model_version", name=op.f("pk_listing_scores")),
    )
    op.create_table(
        "withheld_listing_forecasts",
        sa.Column("published_on", sa.Date(), nullable=False),
        sa.Column("model_version", sa.String(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("published_on", "model_version", name=op.f("pk_withheld_listing_forecasts")),
    )
    for table in TABLES:
        op.execute(
            f"CREATE TRIGGER append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON {table} "
            "FOR EACH STATEMENT EXECUTE FUNCTION reject_change()"
        )


def downgrade() -> None:
    for table in ("listing_scores", "listing_forecast_days", "withheld_listing_forecasts"):
        op.drop_table(table)
