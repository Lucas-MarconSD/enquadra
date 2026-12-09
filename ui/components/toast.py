"""Notificações não bloqueantes (Toast) com animação suave."""
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from core.ui.icon_manager import IconManager
from ui.components.icon_button import IconButton
from ui.theme.colors import Colors


class ToastNotification(QFrame):
    """Notificação discreta exibida no canto inferior direito do workspace."""

    def __init__(
        self,
        title: str,
        message: str = "",
        kind: str = "info",  # info | success | warning | error
        duration_ms: int = 4200,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("ToastNotification")
        self.setMinimumWidth(280)
        self.setMaximumWidth(360)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 11, 10, 11)
        layout.setSpacing(10)

        icon_map = {
            "success": ("check", Colors.QUALITY_IDEAL),
            "warning": ("alert-triangle", Colors.QUALITY_ATTENTION),
            "error": ("x-circle", Colors.QUALITY_CRITICAL),
            "info": ("info", Colors.LIME),
        }
        icon_name, tint = icon_map.get(kind, ("info", Colors.LIME))

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(20, 20)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setPixmap(IconManager.render_svg_pixmap(icon_name, color=tint, size=17))

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

        lbl_title = QLabel(title)
        lbl_title.setObjectName("ToastTitle")
        lbl_title.setTextFormat(Qt.TextFormat.PlainText)
        text_col.addWidget(lbl_title)

        if message:
            lbl_msg = QLabel(message)
            lbl_msg.setObjectName("ToastMessage")
            lbl_msg.setTextFormat(Qt.TextFormat.PlainText)
            lbl_msg.setWordWrap(True)
            text_col.addWidget(lbl_msg)

        btn_close = IconButton(
            "x",
            tooltip="Fechar aviso",
            icon_size=14,
            button_size=32,
            color=Colors.NAV_TEXT,
            hover_color="#FFFFFF",
            dark=True,
        )
        btn_close.clicked.connect(self.dismiss)

        layout.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(text_col, 1)
        layout.addWidget(btn_close, 0, Qt.AlignmentFlag.AlignTop)

        self._opacity = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity)
        self._fade = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade.setDuration(150)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)
        if duration_ms > 0:
            self._timer.start(duration_ms)

    def show_animated(self) -> None:
        self.adjustSize()
        self.show()
        self.raise_()
        self._fade.stop()
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()

    def dismiss(self) -> None:
        self._timer.stop()
        self._fade.stop()
        self._fade.setStartValue(self._opacity.opacity())
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self.deleteLater)
        self._fade.start()


class ToastManager:
    """Posiciona notificações sem bloquear o fluxo de trabalho."""

    def __init__(self, host: QWidget):
        self._host = host
        self._active: ToastNotification | None = None

    def show(self, title: str, message: str = "", kind: str = "info", duration_ms: int = 4200) -> None:
        if self._active is not None:
            try:
                self._active.deleteLater()
            except RuntimeError:
                pass
            self._active = None

        toast = ToastNotification(title, message, kind=kind, duration_ms=duration_ms, parent=self._host)
        self._active = toast
        toast.destroyed.connect(lambda: self._clear_ref(toast))
        toast.adjustSize()
        self.reposition()
        toast.show_animated()

    def _clear_ref(self, toast: ToastNotification) -> None:
        if self._active is toast:
            self._active = None

    def reposition(self) -> None:
        if self._active is None or not self._host:
            return
        self._active.adjustSize()
        margin = 20
        x = max(margin, self._host.width() - self._active.width() - margin)
        y = max(margin, self._host.height() - self._active.height() - margin)
        self._active.move(x, y)
