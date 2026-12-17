-- Milestone readiness inputs (FR-RDY-003). Returns the structure only;
-- live Planner status is merged in code and the RAG status is computed in
-- code (src/miles_service/readiness.py), per Constitution I and IV.
-- Parameters: @project_id NVARCHAR(40), @milestone_id INT

-- 1. Prerequisites that gate the milestone, with their satisfying tasks.
SELECT
    p.prerequisite_id,
    p.code AS prerequisite_code,
    p.title AS prerequisite_title,
    p.owner_side,
    p.waived,
    t.task_id,
    t.code AS task_code,
    t.planner_task_id,
    t.title_cache AS task_title,
    t.deleted_in_planner
FROM link AS g
INNER JOIN prerequisite AS p
    ON g.from_id = p.prerequisite_id
LEFT JOIN link AS s
    ON
        g.project_id = s.project_id
        AND s.link_type = 'satisfies'
        AND s.to_type = 'Prerequisite'
        AND p.prerequisite_id = s.to_id
        AND s.removed_at IS NULL
LEFT JOIN task AS t
    ON s.from_id = t.task_id
WHERE
    g.project_id = @project_id
    AND g.link_type = 'gates'
    AND g.from_type = 'Prerequisite'
    AND g.to_type = 'Milestone'
    AND g.to_id = @milestone_id
    AND g.removed_at IS NULL
ORDER BY p.code, t.code;

-- 2. Tasks that are part of the milestone.
SELECT
    t.task_id,
    t.code AS task_code,
    t.planner_task_id,
    t.title_cache AS task_title,
    t.deleted_in_planner
FROM link AS l
INNER JOIN task AS t
    ON l.from_id = t.task_id
WHERE
    l.project_id = @project_id
    AND l.link_type = 'part_of'
    AND l.from_type = 'Task'
    AND l.to_type = 'Milestone'
    AND l.to_id = @milestone_id
    AND l.removed_at IS NULL
ORDER BY t.code;

-- 3. Open risks that threaten the milestone directly.
SELECT
    r.risk_id,
    r.code AS risk_code,
    r.title AS risk_title,
    r.score,
    r.status
FROM link AS l
INNER JOIN risk AS r
    ON l.from_id = r.risk_id
WHERE
    l.project_id = @project_id
    AND l.link_type = 'threatens'
    AND l.from_type = 'Risk'
    AND l.to_type = 'Milestone'
    AND l.to_id = @milestone_id
    AND l.removed_at IS NULL
    AND r.status = 'Open'
ORDER BY r.score DESC, r.code ASC;
