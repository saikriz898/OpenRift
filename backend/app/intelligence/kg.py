"""Relational Engineering Knowledge Graph (kg_edges) for PostgreSQL and SQLite."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import KgEdge


def add_kg_edge(
    db: Session,
    *,
    workspace_id: str,
    source_type: str,
    source_id: str,
    relation_type: str,
    target_type: str,
    target_id: str,
    provenance: str,
    metadata: dict[str, object] | None = None,
) -> KgEdge:
    """Create a typed, provenance-tracked relationship edge inside a workspace."""
    edge = KgEdge(
        workspace_id=workspace_id,
        source_type=source_type,
        source_id=source_id,
        relation_type=relation_type,
        target_type=target_type,
        target_id=target_id,
        provenance=provenance,
        metadata_json=json.dumps(metadata or {}),
    )
    db.add(edge)
    db.flush()
    return edge


def query_kg_edges(
    db: Session,
    *,
    workspace_id: str,
    source_id: str | None = None,
    relation_type: str | None = None,
    target_id: str | None = None,
) -> list[KgEdge]:
    """Query tenant-isolated relational Knowledge Graph edges."""
    stmt = select(KgEdge).where(KgEdge.workspace_id == workspace_id)
    if source_id is not None:
        stmt = stmt.where(KgEdge.source_id == source_id)
    if relation_type is not None:
        stmt = stmt.where(KgEdge.relation_type == relation_type)
    if target_id is not None:
        stmt = stmt.where(KgEdge.target_id == target_id)
    return list(db.execute(stmt.order_by(KgEdge.created_at.asc())).scalars().all())
