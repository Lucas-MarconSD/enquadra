import logging
from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QGraphicsPixmapItem,
    QGraphicsScene,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.image_engine.render_pipeline import RenderPipeline
from core.image_quality.print_formats import parse_print_format, resolve_orientation_dims
from core.models.image_state import ImageState
from ui.preview_graphics_view import PreviewGraphicsView

logger = logging.getLogger(__name__)

PREVIEW_MAX_SIZE = QSize(1600, 1600)


class RenderWorkerSignals(QObject):
    """Defines signals available from a running RenderWorker."""

    finished = Signal(str, QImage, bool)  # image_id, image, is_result_mode
    error = Signal(str, str)              # image_id, error_message


class RenderWorker(QRunnable):
    """Worker thread for running a render task."""

    def __init__(self, render_pipeline: RenderPipeline, image_id: str, include_crop: bool):
        super().__init__()
        self.render_pipeline = render_pipeline
        self.image_id = image_id
        self.include_crop = include_crop
        self.signals = RenderWorkerSignals()

    @Slot()
    def run(self):
        try:
            image = self.render_pipeline.render_preview(
                self.image_id,
                include_crop=self.include_crop,
                max_size=PREVIEW_MAX_SIZE,
            )
            if image:
                self.signals.finished.emit(self.image_id, image, self.include_crop)
            else:
                self.signals.error.emit(self.image_id, "Render pipeline returned nothing.")
        except Exception as e:
            logger.error(f"Error in RenderWorker for {self.image_id}: {e}", exc_info=True)
            self.signals.error.emit(self.image_id, str(e))


