"""Diálogos auxiliares: Minhas sessões, Ajuda/Atalhos e Preferências."""
import sys

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config import constants
from core.session.session_manager import SessionManager
from core.ui.icon_manager import IconManager
from ui.components.buttons import PrimaryButton, SecondaryButton
from ui.components.icon_button import IconButton
from ui.theme.colors import Colors
from ui.theme.typography import Typography


class SessionDialog(QDialog):
    """Lista e alterna entre sessões recentes sem tocar nas pastas originais."""

    session_chosen = Signal(str)
    open_folder_requested = Signal()

    def __init__(self, session_manager: SessionManager, parent: QWidget | None = None):
        super().__init__(parent)
        self.session_manager = session_manager
        self.setWindowTitle("Minhas sessões · Enquadra")
        self.resize(520, 460)
        self.setStyleSheet(f"background-color: {Colors.BG_PANEL}; color: {Colors.TEXT_PRIMARY};")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        hdr = QHBoxLayout()
        title = QLabel("Minhas sessões")
        title.setFont(Typography.panel_title(18))
        btn_open = PrimaryButton("Abrir nova pasta", icon_name="folder-open", height=34)
        btn_open.clicked.connect(self._on_open_new)
        hdr.addWidget(title, 1)
        hdr.addWidget(btn_open)
        layout.addLayout(hdr)

        sub = QLabel("Alternar ou remover uma sessão da lista não altera suas fotografias originais.")
        sub.setFont(Typography.meta(11))
        sub.setStyleSheet(f"color: {Colors.TEXT_SECONDARY};")
        layout.addWidget(sub)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.list_host = QWidget()
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(8)
        scroll.setWidget(self.list_host)
        layout.addWidget(scroll, 1)

        self._rebuild()

    def _on_open_new(self) -> None:
        self.accept()
        self.open_folder_requested.emit()

    def _rebuild(self) -> None:
        while self.list_layout.count():
            it = self.list_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        sessions = self.session_manager.get_recent_sessions()
        if not sessions:
            lbl = QLabel("Nenhuma sessão recente registrada.")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(f"color: {Colors.TEXT_MUTED}; padding: 32px;")
            self.list_layout.addWidget(lbl)
        else:
            for sess in sessions:
                card = QFrame()
                is_active = (
                    self.session_manager.active_session
                    and self.session_manager.active_session.session_id == sess.session_id
                )
                card.setStyleSheet(
                    f"background-color: {Colors.MINT if is_active else Colors.BG_CENTRAL}; "
                    f"border: 1px solid {Colors.CONFIRM_GREEN if is_active else Colors.BORDER_MAIN}; border-radius: 9px;"
                )
                row = QHBoxLayout(card)
                row.setContentsMargins(12, 10, 10, 10)
                row.setSpacing(10)

                ico = QLabel()
                ico.setFixedSize(30, 30)
                ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
                ico.setPixmap(IconManager.render_svg_pixmap("folder", color=Colors.PRIMARY, size=16))

                col = QVBoxLayout()
                col.setSpacing(1)
                n_lbl = QLabel(sess.name)
                n_lbl.setFont(Typography.button(13))
                n_lbl.setTextFormat(Qt.TextFormat.PlainText)
                p_lbl = QLabel(sess.root_path)
                p_lbl.setFont(Typography.meta(10))
                p_lbl.setTextFormat(Qt.TextFormat.PlainText)
                p_lbl.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")
                col.addWidget(n_lbl)
                col.addWidget(p_lbl)

                btn_use = SecondaryButton("Abrir" if not is_active else "Ativa", height=30)
                btn_use.setEnabled(not is_active)
                btn_use.clicked.connect(lambda _c=False, p=sess.root_path: self._choose(p))

                btn_del = IconButton(
                    "trash-2",
                    tooltip="Remover do histórico",
                    icon_size=14,
                    button_size=32,
                    color=Colors.TEXT_MUTED,
                    hover_color=Colors.QUALITY_CRITICAL_TEXT,
                )
                btn_del.clicked.connect(lambda _c=False, sid=sess.session_id: self._remove(sid))

                row.addWidget(ico)
                row.addLayout(col, 1)
                row.addWidget(btn_use)
                row.addWidget(btn_del)
                self.list_layout.addWidget(card)
        self.list_layout.addStretch(1)

    def _choose(self, root_path: str) -> None:
        self.accept()
        self.session_chosen.emit(root_path)

    def _remove(self, session_id: str) -> None:
        self.session_manager.remove_session(session_id)
        self._rebuild()


