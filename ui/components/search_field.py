"""Campo de busca com atalho visual Ctrl+K e debounce."""
import sys

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QWidget

from core.ui.icon_manager import IconManager
from core.ui.theme_manager import refresh_widget_style
from ui.components.icon_button import IconButton
from ui.theme.colors import Colors


class SearchField(QFrame):
    """Campo de pesquisa discreto (205 px, altura 36 px) com atalho Ctrl K / ⌘ K."""

    search_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("SearchFieldFrame")
        self.setFixedHeight(36)
        self.setMinimumWidth(205)
        self.setMaximumWidth(260)
        self.setProperty("focused", "false")

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(120)
        self._debounce.timeout.connect(lambda: self.search_changed.emit(self.input.text().strip()))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 8, 0)
        layout.setSpacing(6)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(16, 16)
        self.icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_lbl.setPixmap(IconManager.render_svg_pixmap("search", color=Colors.TEXT_MUTED, size=15))

        self.input = QLineEdit()
        self.input.setObjectName("SearchInput")
        self.input.setPlaceholderText("Buscar por nome...")
        self.input.textChanged.connect(self._on_text_changed)
        self.input.installEventFilter(self)

        self.btn_clear = IconButton(
            "x",
            tooltip="Limpar busca",
            icon_size=13,
            button_size=32,
            color=Colors.TEXT_MUTED,
            hover_color=Colors.TEXT_PRIMARY,
        )
        self.btn_clear.setFixedSize(22, 22)
        self.btn_clear.setVisible(False)
        self.btn_clear.clicked.connect(self.clear_search)

        shortcut_txt = "⌘ K" if sys.platform == "darwin" else "Ctrl K"
        self.shortcut_lbl = QLabel(shortcut_txt)
        self.shortcut_lbl.setObjectName("ShortcutChip")

        layout.addWidget(self.icon_lbl)
        layout.addWidget(self.input, 1)
        layout.addWidget(self.btn_clear)
        layout.addWidget(self.shortcut_lbl)

    def focus_input(self) -> None:
        self.input.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.input.selectAll()

    def clear_search(self) -> None:
        self.input.clear()
        self._debounce.stop()
        self.search_changed.emit("")

    def text(self) -> str:
        return self.input.text().strip()

    def _on_text_changed(self, value: str) -> None:
        has_text = bool(value.strip())
        self.btn_clear.setVisible(has_text)
        self.shortcut_lbl.setVisible(not has_text)
        self._debounce.start()

    def eventFilter(self, obj, event) -> bool:
        if obj is self.input:
            if event.type() == event.Type.FocusIn:
                self.setProperty("focused", "true")
                refresh_widget_style(self)
            elif event.type() == event.Type.FocusOut:
                self.setProperty("focused", "false")
                refresh_widget_style(self)
        return super().eventFilter(obj, event)
