"""Faixa informativa da análise de qualidade para impressão."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core.ui.icon_manager import IconManager
from core.ui.theme_manager import refresh_widget_style
from ui.theme.colors import Colors


class QualityBanner(QFrame):
    """
    Faixa informativa de 55 px exibindo o resumo da análise automática de qualidade
    com botão textual à direita ('Revisar agora →').
    """

    review_clicked = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("QualityBanner")
        self.setFixedHeight(56)
        self.setProperty("quality", "ideal")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(12)

        self.icon_box = QLabel()
        self.icon_box.setObjectName("BannerIconBox")
        self.icon_box.setFixedSize(34, 34)
        self.icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_box.setPixmap(
            IconManager.render_svg_pixmap("sparkles", color=Colors.PRIMARY, size=17)
        )

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)

        self.lbl_title = QLabel("Análise para impressão concluída")
        self.lbl_title.setObjectName("BannerTitle")

        self.lbl_desc = QLabel("Abra uma pasta para analisar a resolução e o enquadramento das fotografias.")
        self.lbl_desc.setObjectName("BannerText")

        text_col.addWidget(self.lbl_title)
        text_col.addWidget(self.lbl_desc)

        self.btn_review = QPushButton("Revisar agora")
        self.btn_review.setObjectName("BannerAction")
        self.btn_review.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_review.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.btn_review.setIcon(IconManager.icon("arrow-right", color=Colors.PRIMARY, size=14))
        self.btn_review.setIconSize(QSize(14, 14))
        self.btn_review.clicked.connect(self.review_clicked)

        layout.addWidget(self.icon_box)
        layout.addLayout(text_col, 1)
        layout.addWidget(self.btn_review)

    def update_summary(
        self,
        total: int,
        ideal: int,
        attention: int,
        critical: int,
        format_str: str,
        dpi: int,
        is_analyzing: bool = False,
    ) -> None:
        if is_analyzing:
            self.setProperty("quality", "ideal")
            self.lbl_title.setText("Analisando fotografias para impressão...")
            self.lbl_desc.setText(f"Avaliando rostos, composição e resolução para {format_str} em {dpi} DPI.")
            self.btn_review.setVisible(False)
            refresh_widget_style(self)
            return

        if total == 0:
            self.setProperty("quality", "ideal")
            self.lbl_title.setText("Pronto para analisar seu lote")
            self.lbl_desc.setText(f"Formato alvo configurado: {format_str} em {dpi} DPI.")
            self.btn_review.setVisible(False)
            refresh_widget_style(self)
            return

        warn_total = attention + critical
        if critical > 0 and ideal == 0:
            self.setProperty("quality", "critical")
        elif warn_total > 0:
            self.setProperty("quality", "attention" if attention >= critical else "critical")
        else:
            self.setProperty("quality", "ideal")

        if warn_total > 0:
            self.lbl_title.setText("Análise para impressão concluída")
            self.lbl_desc.setText(
                f"{ideal} fotos estão prontas para {format_str} em {dpi} DPI. "
                f"Revise {warn_total} imagem(ns) com atenção."
            )
            self.btn_review.setText("Revisar agora")
            self.btn_review.setVisible(True)
        else:
            self.lbl_title.setText("Análise para impressão concluída")
            self.lbl_desc.setText(
                f"Todas as {ideal} fotos estão prontas para {format_str} em {dpi} DPI."
            )
            self.btn_review.setText("Reenquadrar auto")
            self.btn_review.setVisible(True)

        refresh_widget_style(self)
