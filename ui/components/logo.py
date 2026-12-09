"""
Logotipo vetorial geométrico do Enquadra desenhado com QPainter.

Estrutura:
- Símbolo à esquerda: grade 2x2 de quadrados 6x6 px com 3 px de espaçamento
  (15x15 px antes da rotação), rotacionada 45 graus.
- Cores do símbolo: #D3E7B3 (verde-lima) e #75B79C (verde médio).
- Texto à direita: "enquadra" em Manrope Bold 20 px, espaçado 11 px.
"""
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget

from ui.theme.colors import Colors
from ui.theme.typography import Typography


class EnquadraLogo(QWidget):
    """Widget vetorial nítido para exibir a marca 'enquadra' em qualquer escala."""

    def __init__(
        self,
        text_color: str = Colors.BG_PANEL,
        show_text: bool = True,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._text_color = QColor(text_color)
        self._show_text = show_text
        self._font = Typography.brand(20)
        self._gap = 11
        self._symbol_box = 24  # 15*sqrt(2) ≈ 21.2 -> caixa confortável 24x24
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setFixedHeight(32)
        if show_text:
            fm = QFontMetrics(self._font)
            total_w = self._symbol_box + self._gap + fm.horizontalAdvance("enquadra") + 6
            self.setMinimumWidth(total_w)
        else:
            self.setFixedWidth(self._symbol_box + 4)

    def sizeHint(self) -> QSize:
        if not self._show_text:
            return QSize(self._symbol_box + 4, 32)
        fm = QFontMetrics(self._font)
        w = self._symbol_box + self._gap + fm.horizontalAdvance("enquadra") + 6
        return QSize(w, 32)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        cy = self.height() / 2.0
        cx = self._symbol_box / 2.0 + 1.0

        # Símbolo geométrico 2x2 rotacionado 45°
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(45.0)

        sq = 6.0
        gap = 3.0
        half = (2.0 * sq + gap) / 2.0  # 7.5 px

        squares = [
            (-half, -half, Colors.LIME),
            (-half + sq + gap, -half, Colors.LIGHT_GREEN),
            (-half, -half + sq + gap, Colors.LIGHT_GREEN),
            (-half + sq + gap, -half + sq + gap, Colors.LIME),
        ]
        painter.setPen(Qt.PenStyle.NoPen)
        for sx, sy, color_hex in squares:
            path = QPainterPath()
            path.addRoundedRect(QRectF(sx, sy, sq, sq), 1.4, 1.4)
            painter.fillPath(path, QColor(color_hex))

        painter.restore()

        if self._show_text:
            painter.setFont(self._font)
            painter.setPen(self._text_color)
            text_x = int(self._symbol_box + self._gap + 1)
            text_rect = QRectF(text_x, 0, self.width() - text_x, self.height())
            painter.drawText(
                text_rect,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "enquadra",
            )
