"""Delegate virtualizado (Grid e Lista) para cards de fotografia sem criação de QWidgets."""
from PySide6.QtCore import QModelIndex, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QStyle, QStyleOptionViewItem, QStyledItemDelegate

from core.ui.icon_manager import IconManager
from ui.theme.colors import Colors
from ui.theme.typography import Typography


def format_file_size(num_bytes: int | None) -> str:
    if not num_bytes or num_bytes <= 0:
        return "—"
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.0f} KB"
    return f"{num_bytes / (1024 * 1024):.1f} MB".replace(".", ",")


class PhotoCardDelegate(QStyledItemDelegate):
    """
    Renderiza cards de foto em Grade (proporção 1.28:1, 4 cols Full HD / 3 cols menores)
    ou em Lista (linhas limpas de 70 px) diretamente via QPainter.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._view_mode = "grid"  # "grid" | "list"
        self._card_size = QSize(224, 214)
        self._hovered_id: str | None = None

    def set_view_mode(self, mode: str) -> None:
        self._view_mode = "list" if mode == "list" else "grid"

    def view_mode(self) -> str:
        return self._view_mode

    def set_card_size(self, width: int, height: int) -> None:
        self._card_size = QSize(max(150, width), max(150, height))

    def set_hovered_id(self, item_id: str | None) -> None:
        self._hovered_id = item_id

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        if self._view_mode == "list":
            w = max(480, option.rect.width())
            return QSize(w, 72)
        return self._card_size

    @staticmethod
    def grid_thumb_rect(card_rect: QRect) -> QRectF:
        pad = 4.0
        w = max(80.0, card_rect.width() - 2 * pad)
        thumb_h = w / 1.28
        return QRectF(card_rect.left() + pad, card_rect.top() + pad, w, thumb_h)

    @staticmethod
    def checkbox_rect(item_rect: QRect, view_mode: str) -> QRect:
        if view_mode == "list":
            y = item_rect.top() + (item_rect.height() - 22) // 2
            return QRect(item_rect.left() + 14, y, 22, 22)
        tr = PhotoCardDelegate.grid_thumb_rect(item_rect)
        return QRect(int(tr.left() + 8), int(tr.top() + 8), 22, 22)

    @staticmethod
    def pencil_rect(item_rect: QRect, view_mode: str) -> QRect:
        if view_mode == "list":
            y = item_rect.top() + (item_rect.height() - 30) // 2
            return QRect(item_rect.right() - 42, y, 30, 30)
        tr = PhotoCardDelegate.grid_thumb_rect(item_rect)
        return QRect(int(tr.right() - 34), int(tr.bottom() - 34), 26, 26)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        data = index.data(Qt.ItemDataRole.UserRole)
        if not isinstance(data, dict):
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        is_hovered = bool(option.state & QStyle.StateFlag.State_MouseOver) or (
            data.get("id") == self._hovered_id
        )
        if self._view_mode == "list":
            self._paint_list_row(painter, option.rect, data, is_hovered)
        else:
            self._paint_grid_card(painter, option.rect, data, is_hovered)

        painter.restore()

    def _paint_grid_card(self, painter: QPainter, rect: QRect, data: dict, is_hovered: bool) -> None:
        is_selected = bool(data.get("is_selected"))
        is_active = bool(data.get("is_active"))
        thumb_rect = self.grid_thumb_rect(rect)

        # Halo verde claro externo quando selecionado ou ativo
        if is_selected or is_active:
            halo_rect = thumb_rect.adjusted(-3, -3, 3, 3)
            halo_path = QPainterPath()
            halo_path.addRoundedRect(halo_rect, 11.5, 11.5)
            painter.fillPath(halo_path, QColor(Colors.MINT))

        # Container da miniatura (fundo cinza discreto enquanto carrega)
        clip_path = QPainterPath()
        clip_path.addRoundedRect(thumb_rect, 9.0, 9.0)
        painter.fillPath(clip_path, QColor(Colors.BORDER_SOFT))

        pixmap: QPixmap | None = data.get("pixmap")
        if isinstance(pixmap, QPixmap) and not pixmap.isNull():
            painter.save()
            painter.setClipPath(clip_path)
            # Aspect fill centralizado dentro do card 1.28:1
            pw, ph = pixmap.width(), pixmap.height()
            if pw > 0 and ph > 0:
                scale = max(thumb_rect.width() / pw, thumb_rect.height() / ph)
                draw_w = pw * scale
                draw_h = ph * scale
                dx = thumb_rect.left() + (thumb_rect.width() - draw_w) / 2.0
                dy = thumb_rect.top() + (thumb_rect.height() - draw_h) / 2.0
                painter.drawPixmap(QRectF(dx, dy, draw_w, draw_h), pixmap, QRectF(0, 0, pw, ph))
            painter.restore()

        # Borda de seleção não destrutiva (2 px verde) ou sutil
        if is_selected or is_active:
            pen = QPen(QColor(Colors.CONFIRM_GREEN if is_selected else Colors.PRIMARY), 2.0)
            painter.setPen(pen)
            painter.drawRoundedRect(thumb_rect.adjusted(0.5, 0.5, -0.5, -0.5), 9.0, 9.0)
        else:
            pen = QPen(QColor(Colors.BORDER_MAIN), 1.0)
            painter.setPen(pen)
            painter.drawRoundedRect(thumb_rect, 9.0, 9.0)

        # Canto superior esquerdo: checkbox de seleção
        cb_rect = QRectF(self.checkbox_rect(rect, "grid"))
        cb_path = QPainterPath()
        cb_path.addRoundedRect(cb_rect, 6.0, 6.0)
        if is_selected:
            painter.fillPath(cb_path, QColor(Colors.CONFIRM_GREEN))
            painter.setPen(QPen(QColor(Colors.CONFIRM_GREEN), 1.0))
            painter.drawPath(cb_path)
            chk_pix = IconManager.render_svg_pixmap("check", color="#FFFFFF", size=13, stroke_width=2.3)
            painter.drawPixmap(
                QRectF(cb_rect.center().x() - 6.5, cb_rect.center().y() - 6.5, 13, 13),
                chk_pix,
                QRectF(0, 0, chk_pix.width(), chk_pix.height()),
            )
        else:
            painter.fillPath(cb_path, QColor(17, 46, 37, 130))
            painter.setPen(QPen(QColor(255, 255, 255, 190), 1.2))
            painter.drawPath(cb_path)

        # Canto inferior esquerdo: badge de qualidade (ponto colorido + texto)
        self._draw_quality_pill(
            painter,
            QPointF(thumb_rect.left() + 8.0, thumb_rect.bottom() - 28.0),
            data.get("quality", "ideal"),
            dark_bg=True,
        )

        # Canto inferior direito: botão rápido de edição no hover
        if is_hovered or is_active:
            pr = QRectF(self.pencil_rect(rect, "grid"))
            pencil_path = QPainterPath()
            pencil_path.addRoundedRect(pr, 7.0, 7.0)
            painter.fillPath(pencil_path, QColor(17, 46, 37, 178))
            pen_pix = IconManager.render_svg_pixmap("pencil", color="#FFFFFF", size=13)
            painter.drawPixmap(
                QRectF(pr.center().x() - 6.5, pr.center().y() - 6.5, 13, 13),
                pen_pix,
                QRectF(0, 0, pen_pix.width(), pen_pix.height()),
            )

        # Metadados abaixo da miniatura
        meta_top = thumb_rect.bottom() + 8.0
        left_x = thumb_rect.left()
        right_x = thumb_rect.right()
        width = right_x - left_x

        size_str = format_file_size(data.get("size"))
        meta_font = Typography.meta(10)
        fm_meta = QFontMetrics(meta_font)
        size_w = fm_meta.horizontalAdvance(size_str) + 8

        name_font = Typography.body(12, weight=QFont.Weight.DemiBold)
        fm_name = QFontMetrics(name_font)
        elided_name = fm_name.elidedText(
            data.get("name", ""), Qt.TextElideMode.ElideMiddle, max(40, int(width - size_w))
        )

        painter.setFont(name_font)
        painter.setPen(QColor(Colors.TEXT_PRIMARY))
        painter.drawText(
            QRectF(left_x, meta_top, width - size_w, 17),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            elided_name,
        )

        painter.setFont(meta_font)
        painter.setPen(QColor(Colors.TEXT_MUTED))
        painter.drawText(
            QRectF(right_x - size_w, meta_top, size_w, 17),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            size_str,
        )

        w_px = data.get("width") or 0
        h_px = data.get("height") or 0
        res_str = f"{w_px} × {h_px}" if (w_px and h_px) else "Dimensões pendentes"
        painter.drawText(
            QRectF(left_x, meta_top + 17.0, width, 15),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            res_str,
        )

    def _paint_list_row(self, painter: QPainter, rect: QRect, data: dict, is_hovered: bool) -> None:
        is_selected = bool(data.get("is_selected"))
        is_active = bool(data.get("is_active"))
        row_rect = QRectF(rect.adjusted(2, 3, -2, -3))

        bg_path = QPainterPath()
        bg_path.addRoundedRect(row_rect, 9.0, 9.0)
        bg = Colors.QUALITY_IDEAL_BG if (is_selected or is_active) else (Colors.BG_SECONDARY if is_hovered else Colors.BG_PANEL)
        border = Colors.CONFIRM_GREEN if is_selected else (Colors.PRIMARY if is_active else Colors.BORDER_MAIN)
        painter.fillPath(bg_path, QColor(bg))
        painter.setPen(QPen(QColor(border), 1.4 if is_selected else 1.0))
        painter.drawPath(bg_path)

        # Checkbox esquerda
        cb_rect = QRectF(self.checkbox_rect(rect, "list"))
        cb_path = QPainterPath()
        cb_path.addRoundedRect(cb_rect, 6.0, 6.0)
        if is_selected:
            painter.fillPath(cb_path, QColor(Colors.CONFIRM_GREEN))
            chk = IconManager.render_svg_pixmap("check", color="#FFFFFF", size=13, stroke_width=2.3)
            painter.drawPixmap(
                QRectF(cb_rect.center().x() - 6.5, cb_rect.center().y() - 6.5, 13, 13),
                chk,
                QRectF(0, 0, chk.width(), chk.height()),
            )
        else:
            painter.fillPath(cb_path, QColor(Colors.BG_PANEL))
            painter.setPen(QPen(QColor(Colors.BORDER_MAIN), 1.2))
            painter.drawPath(cb_path)

        # Miniatura horizontal esquerda
        thumb_rect = QRectF(cb_rect.right() + 12, row_rect.top() + 8, 64, row_rect.height() - 16)
        clip = QPainterPath()
        clip.addRoundedRect(thumb_rect, 6.0, 6.0)
        painter.fillPath(clip, QColor(Colors.BORDER_SOFT))
        pixmap: QPixmap | None = data.get("pixmap")
        if isinstance(pixmap, QPixmap) and not pixmap.isNull():
            painter.save()
            painter.setClipPath(clip)
            pw, ph = pixmap.width(), pixmap.height()
            if pw > 0 and ph > 0:
                scale = max(thumb_rect.width() / pw, thumb_rect.height() / ph)
                dw, dh = pw * scale, ph * scale
                painter.drawPixmap(
                    QRectF(thumb_rect.left() + (thumb_rect.width() - dw) / 2, thumb_rect.top() + (thumb_rect.height() - dh) / 2, dw, dh),
                    pixmap,
                    QRectF(0, 0, pw, ph),
                )
            painter.restore()

        # Texto nome + resolução
        text_left = thumb_rect.right() + 14
        right_zone = 210
        text_w = max(80, row_rect.right() - text_left - right_zone)

        name_font = Typography.body(13, weight=QFont.Weight.DemiBold)
        fm_name = QFontMetrics(name_font)
        elided = fm_name.elidedText(data.get("name", ""), Qt.TextElideMode.ElideMiddle, int(text_w))
        painter.setFont(name_font)
        painter.setPen(QColor(Colors.TEXT_PRIMARY))
        painter.drawText(
            QRectF(text_left, row_rect.top() + 12, text_w, 20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            elided,
        )

        w_px, h_px = data.get("width") or 0, data.get("height") or 0
        res_txt = f"{w_px} × {h_px} px · {format_file_size(data.get('size'))}"
        painter.setFont(Typography.meta(11))
        painter.setPen(QColor(Colors.TEXT_MUTED))
        painter.drawText(
            QRectF(text_left, row_rect.top() + 34, text_w, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            res_txt,
        )

        # Pill qualidade
        self._draw_quality_pill(
            painter,
            QPointF(row_rect.right() - 142, row_rect.center().y() - 10),
            data.get("quality", "ideal"),
            dark_bg=False,
        )

        # Ícone edição rápida
        pr = QRectF(self.pencil_rect(rect, "list"))
        if is_hovered or is_active:
            p_path = QPainterPath()
            p_path.addRoundedRect(pr, 7.0, 7.0)
            painter.fillPath(p_path, QColor(Colors.MINT))
        pen_pix = IconManager.render_svg_pixmap("pencil", color=Colors.PRIMARY, size=14)
        painter.drawPixmap(
            QRectF(pr.center().x() - 7, pr.center().y() - 7, 14, 14),
            pen_pix,
            QRectF(0, 0, pen_pix.width(), pen_pix.height()),
        )

    @staticmethod
    def _draw_quality_pill(painter: QPainter, top_left: QPointF, quality: str, dark_bg: bool) -> None:
        if quality == "critical":
            dot_color = Colors.QUALITY_CRITICAL
            label = "Crítica"
            light_bg = Colors.QUALITY_CRITICAL_BG
            light_fg = Colors.QUALITY_CRITICAL_TEXT
        elif quality == "attention":
            dot_color = Colors.QUALITY_ATTENTION
            label = "Atenção"
            light_bg = Colors.QUALITY_ATTENTION_BG
            light_fg = Colors.QUALITY_ATTENTION_TEXT
        else:
            dot_color = Colors.QUALITY_IDEAL
            label = "Ideal"
            light_bg = Colors.MINT
            light_fg = Colors.QUALITY_IDEAL_TEXT

        font = Typography.meta(10, weight=QFont.Weight.DemiBold)
        fm = QFontMetrics(font)
        pill_w = 24 + fm.horizontalAdvance(label)
        pill_rect = QRectF(top_left.x(), top_left.y(), pill_w, 20.0)

        path = QPainterPath()
        path.addRoundedRect(pill_rect, 6.0, 6.0)
        painter.fillPath(path, QColor(17, 46, 37, 195) if dark_bg else QColor(light_bg))

        # Ponto colorido
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(dot_color))
        painter.drawEllipse(QPointF(pill_rect.left() + 9.0, pill_rect.center().y()), 3.5, 3.5)

        painter.setFont(font)
        painter.setPen(QColor("#FFFFFF" if dark_bg else light_fg))
        painter.drawText(
            QRectF(pill_rect.left() + 16.0, pill_rect.top(), pill_w - 20.0, 20.0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            label,
        )
