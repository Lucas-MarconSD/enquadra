"""
Photo Batch Pro
================

Crop Overlay Widget: Draws a semi-transparent mask with a transparent hole for the crop area.
"""
from PySide6.QtCore import Qt, QRectF, QSize
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget


class CropOverlayWidget(QWidget):
    """
    A transparent overlay that draws a dark mask around either a specific
    normalized crop box (auto/manual) or a fallback centered target ratio.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.target_ratio: float | None = None
        self.crop_box: tuple[float, float, float, float] | None = None
        self.crop_source: str = "auto"
        self.image_size: QSize | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def set_crop_ratio(self, ratio: float | None):
        """Sets the target aspect ratio for the fallback centered visual mask."""
        self.target_ratio = ratio
        self.update()

    def set_crop_box(
        self,
        crop_box: tuple[float, float, float, float] | None,
        crop_source: str = "auto",
    ):
        """Sets an explicit normalized (x, y, width, height) crop rectangle."""
        self.crop_box = crop_box
        self.crop_source = crop_source if crop_source in ("auto", "manual") else "auto"
        self.update()

    def set_image_size(self, size: QSize):
        """Sets the actual size of the image rendered within the container."""
        self.image_size = size
        self.update()

    def paintEvent(self, event):
        if (not self.crop_box and not self.target_ratio) or not self.image_size:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        container_w = self.width()
        container_h = self.height()

        img_w = self.image_size.width()
        img_h = self.image_size.height()

        if img_w == 0 or img_h == 0:
            return

        img_x = (container_w - img_w) / 2
        img_y = (container_h - img_h) / 2

        if self.crop_box is not None:
            cx, cy, cw, ch = self.crop_box
            crop_rect = QRectF(
                img_x + cx * img_w,
                img_y + cy * img_h,
                max(2.0, cw * img_w),
                max(2.0, ch * img_h),
            )
            border_color = (
                QColor(243, 156, 18, 210)
                if self.crop_source == "manual"
                else QColor(10, 132, 255, 200)
            )
        else:
            current_ratio = img_w / img_h
            effective_ratio = self.target_ratio
            if (current_ratio >= 1.0 and effective_ratio < 1.0) or (
                current_ratio < 1.0 and effective_ratio >= 1.0
            ):
                effective_ratio = 1.0 / effective_ratio

            crop_w, crop_h = img_w, img_h
            if current_ratio > effective_ratio:
                crop_w = img_h * effective_ratio
            else:
                crop_h = img_w / effective_ratio

            crop_x = img_x + (img_w - crop_w) / 2
            crop_y = img_y + (img_h - crop_h) / 2
            crop_rect = QRectF(crop_x, crop_y, crop_w, crop_h)
            border_color = QColor(255, 255, 255, 120)

        img_rect = QRectF(img_x, img_y, img_w, img_h)

        path = QPainterPath()
        path.addRect(img_rect)

        crop_path = QPainterPath()
        crop_path.addRect(crop_rect)
        path.addPath(crop_path)

        painter.fillPath(path, QColor(0, 0, 0, 160))
        painter.setPen(border_color)
        painter.drawRect(crop_rect)
