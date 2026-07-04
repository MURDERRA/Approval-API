import hashlib
import json
from typing import Callable

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import ConflictError
from app.models import IdempotencyRecord


def compute_hash(payload: dict) -> str:
    canonical = json.dumps(payload,
                           sort_keys=True,
                           separators=(",", ":"),
                           default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_existing(db: Session, workspace_id: str, endpoint: str,
                 key: str) -> IdempotencyRecord | None:
    return (db.query(IdempotencyRecord).filter_by(workspace_id=workspace_id,
                                                  endpoint=endpoint,
                                                  key=key).first())


def run_idempotent(
    db: Session,
    workspace_id: str,
    endpoint: str,
    key: str | None,
    payload: dict,
    success_status: int,
    func: Callable[[], dict],
) -> tuple[dict, int]:
    """Выполняет func() один раз для данного (workspace, endpoint, key).

    При повторном вызове с тем же ключом и тем же телом запроса возвращает
    сохранённый ранее ответ без повторного выполнения бизнес-логики.
    При том же ключе, но другом теле запроса - конфликт.
    Если ключ не передан, идемпотентность не гарантируется (выполняется всегда).
    """
    if not key:
        body = func()
        db.commit()
        return body, success_status

    request_hash = compute_hash(payload)
    existing = get_existing(db, workspace_id, endpoint, key)
    if existing:
        if existing.request_hash != request_hash:
            raise ConflictError(
                "Idempotency-Key already used with a different request body")
        return existing.response_body, existing.response_status

    record = IdempotencyRecord(
        workspace_id=workspace_id,
        endpoint=endpoint,
        key=key,
        request_hash=request_hash,
        response_status=0,
        response_body={},
    )
    db.add(record)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        existing = get_existing(db, workspace_id, endpoint, key)
        if existing and existing.request_hash == request_hash and existing.response_status:
            return existing.response_body, existing.response_status
        raise ConflictError(
            "Idempotency-Key already used with a different request body")

    body = func()
    record.response_status = success_status
    record.response_body = body
    db.commit()
    return body, success_status
