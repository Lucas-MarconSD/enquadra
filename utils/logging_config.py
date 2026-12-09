"""
Photo Batch Pro
================

Logging Configuration: Sets up the application's logging system.

This module provides a centralized function to configure logging for the
entire application, including format, handlers, and levels.
"""
import logging
import logging.handlers
import os

from config import settings

_configured = False


def setup_logging() -> None:
    """
    Configures the root logger for the application.

    Sets up file and console handlers with specified formats and levels,
    based on values from the settings file. É idempotente: chamadas
    repetidas não duplicam os handlers.
    """
    global _configured
    if _configured:
        return

    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    log_formatter = logging.Formatter(
        "%(asctime)s - [%(levelname)s] - %(name)s:%(lineno)d - %(message)s"
    )

    # Ensure log directory exists
    log_dir = os.path.dirname(settings.LOG_FILE_PATH)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    # File Handler
    file_handler = logging.handlers.RotatingFileHandler(
        settings.LOG_FILE_PATH,
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(log_formatter)

    # Console Handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_formatter)

    # Configure Root Logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    _configured = True
    logging.info("Logging system initialized.")
