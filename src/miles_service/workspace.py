"""Microsoft Graph calls that build a project's workspace at kickoff (002, T213).

Called only from approvals.apply() for an approved Kickoff, step by step, in the order of
kickoff.workspace_steps(). Every method returns the ID of what it created so apply() can
record it and undo it if a later step fails (FR-KO-015).
"""

from __future__ import annotations

from datetime import date


class WorkspaceClient:
    """Thin wrapper over msgraph-sdk with the app identity. Task T213."""

    async def create_channel(self, team_id: str, name: str, description: str, channel_type: str,
                             owner_oid: str) -> str:
        """POST /teams/{team_id}/channels; private channels need the PM as owner (R-17)."""
        raise NotImplementedError("T213: create channel")

    async def delete_channel(self, team_id: str, channel_id: str) -> None:
        raise NotImplementedError("T213: delete channel (rollback)")

    async def add_team_members(self, team_id: str, user_ids: list[str]) -> list[str]:
        """Add people not yet in the team; returns those Miles added (only they are removed on rollback)."""
        raise NotImplementedError("T213: add team members")

    async def add_channel_members(self, team_id: str, channel_id: str, user_ids: list[str]) -> None:
        raise NotImplementedError("T213: add private channel members")

    async def remove_team_members(self, team_id: str, user_ids: list[str]) -> None:
        raise NotImplementedError("T213: remove members Miles added (rollback)")

    async def create_plan(self, group_id: str, title: str) -> str:
        """POST /planner/plans with the delivery team's group as container (R-17)."""
        raise NotImplementedError("T213: create plan")

    async def delete_plan(self, plan_id: str) -> None:
        raise NotImplementedError("T213: delete plan (rollback)")

    async def add_planner_tab(self, team_id: str, channel_id: str, plan_id: str, title: str) -> str:
        raise NotImplementedError("T213: pin Planner tab")

    async def create_bucket(self, plan_id: str, name: str, order_hint: str) -> str:
        raise NotImplementedError("T213: create bucket")

    async def create_dated_task(self, plan_id: str, bucket_id: str, title: str, start: date | None,
                                due: date | None, assignee_oid: str | None, why_note: str) -> str:
        """Kickoff only: the one time Miles sets dates and an assignee (Constitution I, 1.3.0)."""
        raise NotImplementedError("T213: create task with first dates")

    async def create_folder(self, drive_id: str, parent_item_id: str, name: str) -> str:
        raise NotImplementedError("T213: create folder")

    async def copy_file(self, drive_id: str, item_id: str, target_folder_id: str) -> str:
        raise NotImplementedError("T213: copy proposal / BOM")

    async def delete_item(self, drive_id: str, item_id: str) -> None:
        raise NotImplementedError("T213: delete folder (rollback)")
