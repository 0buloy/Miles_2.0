-- Miles project memory: Azure SQL (T-SQL).
-- Spec: specs/000-platform/data-model.md
-- Constitution I: no table stores Planner task status, due dates or assignees.

-- ---------------------------------------------------------------------------
-- Projects and roles
-- ---------------------------------------------------------------------------

CREATE TABLE project (
    project_id NVARCHAR(40) NOT NULL,          -- slug, e.g. 'phoenix'
    name NVARCHAR(200) NOT NULL,
    m365_group_id UNIQUEIDENTIFIER NULL,       -- the project's own team (its group ID = team ID), 002
    team_name NVARCHAR(50) NULL,
    team_alias NVARCHAR(64) NULL,              -- the group's mail nickname, e.g. proj-unicorn
    channel_id NVARCHAR(200) NULL,             -- the project channel in that team (002)
    channel_name NVARCHAR(50) NULL,            -- e.g. Delivery
    channel_type NVARCHAR(10) NULL,            -- standard (default) | private (opt-in)
    posts_to NVARCHAR(10) NULL,                -- channel | personal (Miles not allowed in a private channel, R-17)
    planner_plan_id NVARCHAR(100) NULL,        -- one plan per project, owned by the team's group
    team_site_id NVARCHAR(200) NULL,           -- the team's SharePoint site (granted to Miles at the finish stage)
    channel_site_id NVARCHAR(200) NULL,        -- private channel only: its own SharePoint site
    folder_path NVARCHAR(400) NULL,            -- the project channel's files folder
    intake_address NVARCHAR(320) NULL,         -- e.g. miles-intake+unicorn@contoso.com
    product_tags NVARCHAR(400) NULL,           -- comma list, used to find lessons
    customer_terms NVARCHAR(MAX) NULL,         -- JSON array of terms to redact
    status NVARCHAR(20) NOT NULL CONSTRAINT df_project_status DEFAULT 'Draft',
    baseline_cr_id INT NULL,                   -- the applied Kickoff proposal
    baseline_at DATETIME2 NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_project_created DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_project PRIMARY KEY (project_id),
    -- Draft: the kickoff form was sent, nothing created yet. Active: kickoff applied.
    CONSTRAINT ck_project_status CHECK (status IN ('Draft', 'Active', 'Closed')),
    CONSTRAINT ck_project_channel_type CHECK (channel_type IS NULL OR channel_type IN ('standard', 'private')),
    CONSTRAINT ck_project_posts_to CHECK (posts_to IS NULL OR posts_to IN ('channel', 'personal'))
);

CREATE UNIQUE INDEX ux_project_intake
    ON project (intake_address)
    WHERE intake_address IS NOT NULL;

-- Team -> project mapping (FR-PLT-003): one project per team, one project channel per team.
CREATE UNIQUE INDEX ux_project_group
    ON project (m365_group_id)
    WHERE m365_group_id IS NOT NULL;

CREATE UNIQUE INDEX ux_project_channel
    ON project (channel_id)
    WHERE channel_id IS NOT NULL;

-- Documents the PM sent Miles in personal chat for a kickoff (002, FR-KO-021). Staged here
-- until they are filed in the new team's channel, then deleted; deleted with an expired draft.
CREATE TABLE kickoff_document (
    document_id INT IDENTITY (1, 1) NOT NULL,
    pm_oid UNIQUEIDENTIFIER NOT NULL,          -- who sent it; only their kickoff can use it
    project_id NVARCHAR(40) NULL,              -- set when a kickoff form names it
    file_name NVARCHAR(255) NOT NULL,
    content VARBINARY(MAX) NOT NULL,           -- at most 25 MB
    sha256 CHAR(64) NOT NULL,
    received_at DATETIME2 NOT NULL CONSTRAINT df_kickoff_document_received DEFAULT SYSUTCDATETIME(),
    screening NVARCHAR(12) NULL,               -- Prompt Shields verdict when staged (FR-PLT-018)
    CONSTRAINT pk_kickoff_document PRIMARY KEY (document_id),
    CONSTRAINT fk_kickoff_document_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT ck_kickoff_document_size CHECK (DATALENGTH(content) <= 26214400),
    CONSTRAINT ck_kickoff_document_screening CHECK (screening IN ('clean', 'flagged', 'unavailable'))
);