class PreviewPanel(QWidget):
    """
    Painel de pré-visualização com alternância entre:
    - Enquadramento (Original): foto inteira + caixa interativa de recorte (arraste/redimensione)
    - Resultado Final: recorte e ajustes aplicados exatamente como serão exportados.
    """

    preview_requested = Signal(str)    # item_id
    reframe_requested = Signal(str)    # item_id (solicita reenquadramento automático)

    def __init__(self, render_pipeline: RenderPipeline, parent=None):
        super().__init__(parent)
        self.render_pipeline = render_pipeline
        self.current_image_id: str | None = None
        self._pool = QThreadPool.globalInstance()
        self._show_result_mode = False
        self._format_str = "10x15 cm"
        self._dpi = 300
        self._orientation = "Auto"

        self._setup_ui()

    def _setup_ui(self):
        """Sets up the widget's UI."""
        # Barra de controle do Enquadra acima do preview
        self.controls_bar = QWidget()
        controls_layout = QHBoxLayout(self.controls_bar)
        controls_layout.setContentsMargins(8, 4, 8, 4)
        controls_layout.setSpacing(6)

        self.btn_mode_frame = QPushButton("Enquadramento (Original)")
        self.btn_mode_frame.setCheckable(True)
        self.btn_mode_frame.setChecked(True)
        self.btn_mode_frame.clicked.connect(lambda: self._set_view_mode(False))

        self.btn_mode_result = QPushButton("Resultado Final")
        self.btn_mode_result.setCheckable(True)
        self.btn_mode_result.clicked.connect(lambda: self._set_view_mode(True))

        self.btn_reframe_auto = QPushButton("Reenquadrar Auto")
        self.btn_reframe_auto.setEnabled(False)
        self.btn_reframe_auto.clicked.connect(self._on_reframe_auto_clicked)

        self.lbl_crop_status = QLabel("Selecione uma foto")
        self.lbl_crop_status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        controls_layout.addWidget(self.btn_mode_frame)
        controls_layout.addWidget(self.btn_mode_result)
        controls_layout.addWidget(self.btn_reframe_auto)
        controls_layout.addStretch()
        controls_layout.addWidget(self.lbl_crop_status)

        self.scene = QGraphicsScene(self)
        self.pixmap_item = QGraphicsPixmapItem()
        self.scene.addItem(self.pixmap_item)

        self.view = PreviewGraphicsView(self.scene, self)
        self.view.setInteractive(True)
        self.view.crop_committed.connect(self._on_manual_crop_committed)

        self.placeholder_label = QLabel("Selecione uma imagem para visualizar e ajustar o enquadramento")
        self.placeholder_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder_label.setObjectName("PreviewPlaceholder")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.controls_bar)
        layout.addWidget(self.placeholder_label, 1)
        layout.addWidget(self.view, 1)

        self.view.setVisible(False)
        self.setLayout(layout)

    def set_print_settings(self, format_str: str, dpi: int, orientation: str) -> None:
        self._format_str = format_str
        self._dpi = int(dpi)
        self._orientation = orientation
        dims = parse_print_format(format_str)
        ratio = (dims[0] / dims[1]) if (dims and dims[1] != 0) else None
        self.view.set_crop_ratio(ratio)
        if self.current_image_id and not self._show_result_mode:
            self._sync_crop_overlay()

    def _set_view_mode(self, show_result: bool) -> None:
        self._show_result_mode = show_result
        self.btn_mode_frame.setChecked(not show_result)
        self.btn_mode_result.setChecked(show_result)
        self.view._hide_fallback_mask = show_result
        if self.current_image_id:
            self.set_selected_image(self.current_image_id)

    def _on_reframe_auto_clicked(self) -> None:
        if self.current_image_id:
            self.reframe_requested.emit(self.current_image_id)

    @Slot(str)
    def set_selected_image(self, image_id: str | None):
        """
        Sets the image to be previewed and starts the background rendering process.
        """
        self.current_image_id = image_id
        self.btn_reframe_auto.setEnabled(bool(image_id))

        if not self.current_image_id:
            self.lbl_crop_status.setText("Selecione uma foto")
            self.view.hide_interactive_crop()
            self._show_placeholder("Selecione uma imagem para visualizar e ajustar o enquadramento")
            return

        self._show_placeholder("Renderizando pré-visualização...")
        self.pixmap_item.setPixmap(QPixmap())
        self.view.hide_interactive_crop()

        worker = RenderWorker(
            self.render_pipeline,
            self.current_image_id,
            include_crop=self._show_result_mode,
        )
        worker.signals.finished.connect(self._on_render_finished)
        worker.signals.error.connect(self._on_render_error)
        self._pool.start(worker)

    @Slot(str, QImage, bool)
    def _on_render_finished(self, image_id: str, image: QImage, is_result_mode: bool):
        """Handles the successful completion of a render task."""
        if self.current_image_id != image_id or is_result_mode != self._show_result_mode:
            return

        pixmap = QPixmap.fromImage(image)
        self.pixmap_item.setPixmap(pixmap)
        self.scene.setSceneRect(pixmap.rect())
        self._show_placeholder(None)

        if self._show_result_mode:
            self.view.hide_interactive_crop()
        else:
            self._sync_crop_overlay()

        QTimer.singleShot(0, self.view.fit_to_screen)

    def _default_crop_for_image(self, img_w: int, img_h: int) -> tuple[float, float, float, float]:
        dims = parse_print_format(self._format_str)
        if not dims or img_w <= 0 or img_h <= 0:
            return (0.0, 0.0, 1.0, 1.0)
        eff_w, eff_h = resolve_orientation_dims(dims[0], dims[1], img_w, img_h, self._orientation)
        ratio = eff_w / eff_h if eff_h > 0 else 1.0
        cur_ratio = img_w / img_h
        if cur_ratio > ratio:
            cw = (img_h * ratio) / img_w
            ch = 1.0
        else:
            cw = 1.0
            ch = (img_w / ratio) / img_h
        return ((1.0 - cw) / 2.0, (1.0 - ch) / 2.0, cw, ch)

    def _sync_crop_overlay(self) -> None:
        if not self.current_image_id or not self.render_pipeline or not self.render_pipeline.catalog_manager:
            return
        rect = self.pixmap_item.pixmap().rect()
        if rect.isEmpty():
            return

        image_data = self.render_pipeline.catalog_manager.get_image_data_by_id(self.current_image_id)
        if not image_data:
            return

        state = ImageState.from_json(image_data.get("metadata_json"))
        dims = parse_print_format(self._format_str)
        locked_ratio = None
        if dims:
            ew, eh = resolve_orientation_dims(
                dims[0], dims[1], rect.width(), rect.height(), self._orientation
            )
            locked_ratio = ew / eh if eh > 0 else 1.0

        if state.crop is not None:
            box = (state.crop.x, state.crop.y, state.crop.width, state.crop.height)
            source = state.crop_source
            if source == "manual":
                self.lbl_crop_status.setText("Enquadramento: Ajuste Manual")
            elif state.vision.get("face_detected"):
                count = state.vision.get("face_count", 1)
                self.lbl_crop_status.setText(f"Enquadramento: Auto ({count} rosto(s))")
            else:
                self.lbl_crop_status.setText("Enquadramento: Auto (Assunto principal)")
        else:
            box = self._default_crop_for_image(rect.width(), rect.height())
            source = "auto"
            self.lbl_crop_status.setText("Enquadramento: Prévia padrão")

        self.view.set_interactive_crop(rect, box, crop_source=source, locked_ratio=locked_ratio)

    @Slot(float, float, float, float)
    def _on_manual_crop_committed(self, x: float, y: float, w: float, h: float) -> None:
        if not self.current_image_id or not self.render_pipeline:
            return
        fmt_key = f"{self._format_str}|{self._orientation}"
        if self.render_pipeline.save_manual_crop(
            self.current_image_id, x, y, w, h, format_key=fmt_key
        ):
            self.lbl_crop_status.setText("Enquadramento: Ajuste Manual")

    @Slot(str, str)
    def _on_render_error(self, image_id: str, error_message: str):
        """Handles errors during rendering."""
        if self.current_image_id == image_id:
            logger.error(f"Failed to render {image_id}: {error_message}")
            self._show_placeholder("Erro ao carregar pré-visualização")

    def _show_placeholder(self, text: str | None):
        """Shows or hides the central placeholder label."""
        if text:
            self.placeholder_label.setText(text)
            self.placeholder_label.setVisible(True)
            self.view.setVisible(False)
        else:
            self.placeholder_label.setVisible(False)
            self.view.setVisible(True)

    def mouseDoubleClickEvent(self, event):
        """Emits a signal to request a full-screen preview on double-click."""
        if self.current_image_id:
            self.preview_requested.emit(self.current_image_id)
        super().mouseDoubleClickEvent(event)
