"""
Photo Batch Pro
================

Entry point for the Photo Batch Pro application.

This file is the main entry point. It creates and runs the application.
"""
import sys
import logging
import traceback

# Logging centralizado (arquivo rotativo em %APPDATA%, fora da pasta do projeto).
from utils.logging_config import setup_logging

setup_logging()
logging.info("STARTING UP: main.py execution beginning.")

from app import create_app


def main() -> None:
    """
    Main function to create and launch the application.
    """
    try:
        logging.info("MAIN: Calling create_app()")
        photo_batch_pro_app = create_app()
        logging.info("MAIN: create_app() returned. Calling app.run()")
        exit_code = photo_batch_pro_app.run()
        logging.info(f"MAIN: app.run() finished with exit code {exit_code}.")
        sys.exit(exit_code)
    except Exception:
        logging.critical("CRITICAL: Unhandled exception in main.py", exc_info=True)
        # Also print to stderr for immediate visibility
        traceback.print_exc()
        # Código de saída diferente de zero para que falhas sejam detectáveis.
        sys.exit(1)


if __name__ == "__main__":
    main()
