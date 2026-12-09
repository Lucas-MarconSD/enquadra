"""Filtros horizontais por estado de qualidade para a galeria."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from core.ui.theme_manager import refresh_widget_style


class FilterTab(QPushButton):
    """Pílula individual de filtro com nome e contagem."""

    def __init__(self, key: str, label: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.key = key
        self._label = label
        self._count = 0
        self.setObjectName("FilterTab")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setProperty("active", "false")
        self.set_count(0)

    def set_count(self, count: int) -> None:
        self._count = max(0, int(count))
        self.setText(f"{self._label}  {self._count}")

    def set_active(self, active: bool) -> None:
        self.setProperty("active", "true" if active else "false")
        refresh_widget_style(self)


class FilterTabs(QWidget):
    """Conjunto horizontal: Todas, Ideais, Atenção, Críticas."""

    filter_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self._tabs: dict[str, FilterTab] = {}
        self._current = "all"

        for key, label in (
            ("all", "Todas"),
            ("ideal", "Ideais"),
            ("attention", "Atenção"),
            ("critical", "Críticas"),
        ):
            tab = FilterTab(key, label, parent=self)
            tab.clicked.connect(lambda _checked=False, k=key: self.set_active_filter(k))
            self._tabs[key] = tab
            layout.addWidget(tab)

        self._tabs["all"].set_active(True)

    def current_filter(self) -> str:
        return self._current

    def set_active_filter(self, key: str, emit: bool = True) -> None:
        if key not in self._tabs:
            return
        changed = self._current != key
        self._current = key
        for tab_key, tab in self._tabs.items():
            tab.set_active(tab_key == key)
        if emit and changed:
            self.filter_changed.emit(key)

    def update_counts(self, total: int, ideal: int, attention: int, critical: int) -> None:
        self._tabs["all"].set_count(total)
        self._tabs["ideal"].set_count(ideal)
        self._tabs["attention"].set_count(attention)
        self._tabs["critical"].set_count(critical)
