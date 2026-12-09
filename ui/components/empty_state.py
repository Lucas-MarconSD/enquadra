"""Componente de estado vazio discreto para sessões sem fotos ou buscas vazias."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from core.ui.icon_manager import IconManager
from ui.components.buttons import PrimaryButton, SecondaryButton
from ui.theme.colors import Colors
from ui.theme.typography import Typography


class EmptyState(QFrame):
    """Cartão centralizado exibindo ícone, título, descrição e ação principal."""

    action_triggered = Signal()

    def __init__(
        self,
        icon_name: str = "image",
        title: str = "Nenhuma fotografia carregada",
        subtitle: str = "Abra uma pasta ou arraste imagens para iniciar a análise de impressão.",
        action_text: str = "Abrir pasta",
        primary_action: bool = True,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("EmptyStateCard")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 44, 36, 44)
        outer.setSpacing(10)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.icon_box = QLabel()
        self.icon_box.setFixedSize(48, 48)
        self.icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_box.setStyleSheet(
            f"background-color: {Colors.MINT}; border-radius: 12px;"
        )
        self.icon_box.setPixmap(
            IconManager.render_svg_pixmap(icon_name, color=Colors.PRIMARY, size=22)
        )

        self.lbl_title = QLabel(title)
        self.lbl_title.setFont(Typography.panel_title(17))
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_title.setStyleSheet(f"color: {Colors.TEXT_PRIMARY}; background: transparent;")

        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setFont(Typography.body(13))
        self.lbl_sub.setWordWrap(True)
        self.lbl_sub.setMaximumWidth(400)
        self.lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_sub.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")

        if primary_action:
            self.btn_action = PrimaryButton(action_text, icon_name="folder-open")
        else:
            self.btn_action = SecondaryButton(action_text)
        self.btn_action.clicked.connect(self.action_triggered)

        outer.addWidget(self.icon_box, 0, Qt.AlignmentFlag.AlignHCenter)
        outer.addSpacing(4)
        outer.addWidget(self.lbl_title)
        outer.addWidget(self.lbl_sub)
        outer.addSpacing(8)
        outer.addWidget(self.btn_action, 0, Qt.AlignmentFlag.AlignHCenter)

    def configure(self, icon_name: str, title: str, subtitle: str, action_text: str) -> None:
        self.icon_box.setPixmap(
            IconManager.render_svg_pixmap(icon_name, color=Colors.PRIMARY, size=22)
        )
        self.lbl_title.setText(title)
        self.lbl_sub.setText(subtitle)
        self.btn_action.setText(action_text)