CREATE INDEX ix_kickoff_document_pm
    ON kickoff_document (pm_oid, received_at);

-- Kickoff finish stage (002, FR-KO-018): file steps that run after the project is Active
-- and are retried by planner-sync. One row per kicked-off project.
CREATE TABLE kickoff_finish (
    project_id NVARCHAR(40) NOT NULL,
    cr_id INT NOT NULL,                        -- the applied Kickoff proposal
    steps_left NVARCHAR(200) NOT NULL,         -- JSON array, e.g. ["grant_site_access","create_folders"]
    status NVARCHAR(12) NOT NULL CONSTRAINT df_kickoff_finish_status DEFAULT 'Open',
    started_at DATETIME2 NOT NULL CONSTRAINT df_kickoff_finish_started DEFAULT SYSUTCDATETIME(),
    last_try_at DATETIME2 NULL,
    tries INT NOT NULL CONSTRAINT df_kickoff_finish_tries DEFAULT 0,
    last_error NVARCHAR(400) NULL,
    CONSTRAINT pk_kickoff_finish PRIMARY KEY (project_id),
    CONSTRAINT fk_kickoff_finish_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    -- Open: retrying. Done: files ready. HandedToPM: stopped after 24 hours, PM told.
    CONSTRAINT ck_kickoff_finish_status CHECK (status IN ('Open', 'Done', 'HandedToPM'))
);

CREATE TABLE project_role (
    project_id NVARCHAR(40) NOT NULL,
    user_oid UNIQUEIDENTIFIER NOT NULL,        -- Entra object ID
    display_name NVARCHAR(200) NOT NULL,
    role NVARCHAR(20) NOT NULL,
    CONSTRAINT pk_project_role PRIMARY KEY (project_id, user_oid),
    CONSTRAINT fk_project_role_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT ck_project_role_role CHECK (role IN ('PM', 'DeputyPM', 'Member'))
);

-- ---------------------------------------------------------------------------
-- Evidence: the source behind every citation (Constitution V)
-- ---------------------------------------------------------------------------

CREATE TABLE evidence (
    evidence_id INT IDENTITY (1, 1) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    code NVARCHAR(20) NOT NULL,                -- EV-0001
    kind NVARCHAR(20) NOT NULL,
    title NVARCHAR(300) NOT NULL,
    uri NVARCHAR(2000) NULL,
    excerpt NVARCHAR(2000) NULL,
    external_id NVARCHAR(400) NULL,            -- message or file ID, for de-duplication
    author_hint NVARCHAR(200) NULL,            -- display text only, never an identity
    captured_at DATETIME2 NOT NULL CONSTRAINT df_evidence_captured DEFAULT SYSUTCDATETIME(),
    screening NVARCHAR(12) NULL,               -- Prompt Shields verdict when stored (FR-PLT-018)
    screened_at DATETIME2 NULL,
    CONSTRAINT pk_evidence PRIMARY KEY (evidence_id),
    CONSTRAINT fk_evidence_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT uq_evidence_code UNIQUE (project_id, code),
    CONSTRAINT ck_evidence_kind CHECK (
        kind IN ('Document', 'Email', 'ChatMessage', 'ChannelMessage', 'PlannerTask', 'Manual')
    ),
    CONSTRAINT ck_evidence_screening CHECK (screening IN ('clean', 'flagged', 'unavailable'))
);

CREATE UNIQUE INDEX ux_evidence_external
    ON evidence (project_id, kind, external_id)
    WHERE external_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- The "why" records. Each has a project-scoped code and a row version
-- (used to detect stale proposals, FR-PLT-008).
-- ---------------------------------------------------------------------------

