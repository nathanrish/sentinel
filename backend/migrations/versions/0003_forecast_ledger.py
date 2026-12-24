"""forecast ledger

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

APPEND_ONLY_TABLES = ("forecasts", "forecast_outcomes", "forecast_corrections", "withheld_forecasts")


def upgrade() -> None:
    op.create_table(
        "withheld_forecasts",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("model_version", sa.String(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason_code", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_withheld_forecasts")),
        sa.UniqueConstraint(
            "week_start",
            "model_version",
            "reason_code",
            name=op.f("uq_withheld_forecasts_week_start_model_version_reason_code"),
        ),
    )
    op.create_table(
        "forecasts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("model_version", sa.String(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data_cutoff", sa.DateTime(timezone=True), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_sha256", sa.String(), nullable=False),
        sa.Column("mean", sa.Double(), nullable=False),
        sa.Column("variance", sa.Double(), nullable=False),
        sa.Column("interval_level", sa.Double(), nullable=False),
        sa.Column("lower", sa.Integer(), nullable=False),
        sa.Column("upper", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "issued_at < (week_start::timestamp AT TIME ZONE 'UTC')",
            name=op.f("ck_forecasts_issued_before_week"),
        ),
        sa.CheckConstraint("extract(isodow FROM week_start) = 1", name=op.f("ck_forecasts_starts_on_monday")),
        sa.ForeignKeyConstraint(["run_id"], ["source_runs.id"], name=op.f("fk_forecasts_run_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forecasts")),
        sa.UniqueConstraint(
            "week_start", "model_version", name=op.f("uq_forecasts_week_start_model_version")
        ),
    )
    op.create_table(
        "forecast_corrections",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("forecast_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("explanation", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["forecast_id"], ["forecasts.id"], name=op.f("fk_forecast_corrections_forecast_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forecast_corrections")),
    )
    op.create_index(
        op.f("ix_forecast_corrections_forecast_id"), "forecast_corrections", ["forecast_id"], unique=False
    )
    op.create_table(
        "forecast_outcomes",
        sa.Column("forecast_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("scored_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("log_score", sa.Double(), nullable=False),
        sa.Column("absolute_error", sa.Double(), nullable=False),
        sa.Column("within_interval", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["forecast_id"], ["forecasts.id"], name=op.f("fk_forecast_outcomes_forecast_id")
        ),
        sa.ForeignKeyConstraint(["run_id"], ["source_runs.id"], name=op.f("fk_forecast_outcomes_run_id")),
        sa.PrimaryKeyConstraint("forecast_id", name=op.f("pk_forecast_outcomes")),
    )
    for table in APPEND_ONLY_TABLES:
        op.execute(
            f"CREATE TRIGGER append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON {table} "
            "FOR EACH STATEMENT EXECUTE FUNCTION reject_change()"
        )


def downgrade() -> None:
    op.drop_table("forecast_outcomes")
    op.drop_index(op.f("ix_forecast_corrections_forecast_id"), table_name="forecast_corrections")
    op.drop_table("forecast_corrections")
    op.drop_table("forecasts")
    op.drop_table("withheld_forecasts")
