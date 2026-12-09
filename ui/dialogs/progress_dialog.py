"""Modal de progresso de exportação em lote com arquivo atual, ETA e cancelamento seguro."""
import os

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from core.ui.icon_manager import IconManager
from ui.components.buttons import PrimaryButton, SecondaryButton
from ui.theme.colors import Colors
from ui.theme.typography import Typography


class ExportProgressDialog(QDialog):
    """Exibe progresso em tempo real sem bloquear a thread principal."""

    cancel_requested = Signal()

    def __init__(self, total_count: int, output_dir: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._total = max(1, int(total_count))
        self._output_dir = output_dir
        self._finished = False

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        if parent is not None:
            self.setGeometry(parent.geometry())
        else:
            self.resize(900, 680)

        self._setup_ui()

    def _setup_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.card = QFrame(self)
        self.card.setObjectName("ModalCard")
        self.card.setFixedWidth(404)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 12)
        shadow.setColor(QColor(17, 46, 37, 72))
        self.card.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(27, 26, 27, 26)
        layout.setSpacing(14)

        self.icon_tile = QLabel()
        self.icon_tile.setObjectName("ModalIconTile")
        self.icon_tile.setFixedSize(42, 42)
        self.icon_tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_tile.setPixmap(IconManager.render_svg_pixmap("download", color=Colors.PRIMARY, size=20))

        self.lbl_title = QLabel("Exportando fotografias...")
        self.lbl_title.setFont(Typography.panel_title(19))

        self.lbl_file = QLabel("Preparando imagens para impressão...")
        self.lbl_file.setFont(Typography.meta(11))
        self.lbl_file.setTextFormat(Qt.TextFormat.PlainText)
        self.lbl_file.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")

        self.progress = QProgressBar()
        self.progress.setObjectName("PaginationProgress")
        self.progress.setRange(0, self._total)
        self.progress.setValue(0)
        self.progress.setFixedHeight(8)
        self.progress.setStyleSheet(
            "QProgressBar { background: #EDF0EE; border-radius: 4px; max-height: 8px; min-height: 8px; }"
            "QProgressBar::chunk { background: #247A58; border-radius: 4px; }"
        )

        meta_row = QHBoxLayout()
        self.lbl_count = QLabel(f"0 de {self._total} processadas")
        self.lbl_count.setFont(Typography.meta(11))
        self.lbl_count.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")

        eta_wrap = QHBoxLayout()
        eta_wrap.setSpacing(4)
        clock_lbl = QLabel()
        clock_lbl.setFixedSize(13, 13)
        clock_lbl.setPixmap(IconManager.render_svg_pixmap("clock", color=Colors.TEXT_MUTED, size=12))
        self.lbl_eta = QLabel("Calculando ETA...")
        self.lbl_eta.setFont(Typography.meta(11))
        self.lbl_eta.setStyleSheet(f"color: {Colors.TEXT_MUTED}; background: transparent;")
        eta_wrap.addWidget(clock_lbl)
        eta_wrap.addWidget(self.lbl_eta)

        meta_row.addWidget(self.lbl_count)
        meta_row.addStretch(1)
        meta_row.addLayout(eta_wrap)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.btn_cancel = SecondaryButton("Cancelar", height=38)
        self.btn_cancel.clicked.connect(self._confirm_cancel)

        self.btn_open_folder = PrimaryButton("Abrir pasta", icon_name="folder-open", height=38)
        self.btn_open_folder.setVisible(False)
        self.btn_open_folder.clicked.connect(self._open_destination)

        self.btn_done = SecondaryButton("Concluir", height=38)
        self.btn_done.setVisible(False)
        self.btn_done.clicked.connect(self.accept)

        btn_row.addWidget(self.btn_cancel, 1)
        btn_row.addWidget(self.btn_open_folder, 1)
        btn_row.addWidget(self.btn_done)

        layout.addWidget(self.icon_tile)
        layout.addWidget(self.lbl_title)
        layout.addWidget(self.lbl_file)
        layout.addWidget(self.progress)
        layout.addLayout(meta_row)
        layout.addSpacing(4)
        layout.addLayout(btn_row)
        outer.addWidget(self.card)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(17, 46, 37, 122))

    def set_current_file(self, filename: str) -> None:
        self.lbl_file.setText(f"Processando: {filename}")

    def update_progress(self, current: int, total: int, eta: str) -> None:
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(current)
        self.lbl_count.setText(f"{current} de {total} processadas")
        self.lbl_eta.setText(f"Restante: {eta}" if eta else "Finalizando...")

    def mark_finished(self, success: int, errors: int) -> None:
        self._finished = True
        self.btn_cancel.setVisible(False)
        self.btn_open_folder.setVisible(True)
        self.btn_done.setVisible(True)

        if errors > 0:
            self.icon_tile.setPixmap(
                IconManager.render_svg_pixmap("alert-triangle", color=Colors.QUALITY_ATTENTION_TEXT, size=20)
            )
            self.lbl_title.setText("Exportação concluída com avisos")
            self.lbl_file.setText(
                f"{success} fotografia(s) exportada(s) e {errors} erro(s). Consulte os logs para detalhes."
            )
        else:
            self.icon_tile.setPixmap(IconManager.render_svg_pixmap("check", color=Colors.CONFIRM_GREEN, size=20))
            self.lbl_title.setText("Exportação concluída")
            self.lbl_file.setText(f"{success} fotografia(s) salvas sem alterar os originais.")
        self.lbl_eta.setText("Concluído")

    def _confirm_cancel(self) -> None:
        if self._finished:
            self.reject()
            return
        res = QMessageBox.question(
            self,
            "Cancelar exportação",
            "Deseja cancelar a exportação em andamento? Os arquivos já concluídos serão mantidos.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if res == QMessageBox.StandardButton.Yes:
            self.btn_cancel.setEnabled(False)
            self.btn_cancel.setText("Cancelando...")
            self.cancel_requested.emit()

    def _open_destination(self) -> None:
        if os.path.exists(self._output_dir):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._output_dir))
        self.accept()
