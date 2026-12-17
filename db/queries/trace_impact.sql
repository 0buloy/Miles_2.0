-- Impact trace (FR-IMP-004). Deterministic: same links in, same rows out.
-- Parameters:
--   @project_id NVARCHAR(40)
--   @start      NVARCHAR(MAX)  JSON array, e.g. '[{"type":"Requirement","id":4}]'
--   @max_depth  INT            default 3, at most 5 (checked in code)
-- Rules (specs/000-platform/data-model.md, "Trace rules"):
--   * Walks active links in both directions, through v_link_edge.
--   * Never revisits a node on the same path (cycle protection).
--   * Requirement and Milestone nodes reached at depth > 0 are reported
--     but not expanded, so one shared task does not pull in a whole
--     unrelated requirement.
--   * Keeps the shortest path to each node; ties are broken by path text.

WITH walk AS (
    SELECT
        s.node_type,
        s.node_id,
        0 AS depth,
        CAST(CONCAT('/', s.node_type, ':', s.node_id, '/') AS NVARCHAR(4000)) AS node_path,
        CAST(NULL AS INT) AS via_link_id,
        CAST(NULL AS NVARCHAR(20)) AS via_link_type,
        CAST(NULL AS NVARCHAR(3)) AS via_direction
    FROM
        OPENJSON (@start) WITH (
            node_type NVARCHAR(20) '$.type',
            node_id INT '$.id'
        ) AS s

    UNION ALL

    SELECT
        e.b_type AS node_type,
        e.b_id AS node_id,
        w.depth + 1 AS depth,
        CAST(CONCAT(w.node_path, e.b_type, ':', e.b_id, '/') AS NVARCHAR(4000)) AS node_path,
        e.link_id AS via_link_id,
        e.link_type AS via_link_type,
        CAST(e.direction AS NVARCHAR(3)) AS via_direction
    FROM walk AS w
    INNER JOIN v_link_edge AS e
        ON
            e.project_id = @project_id
            AND w.node_type = e.a_type
            AND w.node_id = e.a_id
    WHERE
        w.depth < @max_depth
        AND (w.depth = 0 OR w.node_type NOT IN ('Requirement', 'Milestone'))
        AND w.node_path NOT LIKE CONCAT('%/', e.b_type, ':', e.b_id, '/%')
),

ranked AS (
    SELECT
        w.node_type,
        w.node_id,
        w.depth,
        w.node_path,
        w.via_link_id,
        w.via_link_type,
        w.via_direction,
        ROW_NUMBER() OVER (
            PARTITION BY w.node_type, w.node_id
            ORDER BY w.depth, w.node_path
        ) AS rn
    FROM walk AS w
)

SELECT
    r.node_type,
    r.node_id,
    r.depth,
    r.node_path,
    r.via_link_id,
    r.via_link_type,
    r.via_direction
FROM ranked AS r
WHERE r.rn = 1
ORDER BY r.depth, r.node_type, r.node_id
OPTION (MAXRECURSION 100);
