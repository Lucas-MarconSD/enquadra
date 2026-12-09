"""Componentes de indicação e análise detalhada de qualidade para impressão."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from core.image_quality.quality_result import QualityLevel, QualityResult
from core.ui.icon_manager import IconManager
from core.ui.theme_manager import refresh_widget_style
from ui.theme.colors import Colors
from ui.theme.typography import Typography


def quality_level_key(level: QualityLevel | str | None) -> str:
    if level == QualityLevel.GOOD or level == "ideal":
        return "ideal"
    if level == QualityLevel.WARNING or level == "attention":
        return "attention"
    if level == QualityLevel.CRITICAL or level == "critical":
        return "critical"
    return "neutral"


class QualityBadge(QFrame):
    """Badge combinando ponto/ícone + rótulo textual (nunca apenas cor)."""

    def __init__(self, quality: str = "ideal", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("QualityBadgePill")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(7, 3, 8, 3)
        layout.setSpacing(5)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(12, 12)
        self.text_lbl = QLabel("Ideal")
        self.text_lbl.setFont(Typography.meta(10))

        layout.addWidget(self.icon_lbl)
        layout.addWidget(self.text_lbl)
        self.set_quality(quality)

    def set_quality(self, quality: str) -> None:
        key = quality_level_key(quality)
        self.setProperty("quality", key)
        if key == "ideal":
            self.icon_lbl.setPixmap(IconManager.render_svg_pixmap("check", color=Colors.QUALITY_IDEAL_TEXT, size=12))
            self.text_lbl.setText("Ideal")
            self.text_lbl.setStyleSheet(f"color: {Colors.QUALITY_IDEAL_TEXT}; font-weight: 600; background: transparent;")
        elif key == "attention":
            self.icon_lbl.setPixmap(IconManager.render_svg_pixmap("alert-triangle", color=Colors.QUALITY_ATTENTION_TEXT, size=12))
            self.text_lbl.setText("Atenção")
            self.text_lbl.setStyleSheet(f"color: {Colors.QUALITY_ATTENTION_TEXT}; font-weight: 600; background: transparent;")
        else:
            self.icon_lbl.setPixmap(IconManager.render_svg_pixmap("x-circle", color=Colors.QUALITY_CRITICAL_TEXT, size=12))
            self.text_lbl.setText("Crítica")
            self.text_lbl.setStyleSheet(f"color: {Colors.QUALITY_CRITICAL_TEXT}; font-weight: 600; background: transparent;")
        refresh_widget_style(self)


class QualityAnalysisCard(QFrame):
    """
    Card detalhado no painel de impressão exibindo estado, resolução real,
    resolução necessária e DPI efetivo para a fotografia ativa.
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("QualityAnalysisCard")
        self.setProperty("quality", "neutral")

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(10)

        self.icon_circle = QLabel()
        self.icon_circle.setFixedSize(28, 28)
        self.icon_circle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        titles = QVBoxLayout()
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(1)

        self.lbl_title = QLabel("Selecione uma foto")
        self.lbl_title.setFont(Typography.button(12))
        self.lbl_desc = QLabel("A análise para impressão aparecerá aqui.")
        self.lbl_desc.setFont(Typography.meta(11))
        self.lbl_desc.setWordWrap(True)

        titles.addWidget(self.lbl_title)
        titles.addWidget(self.lbl_desc)

        top.addWidget(self.icon_circle, 0, Qt.AlignmentFlag.AlignTop)
        top.addLayout(titles, 1)
        root.addLayout(top)

        self.metrics_widget = QWidget()
        grid = QGridLayout(self.metrics_widget)
        grid.setContentsMargins(0, 4, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)

        self.lbl_actual_k = self._meta_key("Imagem:")
        self.lbl_actual_v = self._meta_val("—")
        self.lbl_req_k = self._meta_key("Necessário:")
        self.lbl_req_v = self._meta_val("—")
        self.lbl_dpi_k = self._meta_key("DPI efetivo:")
        self.lbl_dpi_v = self._meta_val("—")

        grid.addWidget(self.lbl_actual_k, 0, 0)
        grid.addWidget(self.lbl_actual_v, 0, 1, Qt.AlignmentFlag.AlignRight)
        grid.addWidget(self.lbl_req_k, 1, 0)
        grid.addWidget(self.lbl_req_v, 1, 1, Qt.AlignmentFlag.AlignRight)
        grid.addWidget(self.lbl_dpi_k, 2, 0)
        grid.addWidget(self.lbl_dpi_v, 2, 1, Qt.AlignmentFlag.AlignRight)

        root.addWidget(self.metrics_widget)
        self.clear_state()

    @staticmethod
    def _meta_key(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(Typography.meta(11))
        lbl.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")
        return lbl

    @staticmethod
    def _meta_val(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(Typography.meta(11, weight=Typography.button().weight()))
        lbl.setStyleSheet(f"color: {Colors.TEXT_PRIMARY}; background: transparent;")
        return lbl

    def clear_state(self) -> None:
        self.setProperty("quality", "neutral")
        self.icon_circle.setStyleSheet(
            f"background-color: {Colors.BG_PILL}; border-radius: 14px;"
        )
        self.icon_circle.setPixmap(IconManager.render_svg_pixmap("info", color=Colors.TEXT_SECONDARY, size=15))
        self.lbl_title.setText("Nenhuma foto selecionada")
        self.lbl_title.setStyleSheet(f"color: {Colors.TEXT_PRIMARY}; background: transparent;")
        self.lbl_desc.setText("Clique em uma fotografia da galeria para conferir nitidez e DPI efetivo.")
        self.lbl_desc.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")
        self.metrics_widget.setVisible(False)
        refresh_widget_style(self)

    def update_analysis(
        self,
        result: QualityResult,
        effective_w: int,
        effective_h: int,
        effective_dpi: int,
    ) -> None:
        key = quality_level_key(result.level)
        self.setProperty("quality", key)
        self.metrics_widget.setVisible(True)

        if key == "ideal":
            bg_circle = Colors.QUALITY_IDEAL
            icon_color = Colors.PRIMARY
            title_color = Colors.QUALITY_IDEAL_TEXT
            dpi_color = Colors.CONFIRM_GREEN
            icon_name = "check"
            title = "Qualidade ideal"
            desc = "Pronta para impressão sem perda perceptível."
        elif key == "attention":
            bg_circle = Colors.QUALITY_ATTENTION
            icon_color = Colors.TEXT_PRIMARY
            title_color = Colors.QUALITY_ATTENTION_TEXT
            dpi_color = Colors.QUALITY_ATTENTION_TEXT
            icon_name = "alert-triangle"
            title = "Atenção à resolução"
            desc = "A resolução pode apresentar pequena perda de nitidez neste formato."
        else:
            bg_circle = Colors.QUALITY_CRITICAL
            icon_color = "#FFFFFF"
            title_color = Colors.QUALITY_CRITICAL_TEXT
            dpi_color = Colors.QUALITY_CRITICAL_TEXT
            icon_name = "x-circle"
            title = "Resolução insuficiente"
            desc = "A resolução está abaixo do recomendado para o tamanho escolhido."

        self.icon_circle.setStyleSheet(f"background-color: {bg_circle}; border-radius: 14px;")
        self.icon_circle.setPixmap(IconManager.render_svg_pixmap(icon_name, color=icon_color, size=15))
        self.lbl_title.setText(title)
        self.lbl_title.setStyleSheet(f"color: {title_color}; background: transparent; font-weight: 600;")
        self.lbl_desc.setText(desc)
        self.lbl_desc.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")

        self.lbl_actual_v.setText(f"{effective_w} × {effective_h} px")
        self.lbl_req_v.setText(f"{result.required_width_px} × {result.required_height_px} px")
        self.lbl_dpi_v.setText(f"{effective_dpi} DPI")
        self.lbl_dpi_v.setStyleSheet(f"color: {dpi_color}; font-weight: 700; background: transparent;")
        refresh_widget_style(self)
