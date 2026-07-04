from sqlalchemy.orm import Session

from app.config import config
from app.logger import logger
from app.models import OutboxEvent


def emit(db: Session, workspace_id: str, event_type: str, payload: dict) -> None:
    """Пишет событие в outbox-таблицу для последующей публикации во внешнюю шину.

    payload должен содержать только идентификаторы и статусы - никаких
    секретов, email, storage keys, signed URL или сырых provider payload.
    """
    if not config.events_enabled:
        return
    db.add(OutboxEvent(workspace_id=workspace_id, event_type=event_type, payload=payload))
    logger.info("event_emitted", extra={"event_type": event_type, "workspace_id": workspace_id})