CREATE TABLE requirement (
    requirement_id INT IDENTITY (1, 1) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    code NVARCHAR(20) NOT NULL,                -- REQ-004
    title NVARCHAR(300) NOT NULL,
    description NVARCHAR(MAX) NULL,
    status NVARCHAR(20) NOT NULL CONSTRAINT df_requirement_status DEFAULT 'Active',
    created_by_cr_id INT NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_requirement_created DEFAULT SYSUTCDATETIME(),
    row_ver ROWVERSION,
    CONSTRAINT pk_requirement PRIMARY KEY (requirement_id),
    CONSTRAINT fk_requirement_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT uq_requirement_code UNIQUE (project_id, code),
    CONSTRAINT ck_requirement_status CHECK (status IN ('Active', 'Changed', 'Removed', 'Superseded'))
);

CREATE TABLE prerequisite (
    prerequisite_id INT IDENTITY (1, 1) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    code NVARCHAR(20) NOT NULL,                -- PRE-007
    title NVARCHAR(300) NOT NULL,
    description NVARCHAR(MAX) NULL,
    done_criteria NVARCHAR(1000) NULL,
    owner_side NVARCHAR(20) NOT NULL CONSTRAINT df_prerequisite_owner DEFAULT 'Us',
    -- No status column: a prerequisite is met when its satisfying Planner tasks are complete.
    waived BIT NOT NULL CONSTRAINT df_prerequisite_waived DEFAULT 0,
    created_by_cr_id INT NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_prerequisite_created DEFAULT SYSUTCDATETIME(),
    row_ver ROWVERSION,
    CONSTRAINT pk_prerequisite PRIMARY KEY (prerequisite_id),
    CONSTRAINT fk_prerequisite_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT uq_prerequisite_code UNIQUE (project_id, code),
    CONSTRAINT ck_prerequisite_owner CHECK (owner_side IN ('Us', 'Customer', 'ThirdParty'))
);

CREATE TABLE decision (
    decision_id INT IDENTITY (1, 1) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    code NVARCHAR(20) NOT NULL,                -- DEC-003
    title NVARCHAR(300) NOT NULL,
    statement NVARCHAR(MAX) NOT NULL,
    rationale NVARCHAR(MAX) NULL,
    decided_by_text NVARCHAR(300) NULL,
    decided_at DATETIME2 NULL,
    status NVARCHAR(20) NOT NULL CONSTRAINT df_decision_status DEFAULT 'Active',
    created_by_cr_id INT NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_decision_created DEFAULT SYSUTCDATETIME(),
    row_ver ROWVERSION,
    CONSTRAINT pk_decision PRIMARY KEY (decision_id),
    CONSTRAINT fk_decision_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT uq_decision_code UNIQUE (project_id, code),
    CONSTRAINT ck_decision_status CHECK (status IN ('Active', 'Superseded', 'Reversed'))
);

CREATE TABLE risk (
    risk_id INT IDENTITY (1, 1) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    code NVARCHAR(20) NOT NULL,                -- RSK-002
    title NVARCHAR(300) NOT NULL,
    description NVARCHAR(MAX) NULL,
    likelihood TINYINT NOT NULL,
    impact TINYINT NOT NULL,
    score AS (CAST(likelihood AS INT) * CAST(impact AS INT)) PERSISTED,
    mitigation NVARCHAR(MAX) NULL,
    status NVARCHAR(20) NOT NULL CONSTRAINT df_risk_status DEFAULT 'Open',
    created_by_cr_id INT NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_risk_created DEFAULT SYSUTCDATETIME(),
    row_ver ROWVERSION,
    CONSTRAINT pk_risk PRIMARY KEY (risk_id),
    CONSTRAINT fk_risk_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT uq_risk_code UNIQUE (project_id, code),
    CONSTRAINT ck_risk_likelihood CHECK (likelihood BETWEEN 1 AND 5),
    CONSTRAINT ck_risk_impact CHECK (impact BETWEEN 1 AND 5),
    CONSTRAINT ck_risk_status CHECK (status IN ('Open', 'Closed', 'Occurred'))
);

