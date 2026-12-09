import logging
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

logger = logging.getLogger(__name__)

class FontManager:
    """
    Centralized font manager.
    Preferably uses Inter, fallback to Segoe UI, then SF Pro, then system sans-serif.
    """
    _primary_family = "Segoe UI"
    
    @staticmethod
    def initialize():
        """Loads custom fonts if available and determines the best fallback."""
        app = QApplication.instance()
        if app:
            font = app.font()
            db = QFontDatabase()
            
            # Try loading Inter font from assets
            from core.ui.resource_manager import ResourceManager
            import os
            font_dir = ResourceManager.get_asset_path("fonts/Inter")
            inter_loaded = False
            
            if os.path.exists(font_dir):
                for file in os.listdir(font_dir):
                    if file.endswith(".ttf"):
                        font_path = os.path.join(font_dir, file)
                        font_id = QFontDatabase.addApplicationFont(font_path)
                        if font_id != -1:
                            inter_loaded = True
            
            if inter_loaded or "Inter" in db.families():
                FontManager._primary_family = "Inter"
            elif "SF Pro" in db.families():
                FontManager._primary_family = "SF Pro"
            else:
                FontManager._primary_family = "Segoe UI"
                
            font.setFamily(FontManager._primary_family)
            font.setPointSize(10) # 13px approx
            app.setFont(font)
            logger.info(f"Initialized FontManager with primary family: {FontManager._primary_family}")

    @staticmethod
    def get_title_font() -> QFont:
        font = QFont(FontManager._primary_family)
        font.setPointSize(14)
        font.setBold(True)
        return font

    @staticmethod
    def get_subtitle_font() -> QFont:
        font = QFont(FontManager._primary_family)
        font.setPointSize(11)
        font.setBold(True)
        return font

    @staticmethod
    def get_body_font() -> QFont:
        font = QFont(FontManager._primary_family)
        font.setPointSize(10)
        return font

    @staticmethod
    def get_caption_font() -> QFont:
        font = QFont(FontManager._primary_family)
        font.setPointSize(8)
        return font
