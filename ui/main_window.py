"""
Photo Batch Pro
================

Main Window: Defines the application's professional UI layout.
"""
import logging

from PySide6.QtCore import Qt, QThread, Slot
from PySide6.QtGui import QAction, QCloseEvent, QPixmap
from PySide6.QtWidgets import QMainWindow, QStatusBar, QDockWidget, QFileDialog

from config import constants
from core.catalog.catalog_manager import CatalogManager
from core.session.session_manager import SessionManager
from core.image_engine.cache_manager import CacheManager
from core.image_engine.render_pipeline import RenderPipeline
from ui.ui_constants import (
    WINDOW_MIN_WIDTH,
    WINDOW_MIN_HEIGHT,
    WINDOW_DEFAULT_WIDTH,
    WINDOW_DEFAULT_HEIGHT,
    STATUS_READY,
    OPEN_FOLDER_TITLE,
)
from ui.widgets.central_widget import CentralWidget
from ui.widgets.folder_panel import FolderPanel
from ui.widgets.sidebar import Sidebar
from ui.widgets.toolbar import MainToolbar
from ui.widgets.status_bar import CustomStatusBar
from workers.folder_scanner_worker import FolderScannerWorker
from workers.preview_worker import PreviewWorker
from workers.vision_worker import VisionWorker

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """
    The main application window, orchestrating the entire UI for Image Engine V2.
    """

    def __init__(
        self,
        session_manager: SessionManager,
        cache_manager: CacheManager,
        render_pipeline: RenderPipeline,
        parent=None,
    ):
        super().__init__(parent)
        self.session_manager = session_manager
        self.catalog_manager = None  # Will be set when a session opens
        self.cache_manager = cache_manager
        self.render_pipeline = render_pipeline
        
        # Worker and thread management
        self.scan_thread = None
        self.folder_scanner = None
        self.preview_thread = None
        self.preview_worker = None
        self.layout_editor_window = None
        
        self._initialize_window()
        self._setup_ui()
        self._connect_app_signals()
        self.session_manager.active_session_changed.connect(self._on_active_session_changed)
        logger.info("MainWindow initialized for Image Engine V2.")


    def _initialize_window(self) -> None:
        """Sets initial window properties."""
        self.setWindowTitle(f"{constants.APP_NAME} v{constants.APP_VERSION}")
        self.setMinimumSize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.resize(WINDOW_DEFAULT_WIDTH, WINDOW_DEFAULT_HEIGHT)
        # FramelessWindowHint removido para restaurar a barra de título nativa do Windows.

    def _setup_ui(self) -> None:
        """Initializes and arranges all UI components."""
        self._setup_tool_bar()
        self._setup_central_widget()
        self._setup_status_bar()

    def _setup_menu_bar(self) -> None:
        """Sets up the main menu bar."""
        menu_bar = self.menuBar()
        
        file_menu = menu_bar.addMenu("&Arquivo")
        self.toolbar_menu = menu_bar.addMenu("&Ferramentas")
        edit_menu = menu_bar.addMenu("&Editar")
        exit_action = QAction("&Sair", self, triggered=self.close)
        file_menu.addAction(exit_action)
        self.view_menu = menu_bar.addMenu("&Visualizar")

    def _setup_central_widget(self) -> None:
        """Sets up the central widget with a 3-column QSplitter."""
        from PySide6.QtWidgets import QSplitter
        
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal, self)
        
        # Column 1: Folder Panel
        self.folder_panel = FolderPanel(self.session_manager)
        self.folder_panel.session_selected.connect(self.open_session_from_path)
        self.folder_panel.setMinimumWidth(200)
        self.main_splitter.addWidget(self.folder_panel)
        
        # Column 2: Central Area (Preview + Gallery)
        self.central_widget = CentralWidget(
            catalog_manager=self.catalog_manager,
            render_pipeline=self.render_pipeline,
            parent=self,
        )
        self.main_splitter.addWidget(self.central_widget)
        
        # Column 3: Sidebar
        self.sidebar = Sidebar(self.catalog_manager)
        self.sidebar.setMinimumWidth(300)
        self.main_splitter.addWidget(self.sidebar)
        
        # Set initial widths [Left(256), Center(Expanding), Right(320)]
        self.main_splitter.setSizes([256, 800, 320])
        
        self.setCentralWidget(self.main_splitter)

    def _setup_tool_bar(self) -> None:
        """Sets up the main toolbar."""
        self.toolbar = MainToolbar(self)
        self.addToolBar(self.toolbar)
        # Disable actions that are not yet implemented in the new engine
        self.toolbar.start_action.setEnabled(False)
        self.toolbar.pause_action.setEnabled(False)
        self.toolbar.stop_action.setEnabled(False)


    # Docks removed in favor of QSplitter layout.

    def _setup_status_bar(self) -> None:
        """Sets up the custom status bar."""
        self.status_bar = CustomStatusBar(self)
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage(STATUS_READY)

    def _connect_app_signals(self):
        """Connects signals between the major UI components."""
        self.toolbar.open_action.triggered.connect(self.open_folder_dialog)
        self.toolbar.add_files_action.triggered.connect(self.add_files_dialog)
        
        self.toolbar.start_action.triggered.connect(self._start_batch_export)
        self.toolbar.stop_action.triggered.connect(self._stop_batch_export)
        self.sidebar.btn_apply_all.clicked.connect(self._start_batch_export)
        self.toolbar.layout_editor_action.triggered.connect(self.open_layout_editor)
        
        # Selection Actions
        self.toolbar.select_all_action.triggered.connect(self.central_widget.gallery_view.select_all)
        self.toolbar.deselect_all_action.triggered.connect(self.central_widget.gallery_view.deselect_all)

        # When an item is clicked in the gallery, update the sidebar and preview panel
        self.central_widget.item_selected.connect(self.sidebar.set_selected_image)
        self.central_widget.item_selected.connect(self.central_widget.preview_panel.set_selected_image)
        
        # When an adjustment is made in the sidebar, trigger the preview panel to re-render
        self.sidebar.adjustments_changed.connect(self.central_widget.preview_panel.set_selected_image)
        
        # When the crop format is changed, update gallery and preview instantly
        self.sidebar.format_changed.connect(self.central_widget.gallery_view.set_global_crop_format)
        
        def _update_preview_crop(format_str):
            # Same parsing logic for the big preview panel
            ratio_map = {
                "10x15 cm": 2/3, "13x18 cm": 13/18, "15x21 cm": 15/21,
                "20x30 cm": 2/3, "3x4": 3/4, "A4": 1/1.414, "A3": 1/1.414, "A3+": 1/1.44
            }
            ratio = None
            for key, r in ratio_map.items():
                if key in format_str:
                    ratio = r
                    break
            
            if ratio is None:
                import re
                m = re.search(r'([\d\.]+)x([\d\.]+) cm', format_str.replace(',', '.'))
                if m:
                    w, h = float(m.group(1)), float(m.group(2))
                    ratio = w / h if h != 0 else 1.0
            self.central_widget.preview_panel.view.set_crop_ratio(ratio)
            
        self.sidebar.format_changed.connect(_update_preview_crop)

    def add_files_dialog(self) -> None:
        """Opens a dialog to select multiple individual files and adds them to the catalog."""
        if not self.catalog_manager:
            self.statusBar().showMessage("Abra uma pasta primeiro para iniciar uma sessão.", 4000)
            return

        from core.image_engine.plugin_manager import PluginManager
        import os
        from datetime import datetime
        from pathlib import Path
        from models.image_item import ImageItem
        
        pm = PluginManager()
        extensions = [f"*.{ext}" for ext in pm._extension_map.keys()]
        filter_str = f"Imagens ({' '.join(extensions)})" if extensions else "Imagens (*.jpg *.png)"
        
        file_paths, _ = QFileDialog.getOpenFileNames(self, "Adicionar Arquivos", "", filter_str)
        if file_paths:
            logger.info(f"Selected {len(file_paths)} individual files to add.")
            self.statusBar().showMessage(f"Processando {len(file_paths)} arquivo(s)...")
            
            image_batch = []
            for path_str in file_paths:
                try:
                    path_obj = Path(path_str)
                    stat = os.stat(path_str)
                    item = ImageItem(
                        name=path_obj.name,
                        path=path_str,
                        extension=path_obj.suffix.lower(),
                        size=stat.st_size,
                        created_date=datetime.fromtimestamp(stat.st_ctime),
                    )
                    image_batch.append(item)
                except Exception as e:
                    logger.warning(f"Failed to process selected file {path_str}: {e}")
            
            if image_batch:
                self.catalog_manager.add_images(image_batch)
                self.statusBar().showMessage(f"{len(image_batch)} arquivo(s) adicionado(s) com sucesso.", 3000)
                
                # We also need to run the PreviewWorker for these newly added files
                # to generate their thumbnails, just like open_folder_dialog does.
                self.on_scan_finished()

    @Slot(object, object)
    def _on_active_session_changed(self, session, catalog_manager):
        """Called when the active session changes."""
        self.catalog_manager = catalog_manager
        
        # Inject the new catalog manager into the UI components
        if hasattr(self, 'central_widget'):
            self.central_widget.catalog_manager = catalog_manager
            if hasattr(self.central_widget, 'gallery_view'):
                self.central_widget.gallery_view.catalog_manager = catalog_manager
                self.central_widget.gallery_view.reload_catalog()
                
        if hasattr(self, 'sidebar'):
            self.sidebar.catalog_manager = catalog_manager
            
        if hasattr(self, 'render_pipeline'):
            self.render_pipeline.catalog_manager = catalog_manager
            
        if hasattr(self, 'folder_panel') and hasattr(self.folder_panel, 'refresh_sessions'):
            self.folder_panel.refresh_sessions()
            
        if session:
            self.setWindowTitle(f"Photo Batch Pro - {session.name}")
        else:
            self.setWindowTitle("Photo Batch Pro")

    def open_folder_dialog(self) -> None:
        """Opens a dialog to select a folder and starts the scanning process."""
        folder_path = QFileDialog.getExistingDirectory(self, OPEN_FOLDER_TITLE)
        if folder_path:
            self.open_session_from_path(folder_path)

    @Slot(str)
    def open_session_from_path(self, folder_path: str) -> None:
        """Opens a specific session by path without showing a dialog."""
        logger.info(f"Opening session from path: {folder_path}...")
        self.status_bar.showMessage(f"Lendo pasta: {folder_path}...")
        
        # This will emit active_session_changed
        self.session_manager.open_folder(folder_path)
        
        if not self.catalog_manager:
            return

        self.scan_thread = QThread()
        self.folder_scanner = FolderScannerWorker(folder_path, self.catalog_manager)
        self.folder_scanner.moveToThread(self.scan_thread)

        self.scan_thread.started.connect(self.folder_scanner.run)
        self.folder_scanner.finished.connect(self.on_scan_finished)
        
        self.folder_scanner.finished.connect(self.scan_thread.quit)
        self.folder_scanner.finished.connect(self.folder_scanner.deleteLater)
        self.scan_thread.finished.connect(self.scan_thread.deleteLater)

        self.scan_thread.start()

    def on_scan_finished(self):
        """Called when the folder scan is complete. Starts the preview generation."""
        logger.info("Folder scan finished. Starting preview generation worker...")
        self.statusBar().showMessage("Generating thumbnails...")

        self.preview_thread = QThread()
        self.preview_worker = PreviewWorker(self.catalog_manager, self.cache_manager)
        self.preview_worker.moveToThread(self.preview_thread)

        self.preview_thread.started.connect(self.preview_worker.run)
        self.preview_worker.finished.connect(self.on_preview_finished)
        
        self.preview_worker.finished.connect(self.preview_thread.quit)
        self.preview_worker.finished.connect(self.preview_worker.deleteLater)
        self.preview_thread.finished.connect(self.preview_thread.deleteLater)
        
        self.preview_thread.start()

    def on_preview_finished(self):
        """Called when preview generation is complete."""
        logger.info("Preview generation finished. Refreshing gallery view.")
        self.central_widget.gallery_view.reload_items()
        self.statusBar().showMessage("Ready.", 5000)
        
        # Enable batch buttons
        self.toolbar.start_action.setEnabled(True)

        # Start Vision Engine analysis
        logger.info("Starting VisionEngine worker...")
        self.statusBar().showMessage("Analysing images (AI)...")
        
        self.vision_thread = QThread()
        self.vision_worker = VisionWorker(self.catalog_manager, self.cache_manager)
        self.vision_worker.moveToThread(self.vision_thread)
        
        self.vision_thread.started.connect(self.vision_worker.run)
        self.vision_worker.finished.connect(self.on_vision_finished)
        
        self.vision_worker.finished.connect(self.vision_thread.quit)
        self.vision_worker.finished.connect(self.vision_worker.deleteLater)
        self.vision_thread.finished.connect(self.vision_thread.deleteLater)
        
        self.vision_thread.start()

    def on_vision_finished(self):
        logger.info("Vision analysis finished.")
        self.statusBar().showMessage("Ready.", 5000)

    def open_export_dialog(self):
        """Triggers batch export using the configured sidebar settings."""
        self._start_batch_export()

    @Slot()
    def open_layout_editor(self):
        """Opens the visual Layout Editor."""
        from core.layout_engine.layout_manager import LayoutManager
        from ui.layout_editor.layout_editor_window import LayoutEditorWindow
        
        if not self.layout_editor_window:
            layout_manager = LayoutManager()
            self.layout_editor_window = LayoutEditorWindow(layout_manager, self.render_pipeline, self)
            
        # Optional: load selected images into the canvas
        selected_ids = list(self.central_widget.gallery_view.selected_ids)
        if selected_ids and self.catalog_manager:
            items_data = self.catalog_manager.get_images_by_ids(selected_ids)
            for item in items_data:
                path = item.get('thumbnail_path') or item.get('path')
                w = item.get('width', 0)
                h = item.get('height', 0)
                if path:
                    pixmap = QPixmap(path)
                    self.layout_editor_window.add_photo_to_canvas(pixmap, path, w, h, item['id'])
                    
        self.layout_editor_window.show()
        self.layout_editor_window.raise_()
        self.layout_editor_window.activateWindow()

    def _start_batch_export(self):
        """Collects settings from Sidebar and starts the ExportWorker."""
        if not self.catalog_manager:
            self.statusBar().showMessage("Abra uma pasta primeiro para iniciar uma sessão.", 4000)
            return

        selected_ids = list(self.central_widget.gallery_view.selected_ids)
        if not selected_ids:
            self.statusBar().showMessage("Nenhuma imagem selecionada para lote.", 3000)
            return
            
        out_dir = self.sidebar.out_dir.text()
        if not out_dir:
            self.statusBar().showMessage("Por favor, selecione uma pasta de destino na aba Saída.", 4000)
            # Switch to Output tab to show the user
            self.sidebar.tabs.setCurrentIndex(3) 
            return
            
        format_str = self.sidebar.format_combo.currentText()
        quality = self.sidebar.quality_slider.value()
        name_pattern = self.sidebar.name_pattern.text()
        layout_preset_id = self.sidebar.preset_combo.currentData()
        
        target_ratio = self.central_widget.gallery_view.current_crop_ratio
        
        logger.info(f"Starting batch export for {len(selected_ids)} items with layout preset: {layout_preset_id}")
        
        # Prepare UI
        self.toolbar.start_action.setEnabled(False)
        self.toolbar.stop_action.setEnabled(True)
        self.sidebar.setEnabled(False) # Lock sidebar during export
        
        self.status_bar.progress_bar.setVisible(True)
        self.status_bar.progress_bar.setValue(0)
        self.status_bar.update_counters(total=len(selected_ids), done=0, pending=len(selected_ids), errors=0)
        
        from workers.export_worker import ExportWorker
        
        self.export_thread = QThread()
        project_name = self.session_manager.active_session.name if self.session_manager.active_session else None
        
        self.export_worker = ExportWorker(
            catalog_manager=self.catalog_manager,
            selected_ids=selected_ids,
            output_dir=out_dir,
            output_format=format_str,
            quality=quality,
            target_ratio=target_ratio,
            name_pattern=name_pattern,
            layout_preset_id=layout_preset_id,
            project_name=project_name
        )
        self.export_worker.moveToThread(self.export_thread)
        
        # Connect signals
        self.export_thread.started.connect(self.export_worker.run)
        
        self.export_worker.signals.progress.connect(self._on_export_progress)
        self.export_worker.signals.finished.connect(self._on_export_finished)
        
        self.export_worker.signals.finished.connect(self.export_thread.quit)
        self.export_worker.signals.finished.connect(self.export_worker.deleteLater)
        self.export_thread.finished.connect(self.export_thread.deleteLater)
        
        self.export_thread.start()
        
    def _stop_batch_export(self):
        """Cancels the running export worker."""
        if hasattr(self, 'export_worker') and self.export_worker:
            self.export_worker.cancel()
            self.statusBar().showMessage("Cancelando lote...", 3000)
            self.toolbar.stop_action.setEnabled(False)
            
    @Slot(int, int, str)
    def _on_export_progress(self, current: int, total: int, eta: str):
        """Updates the progress bar and counters."""
        percent = int((current / total) * 100)
        self.status_bar.set_progress(percent, eta)
        self.status_bar.update_counters(total=total, done=current, pending=total-current, errors=0) # Simple error tracking, could be improved

    @Slot(int, int)
    def _on_export_finished(self, success: int, errors: int):
        """Called when export finishes."""
        logger.info(f"Export finished. Success: {success}, Errors: {errors}")
        self.statusBar().showMessage(f"Lote concluído. Sucesso: {success}, Erros: {errors}", 5000)
        
        # Restore UI
        self.toolbar.start_action.setEnabled(True)
        self.toolbar.stop_action.setEnabled(False)
        self.sidebar.setEnabled(True)
        
        # Optional: Hide progress bar after a few seconds, or just leave it at 100%
        # self.status_bar.progress_bar.setVisible(False)
        
    def closeEvent(self, event: QCloseEvent) -> None:
        """Handles the window close event."""
        logger.info("Close event triggered. Application will exit.")
        event.accept()
