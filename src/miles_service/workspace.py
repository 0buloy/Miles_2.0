"""Microsoft Graph calls that build a project's workspace at kickoff (002, T213).

Called only from approvals.apply() for an approved Kickoff, step by step, in the order of
kickoff.workspace_steps(), and from the planner-sync job for the "finish" steps. Every
method returns the ID of what it created so apply() can record it and undo it if a later
step fails (FR-KO-015).

Private channels (the default) differ in four places, all [VERIFY] in R-17: members must
be team members first; Miles must be added to the channel to post and hear @Miles; the
plan is shared through a Planner roster, not the team's group; and the channel's files
live on their own site, which Miles can only reach after the site-grant workflow runs.
"""

from __future__ import annotations

from datetime import date


class WorkspaceClient:
    """Thin wrapper over msgraph-sdk with the app identity. Task T213."""

    async def create_channel(self, team_id: str, name: str, description: str, channel_type: str,
                             owner_oids: list[str], member_oids: list[str]) -> str:
        """POST /teams/{team_id}/channels. Private: membershipType 'private' with the PM (and
        the deputy) as owners and the members in the same request; app-only calls must name
        at least one owner (R-17)."""
        raise NotImplementedError("T213: create channel")

    async def add_app_to_channel(self, team_id: str, channel_id: str, teams_app_id: str) -> None:
        """Make Miles available in a private channel so it can post and receive @Miles
        (Teams 'apps in private channels'; R-17 [VERIFY]). If the tenant does not have it
        yet, apply() records the fallback: posts go to the PM's personal chat."""
        raise NotImplementedError("T213: add Miles to the private channel")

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
        """Standard channel: POST /planner/plans with the delivery team's group as container."""
        raise NotImplementedError("T213: create plan")

    async def create_roster_plan(self, title: str, member_oids: list[str]) -> tuple[str, str]:
        """Private channel: POST /planner/rosters, add the channel's people, then a plan with
        the roster as container, so only they can open it (beta; R-17 [VERIFY]). Returns
        (roster_id, plan_id). Fallback: create_plan on the group, with a review-card warning."""
        raise NotImplementedError("T213: create roster plan")

    async def delete_roster(self, roster_id: str) -> None:
        raise NotImplementedError("T213: delete roster and its plan (rollback)")

    async def delete_plan(self, plan_id: str) -> None:
        raise NotImplementedError("T213: delete plan (rollback)")

    async def add_planner_tab(self, team_id: str, channel_id: str, plan_id: str, title: str) -> str:
        """Planner tab; where Teams has no Planner tab for private channels, a website tab
        that opens the plan (R-17)."""
        raise NotImplementedError("T213: pin Planner tab")

    async def channel_files_folder(self, team_id: str, channel_id: str) -> tuple[str, str] | None:
        """GET /teams/{id}/channels/{id}/filesFolder -> (drive_id, folder_item_id), or None while
        Teams is still setting up a private channel's site (404) or Miles has no access yet."""
        raise NotImplementedError("T213: find the channel's files folder")

    async def request_site_grant(self, channel_id: str) -> None:
        """Ask the site-grant workflow to give Miles write on this channel's own site. It takes
        only a channel ID, checks the channel is in the delivery team, finds the site itself
        and grants only Miles (infra/main.bicep, R-17). Miles never holds Sites.FullControl.All."""
        raise NotImplementedError("T213: request the private channel site grant")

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
        """Private channels: remove the proposal and BOM from the shared Kickoff folder once the
        copies are in the channel (shown on the review card before Approve). Goes to the site's
        recycle bin."""
        raise NotImplementedError("T213: delete an item")
