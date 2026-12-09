"""Centralized SVG Icon Manager for Enquadra (Lucide outline icons)."""
import logging
import os
import re

import qtawesome as qta
from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from core.ui.resource_manager import ResourceManager

logger = logging.getLogger(__name__)

# Mapeamento de nomes legados para equivalentes Lucide locais
_LEGACY_TO_LUCIDE = {
    "fa5s.print": "sliders-horizontal",
    "fa5s.palette": "sparkles",
    "fa5s.sliders-h": "sliders-horizontal",
    "fa5s.cog": "settings",
    "fa5s.folder": "folder",
    "fa5s.folder-open": "folder-open",
    "fa5s.folder-plus": "plus",
    "fa5s.save": "check",
    "fa5s.trash-alt": "trash-2",
    "fa5s.crop-alt": "sparkles",
    "fa5s.check-double": "check",
    "fa5s.play": "arrow-right",
    "fa5s.pause": "clock",
    "fa5s.stop": "x",
    "fa5s.undo": "refresh-cw",
    "fa5s.times": "x",
    "fa5s.download": "download",
    "fa5s.columns": "layout-template",
    "fa5s.history": "clock",
    "open-folder": "folder-open",
    "layout-dashboard": "layout-template",
}

_STROKE_WIDTH_RE = re.compile(r'stroke-width="[^"]*"')


class IconManager:
    """
    Carrega SVGs Lucide locais em assets/icons/lucide/ com recoloração dinâmica
    e renderização nítida em alta resolução via QSvgRenderer.
    """

    _cache: dict[str, QIcon] = {}
    _pixmap_cache: dict[str, QPixmap] = {}
    _svg_text_cache: dict[str, str] = {}

    @staticmethod
    def resolve_name(name: str) -> str:
        clean = (name or "").strip()
        if clean.endswith(".svg"):
            clean = clean[:-4]
        return _LEGACY_TO_LUCIDE.get(clean, clean)

    @staticmethod
    def _load_svg_template(name: str) -> str | None:
        resolved = IconManager.resolve_name(name)
        if resolved in IconManager._svg_text_cache:
            return IconManager._svg_text_cache[resolved]

        svg_name = f"{resolved}.svg"
        local_path = ResourceManager.get_icon_path(svg_name)
        if os.path.exists(local_path):
            try:
                with open(local_path, "r", encoding="utf-8") as fh:
                    text = fh.read()
                IconManager._svg_text_cache[resolved] = text
                return text
            except OSError as exc:
                logger.warning("Failed to read SVG %s: %s", local_path, exc)
        return None

    @staticmethod
    def render_svg_pixmap(
        name: str,
        color: str = "#18251F",
        size: int = 18,
        stroke_width: float = 1.85,
        dpr: float = 2.0,
    ) -> QPixmap:
        cache_key = f"{name}|{color}|{size}|{stroke_width:.2f}|{dpr:.1f}"
        if cache_key in IconManager._pixmap_cache:
            return IconManager._pixmap_cache[cache_key]

        svg_text = IconManager._load_svg_template(name)
        if not svg_text:
            return QPixmap()

        colored = svg_text.replace("currentColor", color)
        colored = _STROKE_WIDTH_RE.sub(f'stroke-width="{stroke_width:.2f}"', colored)
        renderer = QSvgRenderer(QByteArray(colored.encode("utf-8")))
        if not renderer.isValid():
            return QPixmap()

        px_size = max(1, int(round(size * dpr)))
        pixmap = QPixmap(px_size, px_size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        renderer.render(painter, QRectF(0, 0, px_size, px_size))
        painter.end()
        pixmap.setDevicePixelRatio(dpr)

        IconManager._pixmap_cache[cache_key] = pixmap
        return pixmap

    @staticmethod
    def icon(
        name: str,
        color: str | None = None,
        size: int = 18,
        stroke_width: float = 1.85,
    ) -> QIcon:
        """Retorna QIcon nítido a partir do SVG local recolorido."""
        effective_color = color or "#18251F"
        cache_key = f"{name}|{effective_color}|{size}|{stroke_width:.2f}"
        if cache_key in IconManager._cache:
            return IconManager._cache[cache_key]

        pix = IconManager.render_svg_pixmap(
            name, color=effective_color, size=size, stroke_width=stroke_width
        )
        if not pix.isNull():
            ico = QIcon()
            ico.addPixmap(pix)
            IconManager._cache[cache_key] = ico
            return ico

        resolved = IconManager.resolve_name(name)
        qta_name = resolved if "." in resolved else f"fa5s.{resolved}"
        try:
            ico = qta.icon(qta_name, color=effective_color)
            IconManager._cache[cache_key] = ico
            return ico
        except Exception as exc:
            logger.debug("Could not load fallback icon %s: %s", name, exc)
            return QIcon()

    @staticmethod
    def clear_cache() -> None:
        IconManager._cache.clear()
        IconManager._pixmap_cache.clear()
