import logging
from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QPixmap, QAction, QCloseEvent
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QPushButton, QToolBar, QMessageBox, QLabel, QFileDialog, QApplication
)

from ui.layout_editor.page_canvas import PageCanvas
from ui.layout_editor.properties_panel import LayoutSettingsPanel
from ui.layout_editor.photo_item import SlotGraphicsItem
from ui.layout_editor.preset_editor import PresetEditorDialog

from core.layout_engine.layout_preset import LayoutPreset
from core.layout_engine.layout_manager import LayoutManager
from core.image_engine.render_pipeline import RenderPipeline
from core.layout_editor_app.controller import LayoutEditorController

logger = logging.getLogger(__name__)

class LayoutEditorWindow(QMainWindow):
    """
    The main window for the Layout Editor (View in MVC).
    """
    def __init__(self, layout_manager: LayoutManager, render_pipeline: RenderPipeline, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editor de Layout - Photo Batch Pro")
        self.resize(1100, 800)
        
        self.controller = LayoutEditorController(layout_manager, render_pipeline)
        
        # Pending photos to be assigned when slots are generated
        self.pending_photos = [] 
        
        self._setup_ui()
        self._connect_model_signals()
        
        # Trigger initial drawing
        self._initialize_canvas()
        
    def _setup_ui(self):
        # Toolbar
        toolbar = QToolBar("Ferramentas")
        toolbar.setObjectName("EditControlsBar")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        
        btn_save = QPushButton("Salvar como Preset")
        btn_save.clicked.connect(self._on_save_preset)
        toolbar.addWidget(btn_save)
        
        btn_export = QPushButton("Exportar Página (JPEG)")
        btn_export.clicked.connect(self._on_export_page)
        toolbar.addWidget(btn_export)
        
        self.lbl_capacity = QLabel("Capacidade: 0 fotos")
        toolbar.addWidget(self.lbl_capacity)
        
        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        self.canvas = PageCanvas(self.controller, self)
        main_layout.addWidget(self.canvas, stretch=1)
        
        self.settings_panel = LayoutSettingsPanel(self)
        self.settings_panel.generate_requested.connect(self._on_generate_requested)
        self.settings_panel.add_slot_requested.connect(self.controller.add_empty_slot)
        main_layout.addWidget(self.settings_panel)
        
    def _initialize_canvas(self):
        """Sets up the initial A4 page based on the model."""
        self.canvas.refresh_page()
        
    def _connect_model_signals(self):
        self.controller.document.document_changed.connect(self._initialize_canvas)
        self.controller.document.slots_generated.connect(self._on_slots_generated)
        
    @Slot(tuple, str, tuple, float, tuple)
    def _on_generate_requested(self, page_size, orientation, margins, spacing, photo_size):
        # 1. Update settings
        self.controller.update_page_settings(page_size, orientation, margins, spacing, photo_size)
        # 2. Generate slots
        self.controller.generate_slots()
        
    @Slot()
    def _on_slots_generated(self):
        capacity = len(self.controller.document.slots)
        self.lbl_capacity.setText(f"Capacidade: {capacity} fotos")
        self.canvas.refresh_slots()
        
        # Assign pending photos if we have any
        if self.pending_photos:
            self._assign_pending_photos()
        
    def add_photo_to_canvas(self, pixmap: QPixmap, orig_path: str, orig_width: int, orig_height: int, item_id: str):
        """API to add a photo to the editor. Stores it as pending to be placed into slots."""
        self.pending_photos.append({
            "image_id": item_id,
            "path": orig_path,
            "width": orig_width,
            "height": orig_height,
            "pixmap": pixmap # Keeping pixmap ref for quick drawing
        })
        
    def _assign_pending_photos(self):
        """Tries to assign pending photos to empty slots."""
        slots = self.controller.document.slots
        empty_slots = [s for s in slots if not s.linked_image]
        
        for i, photo_data in enumerate(list(self.pending_photos)):
            if i < len(empty_slots):
                self.controller.assign_photo_to_slot(empty_slots[i].id, photo_data)
                self.pending_photos.remove(photo_data)
        
        # Force refresh to show assigned photos
        self.canvas.refresh_slots()
        
    @Slot()
    def _on_save_preset(self):
        dialog = PresetEditorDialog(self)
        if dialog.exec():
            preset_name = dialog.preset_name
            success = self.controller.save_preset(preset_name)
            if success:
                parent_win = self.parent()
                if parent_win is not None and hasattr(parent_win, "sidebar"):
                    parent_win.sidebar.load_presets()
                QMessageBox.information(self, "Sucesso", f"Preset '{preset_name}' salvo com sucesso!")
            else:
                QMessageBox.critical(self, "Erro", f"Falha ao salvar '{preset_name}'.")

    @Slot()
    def _on_export_page(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Salvar Página", "layout_page.jpg", "Imagens JPEG (*.jpg)")
        if file_path:
            self.statusBar().showMessage("Gerando página, aguarde...")
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            
            try:
                self.controller.export_page(file_path)
                QMessageBox.information(self, "Sucesso", "Página salva com sucesso!")
            except Exception as e:
                logger.error(f"Failed to export page: {e}", exc_info=True)
                QMessageBox.critical(self, "Erro", "Ocorreu um erro ao gerar a página. Consulte o log para detalhes.")
            finally:
                QApplication.restoreOverrideCursor()
                self.statusBar().clearMessage()
