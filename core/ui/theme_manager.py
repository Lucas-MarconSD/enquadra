import logging
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from core.ui.resource_manager import ResourceManager
from core.ui.color_palette import ColorPalette
from core.ui.design_tokens import Tokens

logger = logging.getLogger(__name__)

class ThemeManager:
    """
    Orchestrates the global theme, loads QSS, and configures high DPI scaling.
    """
    
    @staticmethod
    def setup_theme(app: QApplication):
        """Initializes the global theme."""
        # Enable High DPI Scaling
        # Note: Qt6 handles High DPI automatically, but we can set some attributes if needed.
        # QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True) # Qt5
        
        # Load the global QSS
        qss_path = ResourceManager.get_style_path("main.qss")
        try:
            with open(qss_path, "r", encoding="utf-8") as f:
                qss_content = f.read()
                
            # We could do dynamic template replacement here if desired:
            # qss_content = qss_content.replace("{{PRIMARY_BG}}", ColorPalette.Background.PRIMARY)
            
            app.setStyleSheet(qss_content)
            logger.info("ThemeManager: Global theme applied successfully.")
        except Exception as e:
            logger.error(f"ThemeManager: Failed to load global QSS - {e}")
