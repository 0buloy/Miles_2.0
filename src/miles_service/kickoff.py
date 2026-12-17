"""Kickoff of a new project: the PM's form, and the workspace Miles builds from it (002).

Everything here is deterministic. The model drafts the *why* records and tasks from the
documents; the workspace (channel, members, plan, buckets, dates, folders) comes only from
the PM's form and is built in code, so a document can never add a member or a channel
(Constitution III).

Project channels are **private** by default: only the people on the form see the channel,
its files and its plan. A private channel has its own SharePoint site, which Teams sets up
in the background, so the file steps run as a "finish" stage after the project is Active
and are retried by the `planner-sync` job until they are done (R-17).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Literal

ChannelType = Literal["standard", "private"]
DEFAULT_CHANNEL_TYPE: ChannelType = "private"

PRODUCT_TAGS = (
    "exchange-online", "teams", "sharepoint", "intune", "entra-id", "defender", "purview", "power-bi", "other",
)
STANDARD_PHASES = ("Design", "Build", "Test", "Deploy", "Hypercare")
STANDARD_FOLDERS = ("01 Proposal", "02 Design", "03 Build", "04 Test", "05 Handover")
MAX_CHANNEL_NAME = 50

# Field name -> label, in the order the form and the template show them.
FIELDS: dict[str, str] = {
    "project_name": "Project name",
    "customer_name": "Customer name",
    "start_date": "Start date",
    "go_live_date": "Go-live date",
    "products": "Products in scope",
    "proposal": "Proposal document",
    "bom": "BOM document",
    "deputy": "Deputy PM",
    "members": "Team members",
    "phase_leads": "Phase leads",
    "other_customer_terms": "Other customer names to hide",
    "channel_type": "Channel type",
    "weekly_link_check": "Weekly link check",
    "change_alerts": "Change alerts",
    "notes": "Notes for Miles",
}
REQUIRED = ("project_name", "customer_name", "start_date", "go_live_date", "products", "proposal")


@dataclass(frozen=True)
class KickoffForm:
    project_name: str
    customer_name: str
    start_date: date
    go_live_date: date
    products: tuple[str, ...]
    proposal: str
    bom: str | None = None
    deputy: str | None = None                           # user id from the people picker
    members: tuple[str, ...] = ()
    phase_leads: dict[str, str] = field(default_factory=dict)   # phase -> user id
    other_customer_terms: tuple[str, ...] = ()
    channel_type: ChannelType = DEFAULT_CHANNEL_TYPE
    weekly_link_check: bool = True
    change_alerts: bool = True
    notes: str | None = None

    @property
    def customer_terms(self) -> list[str]:
        """Terms removed from lessons later (007)."""
        return [self.customer_name, *self.other_customer_terms]


def _split(value: str | None) -> list[str]:
    return [v.strip() for v in re.split(r"[,;\n]", value or "") if v.strip()]


def _date(value: str | None) -> date | None:
    try:
        return date.fromisoformat((value or "").strip())
    except ValueError:
        return None


def _bool(value: str | None, default: bool) -> bool:
    if value is None or not str(value).strip():
        return default
    return str(value).strip().lower() in ("true", "yes", "y", "on", "1")


def parse_form(values: dict[str, Any], today: date, default_channel_type: ChannelType = DEFAULT_CHANNEL_TYPE,
               ) -> tuple[KickoffForm | None, dict[str, str]]:
    """Validate the kickoff_form card submit (FR-KO-011). Returns (form, {}) or (None, errors).
    A blank channel type takes the tenant's default (MILES_DEFAULT_CHANNEL_TYPE, private).

    Errors are per field, in plain English, so the card can be shown again with only
    those fields marked.
    """
    v ={k: ("" if values.get(k) is None else str(values.get(k))) for k in FIELDS}
    errors: dict[str, str] = {}
    for name in REQUIRED:
        if not v[name].strip():
            errors[name] = f"{FIELDS[name]} is required."

    name = v["project_name"].strip()
    if name and len(name) > MAX_CHANNEL_NAME:
        errors["project_name"] = f"Use {MAX_CHANNEL_NAME} characters or fewer (it becomes the channel name)."
    if name and not channel_name(name, set()):
        errors["project_name"] = "Use letters or numbers in the project name."

    start, go_live = _date(v["start_date"]), _date(v["go_live_date"])
    if v["start_date"] and start is None:
        errors["start_date"] = "Use a date like 2027-01-11."
    if v["go_live_date"] and go_live is None:
        errors["go_live_date"] = "Use a date like 2027-03-29."
    if start and start < today - timedelta(days=30):
        errors["start_date"] = "The start date is more than 30 days in the past."
    if start and go_live and go_live <= start:
        errors["go_live_date"] = "The go-live date must be after the start date."

    products = tuple(p.lower() for p in _split(v["products"]))
    unknown = [p for p in products if p not in PRODUCT_TAGS]
    if unknown:
        errors["products"] = f"Unknown product: {', '.join(unknown)}. Choose from the list."

    channel_type = (v["channel_type"].strip().lower() or default_channel_type)
    if channel_type not in ("standard", "private"):
        errors["channel_type"] = "Choose Private or Standard."

    leads: dict[str, str] = {}
    for item in _split(v["phase_leads"]):
        phase, _, person = item.partition("=")
        if not person.strip():
            errors["phase_leads"] = "Write each lead as Phase=person, for example Design=mia@contoso.com."
            break
        leads[phase.strip().title()] = person.strip()

    if errors:
        return None, errors
    deputy = v["deputy"].strip() or None
    members = tuple(m for m in _split(v["members"]) if m != deputy)
    return KickoffForm(
        project_name=name,
        customer_name=v["customer_name"].strip(),
        start_date=start,                      # type: ignore[arg-type]  (checked above)
        go_live_date=go_live,                  # type: ignore[arg-type]
        products=products,
        proposal=v["proposal"].strip(),
        bom=v["bom"].strip() or None,
        deputy=deputy,
        members=members,
        phase_leads=leads,
        other_customer_terms=tuple(_split(v["other_customer_terms"])),
        channel_type=channel_type,             # type: ignore[arg-type]
        weekly_link_check=_bool(values.get("weekly_link_check"), True),
        change_alerts=_bool(values.get("change_alerts"), True),
        notes=v["notes"].strip() or None,
    ), {}


_LABEL_TO_FIELD = {label.lower(): name for name, label in FIELDS.items()}


def parse_template(text: str) -> dict[str, str]:
    """Read a filled-in kickoff template pasted in chat ("Label: value" lines) to prefill
    the form (FR-KO-010). Unknown lines are ignored; nothing is applied without the form."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        label, sep, value = line.strip().lstrip("-*• ").partition(":")
        name = _LABEL_TO_FIELD.get(label.strip().lower().rstrip(" *"))
        if sep and name and value.strip():
            values[name] = value.strip()
    return values