CREATE TABLE milestone (
    milestone_id INT IDENTITY (1, 1) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    code NVARCHAR(20) NOT NULL,                -- MS-03
    name NVARCHAR(200) NOT NULL,               -- e.g. 'UAT start'
    planner_task_id NVARCHAR(100) NULL,        -- the Planner task that carries the date
    created_by_cr_id INT NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_milestone_created DEFAULT SYSUTCDATETIME(),
    row_ver ROWVERSION,
    CONSTRAINT pk_milestone PRIMARY KEY (milestone_id),
    CONSTRAINT fk_milestone_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT uq_milestone_code UNIQUE (project_id, code)
);

-- Planner owns the task. Miles keeps the ID, a title cache for display, and sync flags.
CREATE TABLE task (
    task_id INT IDENTITY (1, 1) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    code NVARCHAR(20) NOT NULL,                -- TSK-012
    planner_task_id NVARCHAR(100) NOT NULL,
    title_cache NVARCHAR(300) NOT NULL,
    why_note_written BIT NOT NULL CONSTRAINT df_task_why DEFAULT 0,
    deleted_in_planner BIT NOT NULL CONSTRAINT df_task_deleted DEFAULT 0,
    first_seen_at DATETIME2 NOT NULL CONSTRAINT df_task_seen DEFAULT SYSUTCDATETIME(),
    last_synced_at DATETIME2 NULL,
    created_by_cr_id INT NULL,                 -- NULL = created directly in Planner
    row_ver ROWVERSION,
    CONSTRAINT pk_task PRIMARY KEY (task_id),
    CONSTRAINT fk_task_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT uq_task_code UNIQUE (project_id, code),
    CONSTRAINT uq_task_planner UNIQUE (planner_task_id)
);

-- Change detection for LINKED tasks only (008, Constitution I as amended in 1.2.0).
-- What the sync saw last time, so the next sync can tell what changed. Never read as
-- the current state: answers read Planner live.
CREATE TABLE task_watch (
    task_id INT NOT NULL,
    etag NVARCHAR(100) NOT NULL,
    plan_id NVARCHAR(100) NOT NULL,
    bucket_name NVARCHAR(200) NULL,
    due_date DATE NULL,
    percent_complete TINYINT NOT NULL,
    assignee_count TINYINT NOT NULL,
    seen_at DATETIME2 NOT NULL CONSTRAINT df_watch_seen DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_task_watch PRIMARY KEY (task_id),
    CONSTRAINT fk_watch_task FOREIGN KEY (task_id) REFERENCES task (task_id) ON DELETE CASCADE,
    CONSTRAINT ck_watch_percent CHECK (percent_complete BETWEEN 0 AND 100)
);

-- Detected Planner changes on linked tasks: the history behind alerts and
-- "what changed in Planner". Kept for ALERTS_HISTORY_DAYS (default 90), then deleted.
CREATE TABLE planner_change (
    change_id BIGINT IDENTITY (1, 1) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    task_id INT NOT NULL,
    kind NVARCHAR(20) NOT NULL,
    old_value NVARCHAR(200) NULL,
    new_value NVARCHAR(200) NULL,
    event_key NVARCHAR(500) NOT NULL,          -- change_watch.ChangeEvent.key
    level NVARCHAR(10) NOT NULL,               -- attention | info
    milestone_codes NVARCHAR(400) NULL,        -- milestones whose status this change moved
    detected_at DATETIME2 NOT NULL CONSTRAINT df_change_detected DEFAULT SYSUTCDATETIME(),
    alerted_at DATETIME2 NULL,                 -- set when shown on an alert card
    CONSTRAINT pk_planner_change PRIMARY KEY (change_id),
    CONSTRAINT fk_change_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT fk_change_task FOREIGN KEY (task_id) REFERENCES task (task_id),
    CONSTRAINT ck_change_kind CHECK (
        kind IN ('DueMoved', 'Completed', 'Reopened', 'BucketMoved', 'PlanMoved', 'Unassigned', 'Deleted')
    ),
    CONSTRAINT ck_change_level CHECK (level IN ('attention', 'info'))
);

