from app.models import ApprovalRequest
from app.schemas import ApprovalRequestOut


def to_out(request: ApprovalRequest) -> ApprovalRequestOut:
    return ApprovalRequestOut(
        id=request.id,
        workspace_id=request.workspace_id,
        source_type=request.source_type,
        source_id=request.source_id,
        title=request.title,
        description=request.description,
        status=request.status,
        reviewer_user_ids=sorted(r.user_id for r in request.reviewers),
        created_by=request.created_by,
        resolved_by=request.resolved_by,
        resolved_at=request.resolved_at,
        resolution_note=request.resolution_note,
        created_at=request.created_at,
        updated_at=request.updated_at,
    )
