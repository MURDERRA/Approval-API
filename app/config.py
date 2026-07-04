import os
from pathlib import Path

import yaml

from app.logger import logger


def _find_config() -> Path:
    """Ищет файл конфигурации сервиса

    Порядок поиска: переменная окружения CONFIG_PATH, config.yaml рядом
    с корнем проекта, стандартный путь контейнера /app/config.yaml.

    Returns:
        Path: путь к найденному файлу конфигурации.

    Raises:
        FileNotFoundError: если файл конфигурации не найден.
    """
    candidates = []
    env_path = os.environ.get("CONFIG_PATH")
    if env_path:
        candidates.append(Path(env_path))
    candidates += [
        Path(__file__).parent.parent / "config.yaml",
        Path("/app/config.yaml"),
    ]

    for path in candidates:
        if path.exists():
            logger.info("Config file found: %s", path)
            return path

    logger.error("Config file not found in any location")
    raise FileNotFoundError("config.yaml not found")


def load_config() -> dict:
    """Загружает конфигурацию сервиса из YAML файла."""
    path = _find_config()
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    logger.info("Config loaded successfully")
    return data


class Config:
    """Конфигурация сервиса, загружаемая один раз (Singleton)."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load()
        return cls._instance

    def _load(self) -> None:
        data = load_config()

        db = data.get("db", {})
        self.database_url: str = (os.environ.get("DATABASE_URL")
                                  or db.get("url")
                                  or "sqlite:///./data/approval_service.db")

        app_cfg = data.get("app", {})
        self.page_size_default: int = int(app_cfg.get("page_size_default", 20))
        self.page_size_max: int = int(app_cfg.get("page_size_max", 100))

        logging_cfg = data.get("logging", {})
        self.log_level: str = os.environ.get("LOG_LEVEL") or logging_cfg.get(
            "level", "INFO")
        self.log_file: str | None = os.environ.get(
            "LOG_FILE") or logging_cfg.get("file")

        events_cfg = data.get("events", {})
        self.events_enabled: bool = bool(events_cfg.get("enabled", True))

        logger.info("Config initialized: db=%s, log_level=%s",
                    self.database_url.split("://")[0], self.log_level)


config = Config()
