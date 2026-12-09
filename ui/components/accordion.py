"""Seção retrátil animada (170 ms) para o painel lateral de propriedades."""
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.ui.icon_manager import IconManager
from ui.theme.colors import Colors
from ui.theme.typography import Typography


class AccordionSection(QFrame):
    """Acordeão leve com seta Lucide rotacionável e transição suave."""

    def __init__(
        self,
        title: str,
        expanded: bool = False,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("AccordionSection")
        self._expanded = expanded

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 4, 0, 4)
        root.setSpacing(0)

        self.header_btn = QPushButton()
        self.header_btn.setObjectName("AccordionHeader")
        self.header_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header_btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.header_btn.clicked.connect(self.toggle)

        header_layout = QHBoxLayout(self.header_btn)
        header_layout.setContentsMargins(2, 8, 2, 8)
        header_layout.setSpacing(8)

        self.lbl_title = QLabel(title)
        self.lbl_title.setFont(Typography.button(12))
        self.lbl_title.setStyleSheet(f"color: {Colors.TEXT_PRIMARY}; background: transparent;")
        self.lbl_title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.lbl_chevron = QLabel()
        self.lbl_chevron.setFixedSize(16, 16)
        self.lbl_chevron.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_chevron.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        header_layout.addWidget(self.lbl_title, 1)
        header_layout.addWidget(self.lbl_chevron)
        root.addWidget(self.header_btn)

        self.content_container = QWidget()
        self.content_container.setMaximumHeight(16777215 if expanded else 0)
        self.content_layout = QVBoxLayout(self.content_container)
        self.content_layout.setContentsMargins(2, 4, 2, 10)
        self.content_layout.setSpacing(8)
        root.addWidget(self.content_container)

        self._anim = QPropertyAnimation(self.content_container, b"maximumHeight", self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._sync_chevron()

    def set_content_widget(self, widget: QWidget) -> None:
        self.content_layout.addWidget(widget)
        if not self._expanded:
            self.content_container.setMaximumHeight(0)

    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool, animate: bool = True) -> None:
        if self._expanded == expanded:
            return
        self._expanded = expanded
        self._sync_chevron()

        target_h = max(0, self.content_container.sizeHint().height())
        if not animate:
            self.content_container.setMaximumHeight(16777215 if expanded else 0)
            return

        self._anim.stop()
        if expanded:
            self._anim.setStartValue(0)
            self._anim.setEndValue(max(target_h, 40))
            self._anim.finished.connect(self._release_height_limit)
        else:
            try:
                self._anim.finished.disconnect(self._release_height_limit)
            except RuntimeError:
                pass
            self._anim.setStartValue(self.content_container.height())
            self._anim.setEndValue(0)
        self._anim.start()

    def _release_height_limit(self) -> None:
        if self._expanded:
            self.content_container.setMaximumHeight(16777215)
        try:
            self._anim.finished.disconnect(self._release_height_limit)
        except RuntimeError:
            pass

    def toggle(self) -> None:
        self.set_expanded(not self._expanded, animate=True)

    def _sync_chevron(self) -> None:
        icon_name = "chevron-down" if self._expanded else "chevron-right"
        self.lbl_chevron.setPixmap(
            IconManager.render_svg_pixmap(icon_name, color=Colors.TEXT_SECONDARY, size=15)
        )
