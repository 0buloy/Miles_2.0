-- Link health for the weekly digest (FR-DIG-002). Parameters: @project_id NVARCHAR(40)

-- 1. Live tasks with no "why" (no implements / satisfies / mitigates / part_of link).
SELECT
    t.task_id,
    t.code AS task_code,
    t.planner_task_id,
    t.title_cache AS task_title,
    t.first_seen_at
FROM task AS t
WHERE
    t.project_id = @project_id
    AND t.deleted_in_planner = 0
    AND NOT EXISTS (
        SELECT 1
        FROM link AS l
        WHERE
            l.project_id = t.project_id
            AND l.from_type = 'Task'
            AND l.from_id = t.task_id
            AND l.link_type IN ('implements', 'satisfies', 'mitigates', 'part_of')
            AND l.removed_at IS NULL
    )
ORDER BY t.first_seen_at;

-- 2. Tasks deleted in Planner that still carry links.
SELECT DISTINCT
    t.task_id,
    t.code AS task_code,
    t.title_cache AS task_title
FROM task AS t
INNER JOIN link AS l
    ON
        t.project_id = l.project_id
        AND l.from_type = 'Task'
        AND t.task_id = l.from_id
        AND l.removed_at IS NULL
WHERE
    t.project_id = @project_id
    AND t.deleted_in_planner = 1;

-- 3. Prerequisites (not waived) with no satisfying task.
SELECT
    p.prerequisite_id,
    p.code AS prerequisite_code,
    p.title AS prerequisite_title
FROM prerequisite AS p
WHERE
    p.project_id = @project_id
    AND p.waived = 0
    AND NOT EXISTS (
        SELECT 1
        FROM link AS l
        WHERE
            l.project_id = p.project_id
            AND l.link_type = 'satisfies'
            AND l.to_type = 'Prerequisite'
            AND l.to_id = p.prerequisite_id
            AND l.removed_at IS NULL
    );

-- 4. Active requirements with no implementing task.
SELECT
    r.requirement_id,
    r.code AS requirement_code,
    r.title AS requirement_title
FROM requirement AS r
WHERE
    r.project_id = @project_id
    AND r.status = 'Active'
    AND NOT EXISTS (
        SELECT 1
        FROM link AS l
        WHERE
            l.project_id = r.project_id
            AND l.link_type = 'implements'
            AND l.to_type = 'Requirement'
            AND l.to_id = r.requirement_id
            AND l.removed_at IS NULL
    );
