"""Settings from environment / App Service settings only (FR-PLT-017).

Nothing environment-specific is hard-coded anywhere else. Missing required
settings fail at start-up, not in the middle of a demo.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


class ConfigError(RuntimeError):
    pass


def _req(env: dict[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"Missing required setting {name}")
    return value


@dataclass(frozen=True)
class ReadinessSettings:
    red_risk_score: int = 15
    amber_risk_score: int = 8
    soon_working_days: int = 10
    headsup_working_days: int = 5


@dataclass(frozen=True)
class AlertSettings:
    """Planner change alerts (008)."""
    start_hour: int = 8                   # PM's local working hours, Monday–Friday
    end_hour: int = 18
    alert_buckets: frozenset[str] = frozenset({"Blocked"})
    recent_days: int = 7                  # how far back check_readiness shows recent changes
    max_items: int = 10
    mute_days: int = 7
    history_days: int = 90                # planner_change retention


@dataclass(frozen=True)
class Settings:
    tenant_id: str
    foundry_project_endpoint: str
    agent_name: str
    sql_server: str
    sql_database: str
    search_endpoint: str
    intake_mailbox: str
    job_caller_object_id: str            # the scheduler Logic Apps' managed identity
    job_audience: str = ""              # audience of the scheduler's token (api://<bot app id>)
    delivery_team_id: str = ""          # the Team where Miles creates one channel per project (002)
    pm_group_id: str = ""               # Entra group whose members may start projects (002)
    default_channel_type: str = "private"  # kickoff form default; "standard" if private channels are not set up (R-17)
    site_grant_url: str = ""            # site-grant workflow for private channel sites (002, FR-KO-020)
    site_grant_caller_client_id: str = ""  # managed identity the service uses to call it
    appinsights_connection_string: str | None = None
    proposal_ttl_hours: int = 72
    match_confident_score: float = 0.75
    max_tool_rounds: int = 8
    readiness: ReadinessSettings = field(default_factory=ReadinessSettings)
    alerts: AlertSettings = field(default_factory=AlertSettings)
    contracts_dir: Path = REPO_ROOT / "specs" / "000-platform" / "contracts"

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Settings":
        env = dict(os.environ if env is None else env)
        return cls(
            tenant_id=_req(env, "MILES_TENANT_ID"),
            foundry_project_endpoint=_req(env, "FOUNDRY_PROJECT_ENDPOINT"),
            agent_name=env.get("FOUNDRY_AGENT_NAME", "miles"),
            sql_server=_req(env, "MILES_SQL_SERVER"),
            sql_database=_req(env, "MILES_SQL_DATABASE"),
            search_endpoint=_req(env, "MILES_SEARCH_ENDPOINT"),
            intake_mailbox=_req(env, "MILES_INTAKE_MAILBOX"),
            job_caller_object_id=_req(env, "MILES_JOB_CALLER_OBJECT_ID"),
            job_audience=env.get("MILES_JOB_AUDIENCE", ""),
            delivery_team_id=env.get("MILES_DELIVERY_TEAM_ID", ""),
            pm_group_id=env.get("MILES_PM_GROUP_ID", ""),
            default_channel_type=env.get("MILES_DEFAULT_CHANNEL_TYPE", "private"),
            site_grant_url=env.get("MILES_SITE_GRANT_URL", ""),
            site_grant_caller_client_id=env.get("MILES_SITE_GRANT_CALLER_CLIENT_ID", ""),
            appinsights_connection_string=env.get("APPLICATIONINSIGHTS_CONNECTION_STRING") or None,
            proposal_ttl_hours=int(env.get("MILES_PROPOSAL_TTL_HOURS", "72")),
            match_confident_score=float(env.get("MATCH_CONFIDENT_SCORE", "0.75")),
            max_tool_rounds=int(env.get("MILES_MAX_TOOL_ROUNDS", "8")),
            readiness=ReadinessSettings(
                red_risk_score=int(env.get("READINESS_RED_RISK_SCORE", "15")),
                amber_risk_score=int(env.get("READINESS_AMBER_RISK_SCORE", "8")),
                soon_working_days=int(env.get("READINESS_SOON_WORKING_DAYS", "10")),
                headsup_working_days=int(env.get("READINESS_HEADSUP_WORKING_DAYS", "5")),
            ),
            alerts=AlertSettings(
                start_hour=int(env.get("ALERTS_START_HOUR", "8")),
                end_hour=int(env.get("ALERTS_END_HOUR", "18")),
                alert_buckets=frozenset(
                    b.strip() for b in env.get("ALERTS_BUCKETS", "Blocked").split(",") if b.strip()
                ),
                recent_days=int(env.get("ALERTS_RECENT_DAYS", "7")),
                max_items=int(env.get("ALERTS_MAX_ITEMS", "10")),
                mute_days=int(env.get("ALERTS_MUTE_DAYS", "7")),
                history_days=int(env.get("ALERTS_HISTORY_DAYS", "90")),
            ),
        )
