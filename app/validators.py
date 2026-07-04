"""Кастомные валидаторы для Pydantic схем.

Расширяет стандартную валидацию FastAPI/Pydantic.
"""

import re
from typing import Any, Callable

from pydantic import field_validator


def validate_identifier(value: str) -> str:
    """Валидатор для идентификаторов (workspace_id, user_id, source_id).

    Проверяет, что идентификатор:
    - Не пустой
    - Содержит только алфавитно-цифровые символы, подчёркивания и дефисы
    - Не превышает 128 символов

    Args:
        value: строка идентификатора.

    Returns:
        Валидированная строка.

    Raises:
        ValueError: если идентификатор некорректен.
    """
    if not value or not value.strip():
        raise ValueError("identifier cannot be empty")
    if len(value) > 128:
        raise ValueError("identifier must not exceed 128 characters")
    if not re.match(r"^[a-zA-Z0-9_-]+$", value):
        raise ValueError(
            "identifier must contain only alphanumeric characters, underscores, and hyphens"
        )
    return value


def validate_title(value: str) -> str:
    """Валидатор для заголовков (title).

    Проверяет, что заголовок:
    - Не пустой
    - Не превышает 512 символов
    - Не содержит управляющих символов

    Args:
        value: строка заголовка.

    Returns:
        Валидированная строка.

    Raises:
        ValueError: если заголовок некорректен.
    """
    if not value or not value.strip():
        raise ValueError("title cannot be empty")
    if len(value) > 512:
        raise ValueError("title must not exceed 512 characters")
    if any(ord(char) < 32 for char in value):
        raise ValueError("title must not contain control characters")
    return value


def validate_description(value: str | None) -> str | None:
    """Валидатор для описаний (description).

    Проверяет, что описание:
    - Не превышает 4000 символов
    - Не содержит управляющих символов

    Args:
        value: строка описания или None.

    Returns:
        Валидированная строка или None.

    Raises:
        ValueError: если описание некорректно.
    """
    if value is None:
        return None
    if len(value) > 4000:
        raise ValueError("description must not exceed 4000 characters")
    if any(ord(char) < 32 for char in value):
        raise ValueError("description must not contain control characters")
    return value


def validate_reason(value: str) -> str:
    """Валидатор для причин (reason, comment).

    Проверяет, что причина:
    - Не пустая
    - Не превышает 2000 символов
    - Не содержит управляющих символов

    Args:
        value: строка причины.

    Returns:
        Валидированная строка.

    Raises:
        ValueError: если причина некорректна.
    """
    if not value or not value.strip():
        raise ValueError("reason cannot be empty")
    if len(value) > 2000:
        raise ValueError("reason must not exceed 2000 characters")
    if any(ord(char) < 32 for char in value):
        raise ValueError("reason must not contain control characters")
    return value