def project_slug(name: str, existing: set[str]) -> str:
    """'Project Unicorn' -> 'unicorn'-style id: lowercase, [a-z0-9-], at most 40, unique."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"^project\s+", "", text)
    base = re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:36].strip("-") or "project"
    slug, n = base, 2
    while slug in existing:
        slug, n = f"{base}-{n}", n + 1
    return slug


_CHANNEL_FORBIDDEN = re.compile(r'[~#%&*{}+/\\:<>?|\'"]')


def channel_name(name: str, existing: set[str]) -> str:
    """A valid, unique Teams channel name (FR-KO-012): no ~#%&*{}+/\\:<>?|'" characters, no
    '..', not starting with '_' or '.', not ending with '.', at most 50 characters, unique
    ignoring case ('Unicorn (2)'). Returns '' if nothing usable is left."""
    clean = _CHANNEL_FORBIDDEN.sub(" ", name)
    clean = re.sub(r"\.{2,}", ".", clean)
    clean = re.sub(r"\s+", " ", clean).strip().lstrip("_.").rstrip(".").strip()
    if not re.search(r"[A-Za-z0-9]", clean):
        return ""
    taken = {e.casefold() for e in existing}
    candidate, n = clean[:MAX_CHANNEL_NAME].rstrip(". "), 2
    while candidate.casefold() in taken:
        suffix = f" ({n})"
        candidate, n = clean[: MAX_CHANNEL_NAME - len(suffix)].rstrip(". ") + suffix, n + 1
    return candidate


def intake_address_for(slug: str, intake_mailbox: str) -> str:
    """miles-intake@contoso.com + 'unicorn' -> miles-intake+unicorn@contoso.com (plus addressing, R-17)."""
    local, _, domain = intake_mailbox.partition("@")
    return f"{local}+{slug}@{domain}".lower()


def _friday_on_or_before(day: date) -> date:
    while day.weekday() > 4:
        day -= timedelta(days=1)
    return day


@dataclass(frozen=True)
class Phase:
    name: str
    first_week: int | None = None   # 1-based, from the proposal ("Design: weeks 1–3")
    last_week: int | None = None


@dataclass(frozen=True)
class PhaseDates:
    name: str
    start: date
    due: date


def schedule_phases(start: date, go_live: date, phases: list[Phase]) -> tuple[list[PhaseDates], list[str]]:
    """Initial phase dates (FR-KO-014). Uses the proposal's week numbers when every phase has
    them; otherwise splits the time to go-live evenly. Returns (dates, warnings)."""
    warnings: list[str] = []
    if not phases:
        return [], ["The proposal names no phases, so tasks get no dates."]
    out: list[PhaseDates] = []
    if all(p.first_week and p.last_week for p in phases):
        for p in phases:
            p_start = start + timedelta(weeks=p.first_week - 1)          # type: ignore[operator]
            p_due = _friday_on_or_before(start + timedelta(weeks=p.last_week) - timedelta(days=1))  # type: ignore[operator]
            out.append(PhaseDates(p.name, p_start, max(p_due, p_start)))
        if out[-1].due > go_live:
            warnings.append(f"The proposal's phases end on {out[-1].due.isoformat()}, after the go-live date "
                            f"{go_live.isoformat()}. Check the dates before approving.")
        return out, warnings
    total = (go_live - start).days
    step = total / len(phases)
    for i, p in enumerate(phases):
        p_start = start + timedelta(days=round(i * step))
        p_due = go_live if i == len(phases) - 1 else _friday_on_or_before(start + timedelta(days=round((i + 1) * step) - 1))
        out.append(PhaseDates(p.name, p_start, max(p_due, p_start)))
    warnings.append("The proposal gives no week numbers for its phases, so the time to go-live was split evenly.")
    return out, warnings


StepKind = Literal[
    "add_members", "create_channel", "add_miles_to_channel", "create_plan", "add_planner_tab", "create_buckets",
    "create_records", "create_tasks", "set_roles", "set_intake_address", "set_opt_ins", "set_baseline",
    "post_welcome", "grant_site_access", "create_folders", "file_documents",
]
Stage = Literal["apply", "finish"]


@dataclass(frozen=True)
class WorkspaceStep:
    kind: StepKind
    detail: str
    undo: str | None        # how apply() reverses it if a later step fails; None = SQL rollback or nothing to undo
    stage: Stage = "apply"  # "finish": runs after the project is Active, retried until done, never undone


def workspace_steps(form: KickoffForm, *, channel: str, existing_channel: bool, existing_plan: bool,
                    phases: list[PhaseDates], intake_address: str) -> list[WorkspaceStep]:
    """The ordered steps one Approve runs (FR-KO-013), shown on the review card and replayed
    by approvals.apply(). Steps that already exist (a project that has a channel and plan
    but no baseline) are skipped.

    People are added to the delivery team first, because a private channel's members must
    already be team members. File steps are the "finish" stage (FR-KO-018)."""
    private = form.channel_type == "private"
    named = len(form.members) + (1 if form.deputy else 0)
    steps: list[WorkspaceStep] = []
    if not existing_channel:
        who = f"you and {named} people named on the form" if named else "you"
        steps.append(WorkspaceStep("add_members", f"Add {who} to the delivery team (people already in it are skipped)",
                                   "remove the people Miles added"))
        if private:
            owners = "you and the deputy as owners" if form.deputy else "you as owner"
            others = f", {len(form.members)} members" if form.members else ""
            steps.append(WorkspaceStep("create_channel", f"Private channel '{channel}': {owners}{others}",
                                       "delete the channel"))
            steps.append(WorkspaceStep("add_miles_to_channel", f"Add Miles to '{channel}' so it can post there and "
                                       "answer @Miles", "removed with the channel"))
        else:
            steps.append(WorkspaceStep("create_channel", f"Standard channel '{channel}' in the delivery team",
                                       "delete the channel"))
    elif named:
        steps.append(WorkspaceStep("add_members", f"Add {named} people named on the form to the team"
                                   + (" and the channel" if private else ""), "remove the people Miles added"))
    if not existing_plan:
        steps.append(WorkspaceStep("create_plan", f"Planner plan '{channel}'" + (
            ", shared only with the channel's people" if private else " for the delivery team"), "delete the plan"))
        steps.append(WorkspaceStep("add_planner_tab", f"Add the plan to '{channel}' as a tab", "removed with the channel"))
    if phases:
        steps.append(WorkspaceStep("create_buckets", "Buckets: " + ", ".join(p.name for p in phases), "removed with the plan"))
    steps += [
        WorkspaceStep("create_records", "Requirements, prerequisites, milestones, risks and links", None),
        WorkspaceStep("create_tasks", "Planner tasks with Why notes, first dates"
                      + (" and phase leads" if form.phase_leads else ""), "delete the tasks Miles created"),
        WorkspaceStep("set_roles", "You as PM" + (", the deputy" if form.deputy else "")
                      + (f", {len(form.members)} members" if form.members else ""), None),
        WorkspaceStep("set_intake_address", f"Project email address {intake_address}", None),
        WorkspaceStep("set_opt_ins", "Weekly link check " + ("on" if form.weekly_link_check else "off")
                      + ", change alerts " + ("on" if form.change_alerts else "off"), None),
        WorkspaceStep("set_baseline", "Mark this kickoff as the project baseline", None),
        WorkspaceStep("post_welcome", f"Post a welcome summary in '{channel}'", None),
    ]
    if private:
        steps.append(WorkspaceStep("grant_site_access", f"Give Miles access to the files of '{channel}' "
                                   "(a private channel has its own files site)", None, "finish"))
    docs = "the proposal" + (" and BOM" if form.bom else "")
    steps += [
        WorkspaceStep("create_folders", "Folders: " + ", ".join(STANDARD_FOLDERS), None, "finish"),
        WorkspaceStep("file_documents", f"Copy {docs} to 01 Proposal"
                      + (" and remove them from the shared Kickoff folder" if private else ""), None, "finish"),
    ]
    return steps


def undo_order(done: list[WorkspaceStep]) -> list[WorkspaceStep]:
    """What to reverse, newest first, when an apply-stage step fails (FR-KO-015).
    Finish-stage steps are never undone: they are retried."""
    return [s for s in reversed(done)
            if s.stage == "apply" and s.undo and not s.undo.startswith("removed with")]


def finish_steps(steps: list[WorkspaceStep]) -> list[WorkspaceStep]:
    """The steps the planner-sync job retries after the project is Active (FR-KO-018)."""
    return [s for s in steps if s.stage == "finish"]


FINISH_GIVE_UP_HOURS = 24


def finish_status(started_hours_ago: float, done: set[str], steps: list[WorkspaceStep]) -> str:
    """'done', 'retry' or 'ask_pm' for a project's finishing steps (FR-KO-018). After a day
    Miles stops retrying and tells the PM which steps are left and why."""
    left = [s.kind for s in finish_steps(steps) if s.kind not in done]
    if not left:
        return "done"
    return "ask_pm" if started_hours_ago >= FINISH_GIVE_UP_HOURS else "retry"