CREATE INDEX ix_change_project_time ON planner_change (project_id, detected_at);
CREATE INDEX ix_change_key ON planner_change (project_id, event_key);

-- Lessons are shared across projects once the source project's PM approves them (007).
CREATE TABLE lesson (
    lesson_id INT IDENTITY (1, 1) NOT NULL,
    code NVARCHAR(20) NOT NULL,                -- LES-0007 (global)
    source_project_id NVARCHAR(40) NULL,       -- NULL for the prepared starter set
    title NVARCHAR(300) NOT NULL,
    context NVARCHAR(MAX) NULL,
    what_happened NVARCHAR(MAX) NOT NULL,
    recommendation NVARCHAR(MAX) NOT NULL,
    product_tag NVARCHAR(100) NOT NULL,
    phase_tag NVARCHAR(20) NOT NULL,
    issue_type_tag NVARCHAR(30) NOT NULL,
    status NVARCHAR(20) NOT NULL CONSTRAINT df_lesson_status DEFAULT 'Draft',
    redacted BIT NOT NULL CONSTRAINT df_lesson_redacted DEFAULT 0,
    approved_by_oid UNIQUEIDENTIFIER NULL,
    approved_at DATETIME2 NULL,
    created_by_cr_id INT NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_lesson_created DEFAULT SYSUTCDATETIME(),
    row_ver ROWVERSION,
    CONSTRAINT pk_lesson PRIMARY KEY (lesson_id),
    CONSTRAINT uq_lesson_code UNIQUE (code),
    CONSTRAINT fk_lesson_project FOREIGN KEY (source_project_id) REFERENCES project (project_id),
    CONSTRAINT ck_lesson_status CHECK (status IN ('Draft', 'Approved', 'Rejected')),
    CONSTRAINT ck_lesson_phase CHECK (
        phase_tag IN ('Presales', 'Kickoff', 'Design', 'Build', 'Test', 'Deploy', 'Hypercare', 'Closeout')
    ),
    CONSTRAINT ck_lesson_issue CHECK (
        issue_type_tag IN (
            'Prerequisite', 'Integration', 'Licensing', 'Security', 'Data', 'Customer', 'Scope', 'Other'
        )
    ),
    -- A shared lesson must have been redacted and approved (Constitution VII).
    CONSTRAINT ck_lesson_approved CHECK (
        status <> 'Approved' OR (redacted = 1 AND approved_by_oid IS NOT NULL AND approved_at IS NOT NULL)
    )
);

-- ---------------------------------------------------------------------------
-- Link: one table connects everything. Allowed (from, to) pairs per type are
-- enforced in code (src/miles_service/records.py, LINK_RULES).
-- ---------------------------------------------------------------------------

CREATE TABLE link (
    link_id INT IDENTITY (1, 1) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    from_type NVARCHAR(20) NOT NULL,
    from_id INT NOT NULL,
    to_type NVARCHAR(20) NOT NULL,
    to_id INT NOT NULL,
    link_type NVARCHAR(20) NOT NULL,
    created_by_cr_id INT NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_link_created DEFAULT SYSUTCDATETIME(),
    removed_at DATETIME2 NULL,
    removed_by_cr_id INT NULL,
    CONSTRAINT pk_link PRIMARY KEY (link_id),
    CONSTRAINT fk_link_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT ck_link_from_type CHECK (
        from_type IN ('Requirement', 'Prerequisite', 'Decision', 'Risk', 'Milestone', 'Task', 'Lesson')
    ),
    CONSTRAINT ck_link_to_type CHECK (
        to_type IN (
            'Requirement', 'Prerequisite', 'Decision', 'Risk', 'Milestone', 'Task', 'Lesson', 'Evidence'
        )
    ),
    CONSTRAINT ck_link_type CHECK (
        link_type IN (
            'implements', 'requires', 'satisfies', 'gates', 'part_of', 'constrains',
            'threatens', 'mitigates', 'supersedes', 'learned_from', 'evidenced_by'
        )
    )
);

