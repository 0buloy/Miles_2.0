-- Recent Planner changes on linked tasks (008, FR-ALR-007).
-- Used by list_change_log (include_planner_changes = true) and by check_readiness
-- (recent_changes for the tasks on one milestone's path).
-- Parameters: @project_id, @since (DATETIME2), @task_codes (comma-separated, NULL = all).
SELECT
    t.code AS task_code,
    t.title_cache AS task_title,
    c.kind,
    c.old_value,
    c.new_value,
    c.level,
    c.milestone_codes,
    c.detected_at
FROM planner_change AS c
INNER JOIN task AS t ON c.task_id = t.task_id
WHERE
    c.project_id = @project_id
    AND c.detected_at >= @since
    AND (
        @task_codes IS NULL
        OR t.code IN (SELECT LTRIM(RTRIM(s.value)) FROM STRING_SPLIT(@task_codes, ',') AS s)
    )
ORDER BY c.detected_at DESC, t.code ASC;
