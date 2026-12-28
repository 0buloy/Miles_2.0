"""Microsoft Graph calls that build a project's workspace at kickoff (002, T213).

Called only from approvals.apply() for an approved Kickoff, step by step, in the order of
kickoff.workspace_steps(), and from the planner-sync job for the "finish" steps. Every
method returns the ID of what it created so apply() can record it and undo it if a later
step fails (FR-KO-015).

Every project gets its own team. Miles creates the team's Microsoft 365 group itself (with
`Group.Create`, listing its own service principal as an owner), so it can later delete only
the groups it owns, and turns the group into a team. The plan belongs to that group, so it
is visible only to the project's people, and deleting the team removes everything Miles
created. The new team's files site needs a grant before Miles can write to it: the
site-grant service does that (FR-KO-020). Points marked [VERIFY] are day-1 checks (R-17).
"""

from __future__ import annotations

from datetime import date

from .planner import PlanGuard


class WorkspaceClient:
    """Graph calls over `graph.HttpGraph` with the app identity. Task T213.

    Planner calls pass the same PlanGuard as planner.py (FR-PLT-022): a plan Miles creates
    here is adopted into the scope; a reused plan must already be the project's plan in SQL.
    """

    def __init__(self, plan_guard: PlanGuard):
        self.plan_guard = plan_guard

    # ---------- Team ----------

    async def alias_taken(self, alias: str) -> bool:
        """GET /groups?$filter=mailNickname eq '<alias>' (also checks deleted groups, which keep
        their alias for 30 days)."""
        raise NotImplementedError("T213: check the team alias")

    async def create_team(self, display_name: str, alias: str, description: str, owner_oids: list[str],
                          member_oids: list[str]) -> str:
        """1. POST /groups: Microsoft 365 group, visibility Private, the alias, the PM and deputy
        and Miles's service principal as owners, the members (Group.Create; Miles can then
        manage and delete only groups it owns [VERIFY]).
        2. POST /teams with group@odata.bind and the standard template (Team.Create); poll the
        returned teamsAsyncOperation until it succeeds (usually under a minute).
        Returns the group ID, which is also the team ID."""
        raise NotImplementedError("T213: create the project team")

    async def delete_team(self, group_id: str) -> None:
        """Rollback: DELETE /groups/{id}, for a group Miles owns. The channels, plan, tasks and
        files go with it. The group stays in the recycle bin for 30 days with its alias."""
        raise NotImplementedError("T213: delete the project team (rollback)")

    async def install_miles(self, team_id: str, teams_app_id: str, rsc_permissions: list[str]) -> None:
        """POST /teams/{id}/installedApps with the Miles app and consentedPermissionSet for its RSC
        permission, so @Miles and decision capture work in the team [VERIFY]."""
        raise NotImplementedError("T213: install Miles in the team")

    # ---------- Channel ----------

    async def create_channel(self, team_id: str, name: str, description: str, channel_type: str,
                             owner_oids: list[str], member_oids: list[str]) -> str:
        """POST /teams/{id}/channels. Standard (default): no members needed, the whole project team
        sees it. Private (opt-in): membershipType 'private' with the PM (and deputy) as owners
        and the members in the same request; they must already be team members."""
        raise NotImplementedError("T213: create the project channel")

    async def add_app_to_channel(self, team_id: str, channel_id: str, teams_app_id: str) -> None:
        """Private channel only: make Miles available in it (Teams 'apps in private channels';
        R-17 [VERIFY]). If the tenant does not allow it, apply() records the fallback: posts go
        to the PM's personal chat."""
        raise NotImplementedError("T213: add Miles to the private channel")

    # ---------- Plan ----------

    async def create_plan(self, group_id: str, title: str) -> str:
        """POST /planner/plans with the project team's group as container; the new plan ID is
        passed to plan_guard.adopt_created_plan()."""
        raise NotImplementedError("T213: create plan")

    async def delete_plan(self, plan_id: str) -> None:
        self.plan_guard.plan(plan_id, "delete_plan")
        raise NotImplementedError("T213: delete plan (rollback for a reused team)")

    async def add_planner_tab(self, team_id: str, channel_id: str, plan_id: str, title: str) -> str:
        """Planner tab in the project channel; in a private channel, if Teams has no Planner tab
        there, a website tab that opens the plan (R-17)."""
        self.plan_guard.plan(plan_id, "add_tab")
        raise NotImplementedError("T213: add Planner tab")

    async def create_bucket(self, plan_id: str, name: str, order_hint: str) -> str:
        self.plan_guard.plan(plan_id, "create_bucket")
        raise NotImplementedError("T213: create bucket")

    async def create_dated_task(self, plan_id: str, bucket_id: str, title: str, start: date | None,
                                due: date | None, assignee_oid: str | None, why_note: str) -> str:
        """Kickoff only: the one time Miles sets dates and an assignee (Constitution I, 1.3.0)."""
        self.plan_guard.plan(plan_id, "create_task")
        raise NotImplementedError("T213: create task with first dates")

    async def delete_task(self, plan_id: str, task_id: str, etag: str) -> None:
        """Rollback for a reused plan: only tasks this kickoff created in that plan."""
        self.plan_guard.plan(plan_id, "delete_task")
        self.plan_guard.read_task(task_id)
        raise NotImplementedError("T213: delete a task Miles created (rollback for a reused plan)")

    # ---------- Files (finish stage) ----------

    async def request_site_grant(self, team_id: str, channel_id: str | None = None) -> None:
        """Ask the site-grant service to give Miles write on the new team's site (and on a
        private channel's own site): POST settings.site_grant_url with a token for
        settings.site_grant_audience from the site-grant caller identity. It takes only these
        IDs, checks Miles owns the team and that it is less than 2 days old, finds the sites
        itself and grants only Miles (site_grant.py, FR-KO-020). 409, 502 or 503 means try
        again later (planner-sync retries for 24 hours; a 502 says the site-grant app's consent
        is missing). Miles never holds Sites.FullControl.All."""
        raise NotImplementedError("T213: request the site grant")

    async def channel_files_folder(self, team_id: str, channel_id: str) -> tuple[str, str] | None:
        """GET /teams/{id}/channels/{id}/filesFolder -> (drive_id, folder_item_id), or None while
        Teams is still setting up the site (404) or Miles has no access yet."""
        raise NotImplementedError("T213: find the channel's files folder")

    async def create_folder(self, drive_id: str, parent_item_id: str, name: str) -> str:
        raise NotImplementedError("T213: create folder")

    async def upload_file(self, drive_id: str, folder_item_id: str, file_name: str, content: bytes) -> str:
        """PUT …/{folder}:/{name}:/content (or an upload session over 4 MB): file a document the
        PM sent in chat, from kickoff_document, then delete the staged copy (FR-KO-021)."""
        raise NotImplementedError("T213: file the proposal / BOM")
