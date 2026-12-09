"""Centralized Font Manager for Enquadra (DM Sans + Manrope)."""
import logging
import os

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from core.ui.resource_manager import ResourceManager

logger = logging.getLogger(__name__)


class FontManager:
    """
    Registra fontes locais DM Sans (UI) e Manrope (marca/títulos) via
    QFontDatabase.addApplicationFont(), com fallback seguro.
    """

    _ui_family = "Segoe UI"
    _display_family = "Segoe UI"
    _initialized = False

    @staticmethod
    def _load_dir_fonts(rel_path: str) -> str | None:
        font_dir = ResourceManager.get_asset_path(rel_path)
        if not os.path.isdir(font_dir):
            return None
        loaded_family = None
        for file_name in sorted(os.listdir(font_dir)):
            if file_name.lower().endswith((".ttf", ".otf")):
                full_path = os.path.join(font_dir, file_name)
                font_id = QFontDatabase.addApplicationFont(full_path)
                if font_id != -1:
                    families = QFontDatabase.applicationFontFamilies(font_id)
                    if families:
                        loaded_family = families[0]
        return loaded_family

    @staticmethod
    def initialize():
        """Carrega DM Sans e Manrope de assets/fonts/ e define DM Sans como padrão."""
        app = QApplication.instance()
        if not app:
            return

        dm_family = FontManager._load_dir_fonts(os.path.join("fonts", "dm_sans"))
        manrope_family = FontManager._load_dir_fonts(os.path.join("fonts", "manrope"))

        db_families = set(QFontDatabase.families())
        if dm_family:
            FontManager._ui_family = dm_family
        elif "DM Sans" in db_families:
            FontManager._ui_family = "DM Sans"
        else:
            FontManager._ui_family = "Segoe UI"

        if manrope_family:
            FontManager._display_family = manrope_family
        elif "Manrope" in db_families:
            FontManager._display_family = "Manrope"
        else:
            FontManager._display_family = FontManager._ui_family

        default_font = QFont(FontManager._ui_family)
        default_font.setPixelSize(13)
        default_font.setWeight(QFont.Weight.Normal)
        app.setFont(default_font)
        FontManager._initialized = True
        logger.info(
            "Initialized FontManager: UI=%s, Display=%s",
            FontManager._ui_family,
            FontManager._display_family,
        )

    @staticmethod
    def ui_family() -> str:
        return FontManager._ui_family

    @staticmethod
    def display_family() -> str:
        return FontManager._display_family

    @staticmethod
    def get_ui_font(px: int = 13, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
        font = QFont(FontManager._ui_family)
        font.setPixelSize(px)
        font.setWeight(weight)
        return font

    @staticmethod
    def get_display_font(px: int = 16, weight: QFont.Weight = QFont.Weight.Bold) -> QFont:
        font = QFont(FontManager._display_family)
        font.setPixelSize(px)
        font.setWeight(weight)
        return font

    @staticmethod
    def get_title_font() -> QFont:
        return FontManager.get_display_font(px=20, weight=QFont.Weight.Bold)

    @staticmethod
    def get_subtitle_font() -> QFont:
        return FontManager.get_display_font(px=15, weight=QFont.Weight.DemiBold)

    @staticmethod
    def get_body_font() -> QFont:
        return FontManager.get_ui_font(px=13, weight=QFont.Weight.Normal)

    @staticmethod
    def get_caption_font() -> QFont:
        return FontManager.get_ui_font(px=10, weight=QFont.Weight.Normal)
