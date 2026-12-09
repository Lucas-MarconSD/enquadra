"""Orchestrates global Enquadra QSS theme and dynamic property style refreshes."""
import logging
import os

from PySide6.QtWidgets import QApplication, QWidget

from core.ui.resource_manager import ResourceManager

logger = logging.getLogger(__name__)


def refresh_widget_style(widget: QWidget) -> None:
    """Força reaplicação de seletores QSS quando propriedades dinâmicas mudam."""
    if widget is None:
        return
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


class ThemeManager:
    """Aplica o stylesheet global do Enquadra à QApplication."""

    @staticmethod
    def setup_theme(app: QApplication) -> None:
        theme_qss = os.path.join(ResourceManager.get_base_dir(), "ui", "theme", "styles.qss")
        fallback_qss = ResourceManager.get_style_path("main.qss")
        qss_path = theme_qss if os.path.exists(theme_qss) else fallback_qss
        try:
            with open(qss_path, "r", encoding="utf-8") as fh:
                qss_content = fh.read()
            app.setStyleSheet(qss_content)
            logger.info("ThemeManager: Enquadra theme applied from %s", qss_path)
        except Exception as exc:
            logger.error("ThemeManager: Failed to load global QSS (%s) - %s", qss_path, exc)
