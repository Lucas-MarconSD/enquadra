"""Botões e cartões reutilizáveis do Enquadra."""
from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.ui.icon_manager import IconManager
from core.ui.theme_manager import refresh_widget_style
from ui.components.icon_button import IconButton
from ui.theme.colors import Colors
from ui.theme.typography import Typography


class PrimaryButton(QPushButton):
    """Botão principal verde floresta (#173F32) com suporte a ícone inicial ou seta à direita."""

    def __init__(
        self,
        text: str,
        icon_name: str = "",
        trailing_icon: str = "",
        height: int = 36,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("PrimaryButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFont(Typography.button(12))
        self.setFixedHeight(height)

        self._trailing_icon = trailing_icon
        self._leading_icon = icon_name
        self._raw_text = text

        if trailing_icon:
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            self.setIcon(IconManager.icon(trailing_icon, color="#FFFFFF", size=15))
            self.setIconSize(QSize(15, 15))
        elif icon_name:
            self.setIcon(IconManager.icon(icon_name, color="#FFFFFF", size=15))
            self.setIconSize(QSize(15, 15))

        self.setText(text)
        refresh_widget_style(self)

    def set_danger(self, danger: bool) -> None:
        self.setProperty("danger", "true" if danger else "false")
        refresh_widget_style(self)


class SecondaryButton(QPushButton):
    """Botão secundário claro com borda #E4E8E5."""

    def __init__(
        self,
        text: str,
        icon_name: str = "",
        height: int = 36,
        parent: QWidget | None = None,
    ):
        super().__init__(text, parent)
        self.setObjectName("SecondaryButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFont(Typography.button(12))
        self.setFixedHeight(height)
        if icon_name:
            self.setIcon(IconManager.icon(icon_name, color=Colors.TEXT_PRIMARY, size=15))
            self.setIconSize(QSize(15, 15))
        refresh_widget_style(self)


class TextActionButton(QPushButton):
    """Botão textual discreto para ações contextuais."""

    def __init__(self, text: str, parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setObjectName("TextActionButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFont(Typography.button(12))
        refresh_widget_style(self)


class SidebarItem(QPushButton):
    """
    Item da navegação principal esquerda:
    - Altura: 42 px, padding horizontal 12 px, raio 8 px.
    - Faixa vertical verde-lima (#D3E7B3) quando ativo (#244A3E).
    - Contador opcional alinhado à direita (ex.: Exportações).
    """

    def __init__(
        self,
        key: str,
        label: str,
        icon_name: str,
        show_counter: bool = False,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.key = key
        self._label_text = label
        self._icon_name = icon_name
        self._active = False
        self._hovered = False

        self.setObjectName("SidebarItem")
        self.setFixedHeight(42)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setProperty("active", "false")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(12)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(18, 18)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.text_label = QLabel(label)
        self.text_label.setFont(Typography.body(13, weight=self.font().weight()))
        self.text_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        layout.addWidget(self.icon_label)
        layout.addWidget(self.text_label, 1)

        self.counter_badge: QLabel | None = None
        if show_counter:
            self.counter_badge = QLabel("0")
            self.counter_badge.setObjectName("SidebarCounterBadge")
            self.counter_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.counter_badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.counter_badge.setVisible(False)
            layout.addWidget(self.counter_badge)

        self._sync_visuals()

    def set_active(self, active: bool) -> None:
        self._active = active
        self.setProperty("active", "true" if active else "false")
        self._sync_visuals()
        refresh_widget_style(self)

    def set_count(self, count: int) -> None:
        if self.counter_badge is not None:
            self.counter_badge.setText(str(max(0, int(count))))
            self.counter_badge.setVisible(count > 0)

    def _sync_visuals(self) -> None:
        tint = "#FFFFFF" if (self._active or self._hovered) else Colors.NAV_TEXT
        self.icon_label.setPixmap(IconManager.render_svg_pixmap(self._icon_name, color=tint, size=17))
        self.text_label.setStyleSheet(f"color: {tint}; background: transparent; font-weight: {'600' if self._active else '500'};")

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._sync_visuals()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._sync_visuals()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._active:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            # Pequena linha vertical verde-lima no lado esquerdo
            path = QPainterPath()
            bar_h = 20.0
            y = (self.height() - bar_h) / 2.0
            path.addRoundedRect(QRectF(2.0, y, 3.0, bar_h), 1.5, 1.5)
            painter.fillPath(path, QColor(Colors.LIME))


class SessionCard(QFrame):
    """Card compacto na barra lateral exibindo a sessão ativa."""

    clicked = Signal()
    menu_requested = Signal(object)  # QWidget anchor

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("SessionCard")
        self.setFixedHeight(50)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 7, 6, 7)
        layout.setSpacing(9)

        self.folder_badge = QLabel()
        self.folder_badge.setObjectName("SessionFolderBadge")
        self.folder_badge.setFixedSize(32, 32)
        self.folder_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.folder_badge.setPixmap(IconManager.render_svg_pixmap("folder", color=Colors.LIME, size=16))

        info_col = QVBoxLayout()
        info_col.setContentsMargins(0, 0, 0, 0)
        info_col.setSpacing(1)

        self.lbl_name = QLabel("Nenhuma sessão")
        self.lbl_name.setObjectName("SessionTitle")
        self.lbl_name.setTextFormat(Qt.TextFormat.PlainText)

        self.lbl_meta = QLabel("Abra uma pasta")
        self.lbl_meta.setObjectName("SessionSubtitle")
        self.lbl_meta.setTextFormat(Qt.TextFormat.PlainText)

        info_col.addWidget(self.lbl_name)
        info_col.addWidget(self.lbl_meta)

        self.btn_more = IconButton(
            "more-horizontal",
            tooltip="Opções da sessão",
            icon_size=15,
            button_size=32,
            color=Colors.NAV_TEXT,
            hover_color="#FFFFFF",
            dark=True,
        )
        self.btn_more.clicked.connect(lambda: self.menu_requested.emit(self.btn_more))

        layout.addWidget(self.folder_badge)
        layout.addLayout(info_col, 1)
        layout.addWidget(self.btn_more)

    def set_session(self, name: str | None, meta: str) -> None:
        display_name = name or "Nenhuma sessão"
        fm = self.lbl_name.fontMetrics()
        self.lbl_name.setText(fm.elidedText(display_name, Qt.TextElideMode.ElideRight, 118))
        self.lbl_name.setToolTip(display_name)
        self.lbl_meta.setText(meta)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)