CREATE UNIQUE INDEX ux_link_active
    ON link (project_id, from_type, from_id, to_type, to_id, link_type)
    WHERE removed_at IS NULL;

CREATE INDEX ix_link_from
    ON link (project_id, from_type, from_id)
    WHERE removed_at IS NULL;

CREATE INDEX ix_link_to
    ON link (project_id, to_type, to_id)
    WHERE removed_at IS NULL;
GO

-- Both directions of every traversable link. The trace walks this view.
-- evidenced_by, learned_from and supersedes are attached as sources, not walked.
CREATE VIEW v_link_edge AS
SELECT
    l.project_id,
    l.link_id,
    l.link_type,
    l.from_type AS a_type,
    l.from_id AS a_id,
    l.to_type AS b_type,
    l.to_id AS b_id,
    'out' AS direction
FROM link AS l
WHERE
    l.removed_at IS NULL
    AND l.link_type NOT IN ('evidenced_by', 'learned_from', 'supersedes')
UNION ALL
SELECT
    l.project_id,
    l.link_id,
    l.link_type,
    l.to_type AS a_type,
    l.to_id AS a_id,
    l.from_type AS b_type,
    l.from_id AS b_id,
    'in' AS direction
FROM link AS l
WHERE
    l.removed_at IS NULL
    AND l.link_type NOT IN ('evidenced_by', 'learned_from', 'supersedes');
GO

-- ---------------------------------------------------------------------------
-- ChangeRequest: every proposal and its approval. This is the audit trail.
-- ---------------------------------------------------------------------------

CREATE TABLE change_request (
    cr_id INT IDENTITY (1, 1) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    code NVARCHAR(20) NOT NULL,                -- CR-012
    kind NVARCHAR(20) NOT NULL,
    title NVARCHAR(300) NOT NULL,
    summary NVARCHAR(MAX) NULL,
    source_evidence_ids NVARCHAR(MAX) NULL,    -- JSON array of evidence_id
    matched_refs NVARCHAR(MAX) NULL,           -- JSON: records the PM confirmed
    impact NVARCHAR(MAX) NULL,                 -- JSON snapshot of the trace
    operations NVARCHAR(MAX) NOT NULL,         -- JSON: see contracts/tools/propose_changes.json
    workspace_plan NVARCHAR(MAX) NULL,         -- Kickoff only: the PM's form, phase dates and
    --                                            workspace steps, built in code (002)
    base_versions NVARCHAR(MAX) NULL,          -- JSON: {"Requirement:4": 12345, ...}
    status NVARCHAR(20) NOT NULL CONSTRAINT df_cr_status DEFAULT 'Proposed',
    requested_by_oid UNIQUEIDENTIFIER NULL,    -- NULL when started by email or a schedule
    requested_via NVARCHAR(20) NOT NULL,
    decided_by_oid UNIQUEIDENTIFIER NULL,
    decided_at DATETIME2 NULL,
    decision_note NVARCHAR(1000) NULL,
    applied_at DATETIME2 NULL,
    before_after NVARCHAR(MAX) NULL,           -- JSON, filled on apply (Constitution VII)
    error NVARCHAR(MAX) NULL,
    reverts_cr_id INT NULL,
    idempotency_key UNIQUEIDENTIFIER NOT NULL CONSTRAINT df_cr_idem DEFAULT NEWID(),
    conversation_id NVARCHAR(400) NULL,        -- where the card was sent
    card_activity_id NVARCHAR(200) NULL,       -- to update the card in place
    expires_at DATETIME2 NOT NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_cr_created DEFAULT SYSUTCDATETIME(),
    row_ver ROWVERSION,
    CONSTRAINT pk_change_request PRIMARY KEY (cr_id),
    CONSTRAINT fk_cr_project FOREIGN KEY (project_id) REFERENCES project (project_id),
    CONSTRAINT fk_cr_reverts FOREIGN KEY (reverts_cr_id) REFERENCES change_request (cr_id),
    CONSTRAINT uq_cr_code UNIQUE (project_id, code),
    CONSTRAINT uq_cr_idem UNIQUE (idempotency_key),
    CONSTRAINT ck_cr_kind CHECK (
        kind IN (
            'ChangeImpact', 'Kickoff', 'DecisionCapture', 'LinkSuggestion',
            'ReadinessFix', 'LessonDraft', 'Revert'
        )
    ),
    CONSTRAINT ck_cr_status CHECK (
        status IN ('Proposed', 'Approved', 'Rejected', 'Expired', 'Stale', 'Applied', 'Failed', 'Reverted')
    ),
    CONSTRAINT ck_cr_via CHECK (requested_via IN ('Chat', 'Channel', 'Email', 'Schedule')),
    CONSTRAINT ck_cr_applied CHECK (status <> 'Applied' OR (before_after IS NOT NULL AND decided_by_oid IS NOT NULL)),
    CONSTRAINT ck_cr_workspace CHECK (workspace_plan IS NULL OR kind = 'Kickoff')
);

