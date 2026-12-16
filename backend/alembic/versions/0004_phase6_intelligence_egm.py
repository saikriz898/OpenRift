"""phase 6 intelligence agents skills tools kg and egm

Revision ID: 0004_phase6_intelligence_egm
Revises: 0003_upbi_planning
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0004_phase6_intelligence_egm"
down_revision = "0003_upbi_planning"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_definitions",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("agent_id", sa.String(length=80), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("lifecycle_status", sa.String(length=32), nullable=False),
        sa.Column("spec_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("agent_id", "version", name="uq_agent_id_version"),
    )
    op.create_index("ix_agent_definitions_agent_id", "agent_definitions", ["agent_id"])

    op.create_table(
        "skill_definitions",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("skill_id", sa.String(length=80), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("domain", sa.String(length=64), nullable=False),
        sa.Column("maturity_status", sa.String(length=32), nullable=False),
        sa.Column("spec_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("skill_id", "version", name="uq_skill_id_version"),
    )
    op.create_index("ix_skill_definitions_skill_id", "skill_definitions", ["skill_id"])
    op.create_index("ix_skill_definitions_domain", "skill_definitions", ["domain"])

    op.create_table(
        "tool_definitions",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("tool_id", sa.String(length=96), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("requires_approval", sa.Boolean(), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("spec_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tool_definitions_tool_id", "tool_definitions", ["tool_id"], unique=True)

    op.create_table(
        "kg_edges",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.String(length=32),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_type", sa.String(length=48), nullable=False),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("relation_type", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=48), nullable=False),
        sa.Column("target_id", sa.String(length=128), nullable=False),
        sa.Column("provenance", sa.String(length=256), nullable=False),
        sa.Column("metadata_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_kg_edges_workspace_id", "kg_edges", ["workspace_id"])
    op.create_index("ix_kg_edges_source_type", "kg_edges", ["source_type"])
    op.create_index("ix_kg_edges_source_id", "kg_edges", ["source_id"])
    op.create_index("ix_kg_edges_relation_type", "kg_edges", ["relation_type"])
    op.create_index("ix_kg_edges_target_type", "kg_edges", ["target_type"])
    op.create_index("ix_kg_edges_target_id", "kg_edges", ["target_id"])

    op.create_table(
        "memory_entries",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.String(length=32),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            sa.String(length=32),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("entry_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("provenance", sa.String(length=256), nullable=False),
        sa.Column("sensitivity", sa.String(length=32), nullable=False),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
        sa.Column("retention_days", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_by",
            sa.String(length=32),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "approved_by",
            sa.String(length=32),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_memory_entries_workspace_id", "memory_entries", ["workspace_id"])
    op.create_index("ix_memory_entries_project_id", "memory_entries", ["project_id"])


def downgrade() -> None:
    op.drop_table("memory_entries")
    op.drop_table("kg_edges")
    op.drop_table("tool_definitions")
    op.drop_table("skill_definitions")
    op.drop_table("agent_definitions")
