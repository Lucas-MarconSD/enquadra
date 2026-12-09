"""
Photo Batch Pro
================

Global Exception Handler: Catches and logs unhandled exceptions.

This module provides a global exception hook to ensure that any uncaught
exceptions are logged before the application terminates.
"""

import logging
import sys
import traceback

from PySide6.QtWidgets import QApplication, QMessageBox

logger = logging.getLogger(__name__)


def global_exception_hook(exctype, value, tb) -> None:
    """
    Handles uncaught exceptions, logs them, and shows an error message.
    """
    if issubclass(exctype, KeyboardInterrupt):
        sys.__excepthook__(exctype, value, tb)
        return

    traceback_details = "".join(
        traceback.format_exception(exctype, value, tb)
    )

    logger.critical(
        f"Unhandled exception:\n{traceback_details}"
    )

    if QApplication.instance():
        app_name = QApplication.applicationName()

        # Mensagem genérica: detalhes (caminhos, stack trace) ficam apenas no log.
        error_message = (
            f"A critical error occurred in {app_name}.\n\n"
            "The application may need to be restarted. "
            "Please check the log file for technical details.\n\n"
            f"Error type: {exctype.__name__}"
        )

        QMessageBox.critical(
            None,
            f"Critical Error - {app_name}",
            error_message
        )

    sys.exit(1)


def setup_exception_handler() -> None:
    """
    Sets the global exception hook.
    """
    sys.excepthook = global_exception_hook
    logger.info("Global exception handler initialized.")