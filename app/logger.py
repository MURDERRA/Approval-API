import logging
import os
from pathlib import Path

from pythonjsonlogger import json


def setup_logger(name: str | None = None,
                  log_file: str | None = None,
                  level: int | str | None = None) -> logging.Logger:
    logger = logging.getLogger(name)

    if isinstance(level, str):
        level_num = getattr(logging, level.upper(), logging.INFO)
    elif level is not None:
        level_num = int(level)
    else:
        env_level = os.environ.get("LOG_LEVEL", "INFO")
        level_num = getattr(logging, env_level.upper(), logging.INFO)

    logger.setLevel(level_num)

    formatter = json.JsonFormatter(
        fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S")

    if not logger.handlers:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    log_path_env = os.environ.get("LOG_FILE")
    target = log_file or log_path_env
    if target:
        p = Path(target)
        if not p.suffix:
            p = p / "service.log"
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            if not any(isinstance(h, logging.FileHandler) for h in logger.handlers):
                file_handler = logging.FileHandler(p)
                file_handler.setFormatter(formatter)
                logger.addHandler(file_handler)
                logger.info("File logging enabled: %s", p)
                logger.info("Log level: %s", logging.getLevelName(level_num))
        except PermissionError:
            logger.warning("Cannot create log file: %s", p)

    return logger


logger = setup_logger("approval-service")
