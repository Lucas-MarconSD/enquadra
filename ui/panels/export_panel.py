"""Painel central da aba Exportações: acompanhamento e histórico da sessão."""
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.ui.icon_manager import IconManager
from ui.components.buttons import PrimaryButton, SecondaryButton
from ui.components.empty_state import EmptyState
from ui.theme.colors import Colors
from ui.theme.typography import Typography


class ExportsPanel(QWidget):
    """Lista exportações realizadas na sessão atual com atalho para abrir o destino."""

    start_export_clicked = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("CentralWorkspace")
        self._records: list[dict] = []
        self._setup_ui()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 24)
        root.setSpacing(18)

        header = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(4)
        title = QLabel("Exportações")
        title.setObjectName("HeroTitle")
        title.setFont(Typography.hero_title(25))
        sub = QLabel("Lotes processados nesta sessão com dimensões físicas e perfis aplicados.")
        sub.setObjectName("GallerySubtitle")
        col.addWidget(title)
        col.addWidget(sub)

        btn_new = PrimaryButton("Nova exportação", trailing_icon="arrow-right", height=36)
        btn_new.clicked.connect(self.start_export_clicked)

        header.addLayout(col, 1)
        header.addWidget(btn_new, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        self.empty = EmptyState(
            icon_name="download",
            title="Nenhuma exportação concluída ainda",
            subtitle="Selecione fotografias na galeria e clique em Exportar para gerar arquivos prontos para impressão.",
            action_text="Configurar exportação",
            parent=self,
        )
        self.empty.action_triggered.connect(self.start_export_clicked)
        root.addWidget(self.empty, 1)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setVisible(False)

        self.list_host = QWidget()
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(10)
        self.list_layout.addStretch(1)

        self.scroll.setWidget(self.list_host)
        root.addWidget(self.scroll, 1)

    def add_export_record(
        self,
        timestamp: str,
        mode_label: str,
        success_count: int,
        error_count: int,
        output_dir: str,
        details: str,
    ) -> None:
        self._records.insert(
            0,
            {
                "timestamp": timestamp,
                "mode": mode_label,
                "success": success_count,
                "errors": error_count,
                "output_dir": output_dir,
                "details": details,
            },
        )
        self._rebuild_cards()

    def clear_records(self) -> None:
        self._records.clear()
        self._rebuild_cards()

    def count(self) -> int:
        return len(self._records)

    def _rebuild_cards(self) -> None:
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        has_items = len(self._records) > 0
        self.empty.setVisible(not has_items)
        self.scroll.setVisible(has_items)

        for rec in self._records:
            card = QFrame()
            card.setStyleSheet(
                f"background-color: {Colors.BG_PANEL}; border: 1px solid {Colors.BORDER_MAIN}; border-radius: 10px;"
            )
            row = QHBoxLayout(card)
            row.setContentsMargins(16, 14, 16, 14)
            row.setSpacing(12)

            ico = QLabel()
            ico.setFixedSize(36, 36)
            ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
            has_err = rec["errors"] > 0
            ico.setStyleSheet(
                f"background-color: {Colors.QUALITY_ATTENTION_BG if has_err else Colors.MINT}; border-radius: 9px;"
            )
            ico.setPixmap(
                IconManager.render_svg_pixmap(
                    "alert-triangle" if has_err else "check",
                    color=Colors.QUALITY_ATTENTION_TEXT if has_err else Colors.CONFIRM_GREEN,
                    size=17,
                )
            )

            info = QVBoxLayout()
            info.setSpacing(2)
            t_lbl = QLabel(
                f"{rec['mode']} · {rec['success']} exportada(s)"
                + (f" ({rec['errors']} erro(s))" if rec["errors"] else "")
            )
            t_lbl.setFont(Typography.button(13))
            t_lbl.setTextFormat(Qt.TextFormat.PlainText)

            d_lbl = QLabel(f"{rec['timestamp']}  ·  {rec['details']}  ·  {rec['output_dir']}")
            d_lbl.setFont(Typography.meta(11))
            d_lbl.setTextFormat(Qt.TextFormat.PlainText)
            d_lbl.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")

            info.addWidget(t_lbl)
            info.addWidget(d_lbl)

            btn_open = SecondaryButton("Abrir pasta", icon_name="folder-open", height=32)
            out_dir = rec["output_dir"]
            btn_open.clicked.connect(
                lambda _c=False, p=out_dir: os.path.exists(p)
                and QDesktopServices.openUrl(QUrl.fromLocalFile(p))
            )

            row.addWidget(ico)
            row.addLayout(info, 1)
            row.addWidget(btn_open)
            self.list_layout.insertWidget(self.list_layout.count() - 1, card)
