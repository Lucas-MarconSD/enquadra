"""
Photo Batch Pro
================

Central Widget: Container for the gallery and preview areas.
"""
import logging
from typing import List

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLineEdit, QSplitter

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.render_pipeline import RenderPipeline
from ui.gallery_view import GalleryView
from ui.ui_constants import SEARCH_PLACEHOLDER
from ui.widgets.preview_panel import PreviewPanel
from utils.file_utils import get_local_file_paths

logger = logging.getLogger(__name__)


class CentralWidget(QWidget):
    """
    A widget for the central area, containing the image gallery and preview panel.
    """
    # Expose the gallery's signal
    item_selected = Signal(str)

    def __init__(
        self,
        catalog_manager: CatalogManager,
        render_pipeline: RenderPipeline,
        parent=None,
    ):
        super().__init__(parent)
        self.catalog_manager = catalog_manager
        self.render_pipeline = render_pipeline

        self.setAcceptDrops(True)
        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self) -> None:
        """Initializes and arranges all UI components."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        self.setLayout(layout)

        self.main_splitter = QSplitter(Qt.Orientation.Vertical)
        self.main_splitter.setObjectName("CentralSplitter")

        self.preview_panel = PreviewPanel(self.render_pipeline)
        self.preview_panel.setObjectName("PreviewPanel")
        
        self.gallery_view = GalleryView(self.catalog_manager)
        self.gallery_view.setObjectName("GalleryPanel")

        self.main_splitter.addWidget(self.preview_panel)
        self.main_splitter.addWidget(self.gallery_view)
        
        self.main_splitter.setStretchFactor(0, 1)
        self.main_splitter.setStretchFactor(1, 0)
        self.main_splitter.setSizes([600, 250])

        layout.addWidget(self.main_splitter)

    def _connect_signals(self):
        """Connects component signals to appropriate slots."""
        # Pass the gallery's clicked signal up to the main window
        self.gallery_view.item_clicked.connect(self.item_selected)

    def dragEnterEvent(self, event) -> None:
        """Handles drag enter events to accept file drops."""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        """Handles drop events to process dropped files and folders."""
        if event.mimeData().hasUrls():
            urls: List[QUrl] = event.mimeData().urls()
            file_paths = get_local_file_paths(urls)
            if file_paths:
                logger.info(f"Dropped {len(file_paths)} files/folders.")
                # TODO: Handle dropped files
                print(f"Files to be added: {file_paths}")
            event.acceptProposedAction()