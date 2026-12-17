"""UPBI planning tables

Revision ID: 0003_upbi_planning
Revises: 0002_identity_workspace_audit
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0003_upbi_planning"
down_revision = "0002_identity_workspace_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.String(length=32),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("primary_domain", sa.String(length=64), nullable=False),
        sa.Column("secondary_domains_json", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_by",
            sa.String(length=32),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "slug", name="uq_project_workspace_slug"),
    )
    op.create_index("ix_projects_workspace_id", "projects", ["workspace_id"], unique=False)

    op.create_table(
        "project_assessments",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=32),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("playbook_id", sa.String(length=64), nullable=False),
        sa.Column("facts_json", sa.Text(), nullable=False),
        sa.Column("assumptions_json", sa.Text(), nullable=False),
        sa.Column("unknowns_json", sa.Text(), nullable=False),
        sa.Column("constraints_json", sa.Text(), nullable=False),
        sa.Column("evidence_refs_json", sa.Text(), nullable=False),
        sa.Column(
            "created_by",
            sa.String(length=32),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_project_assessments_project_id", "project_assessments", ["project_id"], unique=False
    )

    op.create_table(
        "plan_revisions",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=32),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "assessment_id",
            sa.String(length=32),
            sa.ForeignKey("project_assessments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("is_immutable", sa.Boolean(), nullable=False),
        sa.Column("content_digest", sa.String(length=64), nullable=False),
        sa.Column("architecture_summary", sa.Text(), nullable=False),
        sa.Column("test_strategy_json", sa.Text(), nullable=False),
        sa.Column("uncertainty_notes_json", sa.Text(), nullable=False),
        sa.Column(
            "approved_by",
            sa.String(length=32),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approval_note", sa.Text(), nullable=False),
        sa.Column(
            "created_by",
            sa.String(length=32),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "version_number", name="uq_plan_project_version"),
    )
    op.create_index("ix_plan_revisions_project_id", "plan_revisions", ["project_id"], unique=False)

    op.create_table(
        "plan_requirements",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column(
            "plan_revision_id",
            sa.String(length=32),
            sa.ForeignKey("plan_revisions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("epistemic_status", sa.String(length=32), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("source_ref", sa.String(length=256), nullable=False),
    )
    op.create_index(
        "ix_plan_requirements_plan_revision_id",
        "plan_requirements",
        ["plan_revision_id"],
        unique=False,
    )

    op.create_table(
        "plan_milestones",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column(
            "plan_revision_id",
            sa.String(length=32),
            sa.ForeignKey("plan_revisions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("exit_criteria", sa.Text(), nullable=False),
    )
    op.create_index(
        "ix_plan_milestones_plan_revision_id",
        "plan_milestones",
        ["plan_revision_id"],
        unique=False,
    )

    op.create_table(
        "plan_tasks",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column(
            "plan_revision_id",
            sa.String(length=32),
            sa.ForeignKey("plan_revisions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "milestone_id",
            sa.String(length=32),
            sa.ForeignKey("plan_milestones.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("domain", sa.String(length=64), nullable=False),
        sa.Column("epistemic_status", sa.String(length=32), nullable=False),
        sa.Column("depends_on_codes_json", sa.Text(), nullable=False),
        sa.Column("verification_method", sa.String(length=256), nullable=False),
    )
    op.create_index(
        "ix_plan_tasks_plan_revision_id", "plan_tasks", ["plan_revision_id"], unique=False
    )

    op.create_table(
        "plan_risks",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column(
            "plan_revision_id",
            sa.String(length=32),
            sa.ForeignKey("plan_revisions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("likelihood", sa.String(length=16), nullable=False),
        sa.Column("mitigation", sa.Text(), nullable=False),
        sa.Column("epistemic_status", sa.String(length=32), nullable=False),
        sa.Column("owner_role", sa.String(length=64), nullable=False),
    )
    op.create_index(
        "ix_plan_risks_plan_revision_id", "plan_risks", ["plan_revision_id"], unique=False
    )


def downgrade() -> None:
    op.drop_table("plan_risks")
    op.drop_table("plan_tasks")
    op.drop_table("plan_milestones")
    op.drop_table("plan_requirements")
    op.drop_table("plan_revisions")
    op.drop_table("project_assessments")
    op.drop_table("projects")
