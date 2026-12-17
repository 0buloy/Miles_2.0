-- Change log since a date or since the baseline (FR-CHG-002).
-- Parameters:
--   @project_id       NVARCHAR(40)
--   @since            DATETIME2       NULL = since project.baseline_at
--   @include_rejected BIT

SELECT
    cr.code,
    cr.kind,
    cr.title,
    cr.summary,
    cr.status,
    cr.requested_via,
    cr.source_evidence_ids,
    cr.matched_refs,
    cr.before_after,
    cr.decided_by_oid,
    cr.decided_at,
    cr.decision_note,
    cr.applied_at,
    cr.created_at
FROM change_request AS cr
INNER JOIN project AS p
    ON cr.project_id = p.project_id
WHERE
    cr.project_id = @project_id
    AND cr.created_at >= COALESCE(@since, p.baseline_at, p.created_at)
    AND cr.kind <> 'Kickoff'
    AND (
        cr.status IN ('Applied', 'Reverted')
        OR (@include_rejected = 1 AND cr.status = 'Rejected')
    )
ORDER BY cr.created_at;
