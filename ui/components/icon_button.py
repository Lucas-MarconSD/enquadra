"""Botão de ícone SVG reutilizável para o Enquadra."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QPushButton, QWidget

from core.ui.icon_manager import IconManager
from core.ui.theme_manager import refresh_widget_style
from ui.theme.colors import Colors


class IconButton(QPushButton):
    """
    Botão acessível (>= 32x32 px) baseado em SVG Lucide local, com suporte a
    cor, tamanho, estado ativo, borda, tema escuro/claro e tooltip.
    """

    def __init__(
        self,
        icon_name: str,
        tooltip: str = "",
        icon_size: int = 17,
        button_size: int = 34,
        color: str = Colors.TEXT_SECONDARY,
        hover_color: str = Colors.TEXT_PRIMARY,
        active_color: str = Colors.PRIMARY,
        bordered: bool = False,
        dark: bool = False,
        checkable: bool = False,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("IconButton")
        self._icon_name = icon_name
        self._icon_size = icon_size
        self._color = color
        self._hover_color = hover_color
        self._active_color = active_color
        self._hovered = False

        self.setCheckable(checkable)
        self.setFixedSize(max(32, button_size), max(32, button_size))
        self.setIconSize(QSize(icon_size, icon_size))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        if tooltip:
            self.setToolTip(tooltip)

        self.setProperty("bordered", "true" if bordered else "false")
        self.setProperty("dark", "true" if dark else "false")
        self.setProperty("active", "false")
        self._refresh_icon()
        refresh_widget_style(self)

        if checkable:
            self.toggled.connect(self.set_active)

    def set_icon_name(self, icon_name: str) -> None:
        self._icon_name = icon_name
        self._refresh_icon()

    def set_colors(
        self,
        color: str | None = None,
        hover_color: str | None = None,
        active_color: str | None = None,
    ) -> None:
        if color is not None:
            self._color = color
        if hover_color is not None:
            self._hover_color = hover_color
        if active_color is not None:
            self._active_color = active_color
        self._refresh_icon()

    def set_active(self, active: bool) -> None:
        self.setProperty("active", "true" if active else "false")
        if self.isCheckable() and self.isChecked() != active:
            self.blockSignals(True)
            self.setChecked(active)
            self.blockSignals(False)
        self._refresh_icon()
        refresh_widget_style(self)

    def is_active(self) -> bool:
        return self.property("active") == "true"

    def _current_tint(self) -> str:
        if not self.isEnabled():
            return Colors.TEXT_DISABLED
        if self.is_active():
            return self._active_color
        if self._hovered:
            return self._hover_color
        return self._color

    def _refresh_icon(self) -> None:
        self.setIcon(IconManager.icon(self._icon_name, color=self._current_tint(), size=self._icon_size))

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        self._refresh_icon()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._refresh_icon()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._refresh_icon()
        super().leaveEvent(event)
