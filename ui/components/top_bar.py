"""Barra superior central (67 px) com breadcrumb e ações globais."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from core.ui.icon_manager import IconManager
from ui.components.buttons import PrimaryButton, SecondaryButton
from ui.components.icon_button import IconButton
from ui.theme.colors import Colors


class TopBar(QFrame):
    """
    Barra superior da área central:
    - Esquerda: Minhas sessões > Nome da sessão
    - Direita: Info, alternar painel de impressão (se recolhido), Abrir pasta, Exportar ->
    """

    sessions_clicked = Signal()
    info_clicked = Signal()
    toggle_inspector_clicked = Signal()
    open_folder_clicked = Signal()
    export_clicked = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setFixedHeight(67)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 24, 0)
        layout.setSpacing(10)

        # Breadcrumb esquerdo
        self.btn_sessions = QPushButton("Minhas sessões")
        self.btn_sessions.setObjectName("BreadcrumbMuted")
        self.btn_sessions.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_sessions.setToolTip("Ver sessões recentes")
        self.btn_sessions.clicked.connect(self.sessions_clicked)

        self.chevron = QLabel()
        self.chevron.setFixedSize(14, 14)
        self.chevron.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.chevron.setPixmap(IconManager.render_svg_pixmap("chevron-right", color=Colors.TEXT_MUTED, size=14))

        self.lbl_session = QLabel("Nenhuma sessão aberta")
        self.lbl_session.setObjectName("BreadcrumbActive")
        self.lbl_session.setTextFormat(Qt.TextFormat.PlainText)

        layout.addWidget(self.btn_sessions)
        layout.addWidget(self.chevron)
        layout.addWidget(self.lbl_session)
        layout.addStretch(1)

        # Ações à direita
        self.btn_inspector = IconButton(
            "panel-right-open",
            tooltip="Mostrar painel de impressão",
            icon_size=16,
            button_size=36,
            color=Colors.TEXT_SECONDARY,
            hover_color=Colors.TEXT_PRIMARY,
            bordered=True,
        )
        self.btn_inspector.setVisible(False)
        self.btn_inspector.clicked.connect(self.toggle_inspector_clicked)

        self.btn_info = IconButton(
            "info",
            tooltip="Informações da sessão e fluxo não destrutivo",
            icon_size=16,
            button_size=36,
            color=Colors.TEXT_SECONDARY,
            hover_color=Colors.TEXT_PRIMARY,
            bordered=True,
        )
        self.btn_info.clicked.connect(self.info_clicked)

        self.btn_open_folder = SecondaryButton("Abrir pasta", icon_name="folder", height=36)
        self.btn_open_folder.setToolTip("Abrir pasta de fotografias (Ctrl+O)")
        self.btn_open_folder.clicked.connect(self.open_folder_clicked)

        self.btn_export = PrimaryButton("Exportar", trailing_icon="arrow-right", height=36)
        self.btn_export.setToolTip("Abrir opções de exportação (Ctrl+E)")
        self.btn_export.clicked.connect(self.export_clicked)

        layout.addWidget(self.btn_inspector)
        layout.addWidget(self.btn_info)
        layout.addWidget(self.btn_open_folder)
        layout.addWidget(self.btn_export)

    def set_session_name(self, name: str | None) -> None:
        display = name or "Nenhuma sessão aberta"
        fm = self.lbl_session.fontMetrics()
        self.lbl_session.setText(fm.elidedText(display, Qt.TextElideMode.ElideRight, 320))
        self.lbl_session.setToolTip(display)

    def set_inspector_visible(self, visible: bool) -> None:
        self.btn_inspector.setVisible(not visible)
