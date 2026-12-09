
import logging
from PySide6.QtCore import Qt, QThreadPool, Signal, Slot, QObject, QRunnable
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QGraphicsScene,
    QGraphicsPixmapItem,
)

from core.image_engine.render_pipeline import RenderPipeline
from ui.preview_graphics_view import PreviewGraphicsView

logger = logging.getLogger(__name__)

class RenderWorkerSignals(QObject):
    """Defines signals available from a running RenderWorker."""
    finished = Signal(str, QImage)  # image_id, image
    error = Signal(str, str)         # image_id, error_message

class RenderWorker(QRunnable):
    """Worker thread for running a render task."""
    def __init__(self, render_pipeline: RenderPipeline, image_id: str):
        super().__init__()
        self.render_pipeline = render_pipeline
        self.image_id = image_id
        self.signals = RenderWorkerSignals()

    @Slot()
    def run(self):
        try:
            image = self.render_pipeline.render_preview(self.image_id)
            if image:
                self.signals.finished.emit(self.image_id, image)
            else:
                self.signals.error.emit(self.image_id, "Render pipeline returned nothing.")
        except Exception as e:
            logger.error(f"Error in RenderWorker for {self.image_id}: {e}", exc_info=True)
            self.signals.error.emit(self.image_id, str(e))


class PreviewPanel(QWidget):
    """
    A panel that displays a rendered preview of a selected image using the RenderPipeline.
    """
    preview_requested = Signal(str)  # item_id

    def __init__(self, render_pipeline: RenderPipeline, parent=None):
        super().__init__(parent)
        self.render_pipeline = render_pipeline
        self.current_image_id: str | None = None
        self._pool = QThreadPool.globalInstance()

        self._setup_ui()

    def _setup_ui(self):
        """Sets up the widget's UI."""
        self.scene = QGraphicsScene(self)
        self.pixmap_item = QGraphicsPixmapItem()
        self.scene.addItem(self.pixmap_item)

        self.view = PreviewGraphicsView(self.scene, self)
        self.view.setInteractive(True)

        self.placeholder_label = QLabel("Select an image to see a preview")
        self.placeholder_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder_label.setObjectName("PreviewPlaceholder")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.placeholder_label)
        layout.addWidget(self.view)

        self.view.setVisible(False)
        self.setLayout(layout)

    @Slot(str)
    def set_selected_image(self, image_id: str | None):
        """
        Sets the image to be previewed and starts the background rendering process.
        """
        self.current_image_id = image_id

        if not self.current_image_id:
            self._show_placeholder("Select an image to see a preview")
            return

        self._show_placeholder(f"Rendering preview...")
        self.pixmap_item.setPixmap(QPixmap())

        # Run the render task in the background
        worker = RenderWorker(self.render_pipeline, self.current_image_id)
        worker.signals.finished.connect(self._on_render_finished)
        worker.signals.error.connect(self._on_render_error)
        self._pool.start(worker)

    @Slot(str, QImage)
    def _on_render_finished(self, image_id: str, image: QImage):
        """Handles the successful completion of a render task."""
        if self.current_image_id == image_id:
            logger.info(f"Render finished for {image_id}")
            pixmap = QPixmap.fromImage(image)
            self.pixmap_item.setPixmap(pixmap)
            self.scene.setSceneRect(pixmap.rect())
            self._show_placeholder(None)
            
            # Defer the fit_to_screen slightly so the layout can apply the view's new geometry
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self.view.fit_to_screen)
        else:
            logger.warning("Render finished for an item that is no longer selected.")

    @Slot(str, str)
    def _on_render_error(self, image_id: str, error_message: str):
        """Handles errors during rendering."""
        if self.current_image_id == image_id:
            logger.error(f"Failed to render {image_id}: {error_message}")
            self._show_placeholder("Error loading preview")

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
