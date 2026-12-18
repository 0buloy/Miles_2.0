"""Push project files and records into Azure AI Search (000 plan, "Content ingestion")."""

from __future__ import annotations

INDEXES = ("miles-content", "miles-records", "miles-lessons")


async def ingest_project_files(project_id: str) -> int:
    """Changed files in the project site (Sites.Selected) -> chunks -> embeddings ->
    miles-content with project_id, plus Document evidence rows. Each new or changed file is
    screened once with guardrails.screen_document() and the verdict stored in
    evidence.screening (FR-PLT-018). Task T022."""
    raise NotImplementedError("T022: ingestion")


async def push_records(project_id: str, codes: list[str]) -> None:
    """Upsert changed records into miles-records after an apply. Task T014."""
    raise NotImplementedError("T014: push records")