CREATE INDEX ix_cr_project_status ON change_request (project_id, status, created_at);

-- ---------------------------------------------------------------------------
-- Teams plumbing: proactive messages and agent conversation state
-- ---------------------------------------------------------------------------

CREATE TABLE conversation_ref (
    conversation_id NVARCHAR(400) NOT NULL,
    conversation_type NVARCHAR(20) NOT NULL,
    user_oid UNIQUEIDENTIFIER NULL,            -- set for personal chats
    project_id NVARCHAR(40) NULL,              -- set for project channels
    reference NVARCHAR(MAX) NOT NULL,          -- serialised ConversationReference
    digest_opt_in BIT NOT NULL CONSTRAINT df_conv_digest DEFAULT 0,
    alerts_opt_in BIT NOT NULL CONSTRAINT df_conv_alerts DEFAULT 0,   -- 008
    alerts_muted_until DATETIME2 NULL,                                 -- 008, "mute 7 days"
    updated_at DATETIME2 NOT NULL CONSTRAINT df_conv_updated DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_conversation_ref PRIMARY KEY (conversation_id),
    CONSTRAINT ck_conv_type CHECK (conversation_type IN ('personal', 'channel', 'groupChat'))
);

CREATE TABLE agent_session (
    teams_conversation_id NVARCHAR(400) NOT NULL,
    project_id NVARCHAR(40) NOT NULL,
    last_response_id NVARCHAR(200) NULL,       -- Foundry Responses API chaining
    updated_at DATETIME2 NOT NULL CONSTRAINT df_session_updated DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_agent_session PRIMARY KEY (teams_conversation_id, project_id),
    CONSTRAINT fk_session_project FOREIGN KEY (project_id) REFERENCES project (project_id)
);

-- One row per Teams activity that runs the agent (FR-PLT-021, background.py). The primary
-- key stops a retried activity from starting a second run; the expire job closes turns
-- left Running by a restart. Rows are deleted after 7 days.
CREATE TABLE agent_turn (
    activity_id NVARCHAR(200) NOT NULL,
    conversation_id NVARCHAR(400) NOT NULL,
    reference NVARCHAR(MAX) NOT NULL,          -- serialised ConversationReference
    ack_activity_id NVARCHAR(200) NULL,        -- the "Working on it" message or the card to replace
    status NVARCHAR(12) NOT NULL CONSTRAINT df_agent_turn_status DEFAULT 'Running',
    started_at DATETIME2 NOT NULL CONSTRAINT df_agent_turn_started DEFAULT SYSUTCDATETIME(),
    finished_at DATETIME2 NULL,
    CONSTRAINT pk_agent_turn PRIMARY KEY (activity_id),
    CONSTRAINT ck_agent_turn_status CHECK (status IN ('Running', 'Done', 'Failed', 'Interrupted'))
);

CREATE INDEX ix_agent_turn_running
    ON agent_turn (status, started_at);
