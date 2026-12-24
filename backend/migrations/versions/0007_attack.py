"""attack

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "attack_references",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("content_sha256", sa.LargeBinary(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("citation", sa.String(), nullable=False),
        sa.Column("url", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attack_references")),
        sa.UniqueConstraint("content_sha256", name=op.f("uq_attack_references_content_sha256")),
    )
    op.create_table(
        "attack_releases",
        sa.Column("number", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("version", sa.String(), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_url", sa.String(), nullable=False),
        sa.Column("content_sha256", sa.LargeBinary(), nullable=False),
        sa.Column("copyright", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("number", name=op.f("pk_attack_releases")),
        sa.UniqueConstraint("version", name=op.f("uq_attack_releases_version")),
    )
    op.create_table(
        "attack_objects",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("attack_id", sa.String(collation="C"), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("aliases", postgresql.ARRAY(sa.TEXT()), nullable=False),
        sa.Column("tactics", postgresql.ARRAY(sa.TEXT()), nullable=False),
        sa.Column("platforms", postgresql.ARRAY(sa.TEXT()), nullable=False),
        sa.Column("parent_id", sa.String(), nullable=True),
        sa.Column("replaced_by", sa.String(), nullable=True),
        sa.Column("revoked", sa.Boolean(), nullable=False),
        sa.Column("deprecated", sa.Boolean(), nullable=False),
        sa.Column("url", sa.String(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reference_ids", postgresql.ARRAY(sa.BIGINT()), nullable=False),
        sa.Column("first_release", sa.Integer(), nullable=False),
        sa.Column("until_release", sa.Integer(), nullable=True),
        sa.Column("content_sha256", sa.LargeBinary(), nullable=False),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], name=op.f("fk_attack_objects_entity_id")),
        sa.ForeignKeyConstraint(
            ["first_release"], ["attack_releases.number"], name=op.f("fk_attack_objects_first_release")
        ),
        sa.ForeignKeyConstraint(
            ["until_release"], ["attack_releases.number"], name=op.f("fk_attack_objects_until_release")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attack_objects")),
        sa.UniqueConstraint(
            "entity_id", "first_release", name=op.f("uq_attack_objects_entity_id_first_release")
        ),
    )
    op.create_index(op.f("ix_attack_objects_attack_id"), "attack_objects", ["attack_id"], unique=False)
    op.create_table(
        "attack_relationships",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("stix_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(), nullable=False),
        sa.Column("classification", sa.String(), nullable=False),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("from_entity_id", sa.BigInteger(), nullable=False),
        sa.Column("to_entity_id", sa.BigInteger(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("reference_ids", postgresql.ARRAY(sa.BIGINT()), nullable=False),
        sa.Column("first_release", sa.Integer(), nullable=False),
        sa.Column("until_release", sa.Integer(), nullable=True),
        sa.Column("content_sha256", sa.LargeBinary(), nullable=False),
        sa.CheckConstraint(
            "classification IN ('observed', 'source_claim', 'analyst', 'inferred')",
            name=op.f("ck_attack_relationships_classification"),
        ),
        sa.CheckConstraint(
            "type IN ('uses', 'mitigates', 'attributed-to')", name=op.f("ck_attack_relationships_type")
        ),
        sa.CheckConstraint("cardinality(reference_ids) > 0", name=op.f("ck_attack_relationships_evidence")),
        sa.ForeignKeyConstraint(
            ["first_release"], ["attack_releases.number"], name=op.f("fk_attack_relationships_first_release")
        ),
        sa.ForeignKeyConstraint(
            ["from_entity_id"], ["entities.id"], name=op.f("fk_attack_relationships_from_entity_id")
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["sources.id"], name=op.f("fk_attack_relationships_source_id")
        ),
        sa.ForeignKeyConstraint(
            ["to_entity_id"], ["entities.id"], name=op.f("fk_attack_relationships_to_entity_id")
        ),
        sa.ForeignKeyConstraint(
            ["until_release"], ["attack_releases.number"], name=op.f("fk_attack_relationships_until_release")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attack_relationships")),
        sa.UniqueConstraint(
            "stix_id", "first_release", name=op.f("uq_attack_relationships_stix_id_first_release")
        ),
    )
    op.create_index(
        op.f("ix_attack_relationships_from_entity_id"),
        "attack_relationships",
        ["from_entity_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_attack_relationships_to_entity_id"), "attack_relationships", ["to_entity_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_attack_relationships_to_entity_id"), table_name="attack_relationships")
    op.drop_index(op.f("ix_attack_relationships_from_entity_id"), table_name="attack_relationships")
    op.drop_table("attack_relationships")
    op.drop_index(op.f("ix_attack_objects_attack_id"), table_name="attack_objects")
    op.drop_table("attack_objects")
    op.drop_table("attack_releases")
    op.drop_table("attack_references")
