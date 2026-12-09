"""
Photo Batch Pro
================

Application Class: Orchestrates the entire application startup and lifecycle.
"""
import logging
import os
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from config import constants
from core.catalog.catalog_manager import CatalogManager
from core.session.session_manager import SessionManager
from core.image_engine.cache_manager import CacheManager
from core.image_engine.gpu_accelerator import GpuAccelerator
from core.image_engine.render_pipeline import RenderPipeline
from ui.main_window import MainWindow
from utils.logging_config import setup_logging
from utils.exception_handler import setup_exception_handler

logger = logging.getLogger(__name__)


class App:
    """
    The main application class for the Image Engine V2 architecture.
    """

    def __init__(self):
        # 1. Setup essential pre-UI systems
        setup_logging()
        setup_exception_handler()

        # 2. Define paths for data and cache
        app_data_path = Path(os.getenv("APPDATA", os.path.expanduser("~"))) / constants.APP_NAME
        database_path = app_data_path / "catalog.db"
        cache_path = app_data_path / "cache"

        # 3. Initialize new core services
        self.session_manager = SessionManager(app_data_path=app_data_path)
        
        # Create a dummy catalog for initial start (or we could handle None, but dummy avoids Nones)
        # We'll just pass None initially and update later.
        self.catalog_manager = None
        self.cache_manager = CacheManager(cache_base_dir=cache_path)
        self.accelerator = GpuAccelerator()
        self.render_pipeline = RenderPipeline(
            catalog_manager=None, accelerator=self.accelerator
        )

        # 4. Initialize QApplication
        self.app = QApplication(sys.argv)
        self._initialize_app_details()

        # 5. Load UI and styles
        self._load_stylesheet()
        self.main_window = MainWindow(
            session_manager=self.session_manager,
            cache_manager=self.cache_manager,
            render_pipeline=self.render_pipeline,
        )

    def _initialize_app_details(self) -> None:
        """Sets core application properties."""
        self.app.setStyle("Fusion")
        self.app.setApplicationName(constants.APP_NAME)
        self.app.setApplicationVersion(constants.APP_VERSION)
        self.app.setOrganizationName(constants.ORGANIZATION_NAME)
        logger.info(f"Starting {constants.APP_NAME} v{constants.APP_VERSION}")

    def _load_stylesheet(self) -> None:
        """Loads and applies the main QSS stylesheet and registers fonts."""
        from core.ui import ThemeManager, FontManager
        FontManager.initialize()
        ThemeManager.setup_theme(self.app)

    def run(self) -> int:
        """
        Shows the main window and starts the application event loop.
        Handles graceful shutdown of all components on exit.
        """
        self.main_window.show()
        
        # Load most recent session automatically
        recent_sessions = self.session_manager.get_recent_sessions()
        if recent_sessions:
            try:
                self.main_window.open_session_from_path(recent_sessions[0].root_path)
            except Exception as e:
                logger.error(f"Failed to auto-load recent session: {e}")
                
        result = self.app.exec()
        
        # Graceful shutdown of services
        logger.info("Application event loop exited. Shutting down catalog...")
        self.session_manager.close_session()
        
        logger.info(f"{constants.APP_NAME} shut down successfully.")
        return result


def create_app() -> App:
    """
    Factory function to create the App instance.
    """
    return App()