class ShortcutsDialog(QDialog):
    """Referência rápida de atalhos e regras de segurança não destrutiva."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Ajuda e Atalhos · Enquadra")
        self.resize(460, 440)
        self.setStyleSheet(f"background-color: {Colors.BG_PANEL}; color: {Colors.TEXT_PRIMARY};")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        title = QLabel("Atalhos de teclado")
        title.setFont(Typography.panel_title(18))
        layout.addWidget(title)

        mod = "Cmd" if sys.platform == "darwin" else "Ctrl"
        shortcuts = [
            (f"{mod} + O", "Abrir pasta / nova sessão"),
            (f"{mod} + K", "Focar campo de busca"),
            (f"{mod} + A", "Selecionar todas visíveis"),
            (f"{mod} + Shift + A", "Limpar seleção"),
            (f"{mod} + E", "Abrir modal de exportação"),
            ("Enter", "Abrir imagem selecionada em Editar"),
            ("Espaço", "Prévia ampliada em tela cheia"),
            ("Delete", "Remover do catálogo (mantém arquivo original)"),
            ("G / E / L", "Alternar entre Galeria, Editar e Diagramar"),
            ("Esc", "Fechar modal ou limpar foco"),
        ]

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        for row_idx, (keys, desc) in enumerate(shortcuts):
            k_lbl = QLabel(keys)
            k_lbl.setObjectName("ShortcutChip")
            k_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            d_lbl = QLabel(desc)
            d_lbl.setFont(Typography.body(12))
            grid.addWidget(k_lbl, row_idx, 0)
            grid.addWidget(d_lbl, row_idx, 1)
        layout.addLayout(grid)

        note = QFrame()
        note.setStyleSheet(
            f"background-color: {Colors.QUALITY_IDEAL_BG}; border: 1px solid {Colors.QUALITY_IDEAL_BORDER}; border-radius: 9px;"
        )
        n_row = QHBoxLayout(note)
        n_row.setContentsMargins(12, 10, 12, 10)
        n_txt = QLabel(
            "Fluxo 100% não destrutivo: ajustes e recortes ficam salvos apenas no banco "
            "da sessão até a exportação, que sempre cria arquivos novos sem sobrescrever originais."
        )
        n_txt.setWordWrap(True)
        n_txt.setFont(Typography.meta(11))
        n_txt.setStyleSheet(f"color: {Colors.QUALITY_IDEAL_TEXT}; background: transparent;")
        n_row.addWidget(n_txt)
        layout.addWidget(note)

        btn_ok = PrimaryButton("Entendi", height=36)
        btn_ok.clicked.connect(self.accept)
        layout.addWidget(btn_ok, 0, Qt.AlignmentFlag.AlignRight)


class PreferencesDialog(QDialog):
    """Preferências persistentes do aplicativo."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Preferências · Enquadra")
        self.resize(420, 260)
        self.setStyleSheet(f"background-color: {Colors.BG_PANEL}; color: {Colors.TEXT_PRIMARY};")
        self._settings = QSettings(constants.ORGANIZATION_NAME, constants.APP_NAME)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        title = QLabel("Preferências do Enquadra")
        title.setFont(Typography.panel_title(17))
        layout.addWidget(title)

        dpi_row = QHBoxLayout()
        lbl_dpi = QLabel("Resolução padrão de impressão:")
        self.spin_default_dpi = QSpinBox()
        self.spin_default_dpi.setRange(72, 1200)
        self.spin_default_dpi.setSuffix(" DPI")
        self.spin_default_dpi.setValue(int(self._settings.value("enquadra/dpi", 300)))
        dpi_row.addWidget(lbl_dpi, 1)
        dpi_row.addWidget(self.spin_default_dpi)
        layout.addLayout(dpi_row)

        self.chk_auto_vision = QCheckBox("Executar enquadramento inteligente ao abrir pasta")
        self.chk_auto_vision.setChecked(
            str(self._settings.value("enquadra/auto_vision", "true")).lower() == "true"
        )
        layout.addWidget(self.chk_auto_vision)
        layout.addStretch(1)

        btns = QHBoxLayout()
        btn_cancel = SecondaryButton("Cancelar", height=34)
        btn_cancel.clicked.connect(self.reject)
        btn_save = PrimaryButton("Salvar", height=34)
        btn_save.clicked.connect(self._save)
        btns.addStretch(1)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_save)
        layout.addLayout(btns)

    def _save(self) -> None:
        self._settings.setValue("enquadra/dpi", self.spin_default_dpi.value())
        self._settings.setValue(
            "enquadra/auto_vision", "true" if self.chk_auto_vision.isChecked() else "false"
        )
        self.accept()
