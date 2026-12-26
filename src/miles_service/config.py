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


def _shield_mode(value: str) -> str:
    mode = value.strip().lower()
    if mode not in {"withhold", "flag", "off"}:
        raise ConfigError(f"MILES_SHIELD_MODE must be flag, withhold or off, not {value!r}")
    return mode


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
    # Two tenants (R-24): Microsoft 365 (Teams, Planner, Exchange, SharePoint, the users) and
    # Azure (resources, managed identities, Miles's app registrations). They may be the same.
    m365_tenant_id: str                  # Teams caller check, Graph token authority
    foundry_project_endpoint: str
    agent_name: str
    sql_server: str
    sql_database: str
    search_endpoint: str
    intake_mailbox: str
    job_caller_object_id: str            # the scheduler Logic Apps' managed identity
    azure_tenant_id: str = ""           # Azure tenant: issuer of the scheduler's managed-identity token
    job_audience: str = ""              # audience of the scheduler's token (api://<bot app id>)
    pm_group_id: str = ""               # Entra group whose members may start projects (002)
    allow_private_channels: bool = False   # offer a private project channel on the kickoff form (002, R-17)
    project_channel_name: str = "Delivery"  # the channel Miles creates in each project's team
    team_alias_prefix: str = "proj-"       # each project team's mail alias is <prefix><project id>
    site_grant_url: str = ""            # site-grant service: Miles write on each new project team's site (002, FR-KO-020)
    site_grant_audience: str = ""       # its token audience (api://<site-grant app id>)
    site_grant_caller_client_id: str = ""  # managed identity the service uses to call it
    appinsights_connection_string: str | None = None
    agent_version: str = ""             # pin a published version; empty = latest (R-07)
    fast_agent_name: str = ""           # optional second agent on the cheaper model, for job turns (R-04)
    foundry_account_endpoint: str = ""  # https://<account>.cognitiveservices.azure.com, for Prompt Shields
    shield_mode: str = "flag"           # flag | withhold | off (FR-PLT-018, R-19)
    bot_app_id: str = ""                # the bot's app registration; Graph application permissions
    bot_identity_client_id: str = ""    # managed identity trusted by the app's federated credential (R-18)
    state_storage_url: str = ""         # Blob endpoint for the Agents SDK state (FR-PLT-021); empty = memory (local)
    proposal_ttl_hours: int = 72
    match_confident_score: float = 0.75
    max_tool_rounds: int = 8
    readiness: ReadinessSettings = field(default_factory=ReadinessSettings)
    alerts: AlertSettings = field(default_factory=AlertSettings)
    contracts_dir: Path = REPO_ROOT / "specs" / "000-platform" / "contracts"

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Settings":
        env = dict(os.environ if env is None else env)
        m365_tenant_id = _req(env, "MILES_M365_TENANT_ID")
        return cls(
            m365_tenant_id=m365_tenant_id,
            # One-tenant deployments may leave it empty: then Azure is the Microsoft 365 tenant.
            azure_tenant_id=env.get("MILES_AZURE_TENANT_ID", "").strip() or m365_tenant_id,
            foundry_project_endpoint=_req(env, "FOUNDRY_PROJECT_ENDPOINT"),
            agent_name=env.get("FOUNDRY_AGENT_NAME", "miles"),
            sql_server=_req(env, "MILES_SQL_SERVER"),
            sql_database=_req(env, "MILES_SQL_DATABASE"),
            search_endpoint=_req(env, "MILES_SEARCH_ENDPOINT"),
            intake_mailbox=_req(env, "MILES_INTAKE_MAILBOX"),
            job_caller_object_id=_req(env, "MILES_JOB_CALLER_OBJECT_ID"),
            job_audience=env.get("MILES_JOB_AUDIENCE", ""),
            pm_group_id=env.get("MILES_PM_GROUP_ID", ""),
            allow_private_channels=env.get("MILES_ALLOW_PRIVATE_CHANNELS", "false").strip().lower() == "true",
            project_channel_name=env.get("MILES_PROJECT_CHANNEL_NAME", "Delivery"),
            team_alias_prefix=env.get("MILES_TEAM_ALIAS_PREFIX", "proj-"),
            site_grant_url=env.get("MILES_SITE_GRANT_URL", ""),
            site_grant_audience=env.get("MILES_SITE_GRANT_AUDIENCE", ""),
            site_grant_caller_client_id=env.get("MILES_SITE_GRANT_CALLER_CLIENT_ID", ""),
            appinsights_connection_string=env.get("APPLICATIONINSIGHTS_CONNECTION_STRING") or None,
            agent_version=env.get("FOUNDRY_AGENT_VERSION", ""),
            fast_agent_name=env.get("FOUNDRY_FAST_AGENT_NAME", ""),
            foundry_account_endpoint=env.get("FOUNDRY_ACCOUNT_ENDPOINT", ""),
            shield_mode=_shield_mode(env.get("MILES_SHIELD_MODE", "flag")),
            bot_app_id=env.get("MILES_BOT_APP_ID", ""),
            bot_identity_client_id=env.get("MILES_BOT_IDENTITY_CLIENT_ID", ""),
            state_storage_url=env.get("MILES_STATE_STORAGE_URL", ""),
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
