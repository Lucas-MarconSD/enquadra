"""
Enquadra Design System — Tipografia
=====================================

Gerencia pesos de DM Sans (interface e metadados) e Manrope (marca e títulos).
"""
from PySide6.QtGui import QFont

from core.ui.font_manager import FontManager


class Typography:
    @staticmethod
    def ui_family() -> str:
        return FontManager.ui_family()

    @staticmethod
    def display_family() -> str:
        return FontManager.display_family()

    @staticmethod
    def brand(px: int = 20) -> QFont:
        return FontManager.get_display_font(px=px, weight=QFont.Weight.Bold)

    @staticmethod
    def hero_title(px: int = 25) -> QFont:
        return FontManager.get_display_font(px=px, weight=QFont.Weight.Bold)

    @staticmethod
    def panel_title(px: int = 16) -> QFont:
        return FontManager.get_display_font(px=px, weight=QFont.Weight.DemiBold)

    @staticmethod
    def body(px: int = 13, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
        return FontManager.get_ui_font(px=px, weight=weight)

    @staticmethod
    def button(px: int = 12) -> QFont:
        return FontManager.get_ui_font(px=px, weight=QFont.Weight.DemiBold)

    @staticmethod
    def meta(px: int = 10, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
        return FontManager.get_ui_font(px=px, weight=weight)

    @staticmethod
    def eyebrow(px: int = 9) -> QFont:
        font = FontManager.get_ui_font(px=px, weight=QFont.Weight.Bold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)
        return font
