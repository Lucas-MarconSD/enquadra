"""
Photo Batch Pro
================

Sidebar: Contains editing controls and batch settings across 4 tabs.
"""
import logging
from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QSlider, QFormLayout, QTabWidget, 
    QComboBox, QSpinBox, QCheckBox, QPushButton, QHBoxLayout, QLineEdit, QFileDialog, QMessageBox, QDoubleSpinBox, QToolButton
)

from core.catalog.catalog_manager import CatalogManager
from core.models.image_state import ImageState
from core.layout_engine.layout_manager import LayoutManager
from config import constants
from PySide6.QtCore import QSettings
from core.ui import IconManager, StyleManager

logger = logging.getLogger(__name__)

SLIDER_FACTOR = 100.0

class Sidebar(QWidget):
    """
    A widget holding settings across 4 tabs: Impressão, Cor, Ajustes, Saída.
    """
    adjustments_changed = Signal(str)
    format_changed = Signal(str)
    print_settings_changed = Signal(str, int, str)  # format_str, dpi, orientation
    reframe_batch_requested = Signal()

    def __init__(self, catalog_manager: CatalogManager, parent=None):
        super().__init__(parent)
        self.catalog_manager = catalog_manager
        self.current_image_id: str | None = None
        self.current_state: ImageState | None = None
        
        self.setFixedWidth(256)
        self._setup_ui()
        self._connect_signals()
        
        # We leave it enabled globally because batch output settings apply to all
        # But we might disable just the 'Ajustes' tab if no image is selected.

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        self.tabs = QTabWidget()
        
        # Tab 1: Impressão
        self.tab_print = QWidget()
        self._setup_tab_print()
        self.tabs.addTab(self.tab_print, IconManager.icon("fa5s.print", color="#888888"), "Impressão")
        
        # Tab 2: Cor
        self.tab_color = QWidget()
        self._setup_tab_color()
        self.tabs.addTab(self.tab_color, IconManager.icon("fa5s.palette", color="#888888"), "Cor")
        
        # Tab 3: Ajustes
        self.tab_adjust = QWidget()
        self._setup_tab_adjust()
        self.tabs.addTab(self.tab_adjust, IconManager.icon("fa5s.sliders-h", color="#888888"), "Ajustes")
        
        # Tab 4: Saída
        self.tab_output = QWidget()
        self._setup_tab_output()
        self.tabs.addTab(self.tab_output, IconManager.icon("fa5s.cog", color="#888888"), "Saída")
        
        main_layout.addWidget(self.tabs)
        
        # Botão de Enquadramento em Lote (pré-visualização na galeria antes de exportar)
        self.btn_reframe_all = QPushButton("Enquadrar Selecionadas")
        self.btn_reframe_all.setIcon(IconManager.icon("fa5s.crop-alt"))
        self.btn_reframe_all.clicked.connect(self.reframe_batch_requested)
        main_layout.addWidget(self.btn_reframe_all)

        # Bottom Button
        self.btn_apply_all = QPushButton("Processar e Exportar Lote")
        self.btn_apply_all.setIcon(IconManager.icon("fa5s.check-double", color="white"))
        self.btn_apply_all.setObjectName("btnApplyAll")
        StyleManager.apply_button(self.btn_apply_all, variant="primary")
        main_layout.addWidget(self.btn_apply_all)

    def _setup_tab_print(self):
        layout = QFormLayout(self.tab_print)
        
        self.settings = QSettings(constants.ORGANIZATION_NAME, constants.APP_NAME)
        custom_sizes = self.settings.value("custom_paper_sizes", [])
        if not isinstance(custom_sizes, list):
            custom_sizes = []
            
        default_sizes = ["3x4 cm", "5x7 cm", "10x15 cm", "13x18 cm", "15x21 cm", "20x30 cm", "A4", "A3", "A3+"]
        for size in custom_sizes:
            if size not in default_sizes:
                default_sizes.append(size)
        default_sizes.append("Personalizado...")
        
        self.paper_size = QComboBox()
        self.paper_size.addItems(default_sizes)
        self.paper_size.setCurrentText("10x15 cm")
        
        self.custom_size_layout = QHBoxLayout()
        self.custom_size_layout.setContentsMargins(0, 0, 0, 0)
        self.custom_size_layout.setSpacing(2)
        
        self.custom_width = QDoubleSpinBox()
        self.custom_width.setRange(1.0, 200.0)
        self.custom_width.setValue(10.0)
        self.custom_width.setSuffix(" cm")
        
        self.custom_height = QDoubleSpinBox()
        self.custom_height.setRange(1.0, 200.0)
        self.custom_height.setValue(15.0)
        self.custom_height.setSuffix(" cm")
        
        self.btn_save_custom_size = QToolButton()
        self.btn_save_custom_size.setIcon(IconManager.icon("fa5s.save"))
        self.btn_save_custom_size.setToolTip("Salvar Medida")
        self.btn_save_custom_size.clicked.connect(self._save_custom_size)
        
        self.custom_size_layout.addWidget(self.custom_width)
        self.custom_size_layout.addWidget(QLabel("x"))
        self.custom_size_layout.addWidget(self.custom_height)
        self.custom_size_layout.addWidget(self.btn_save_custom_size)
        
        self.custom_size_widget = QWidget()
        self.custom_size_widget.setLayout(self.custom_size_layout)
        self.custom_size_widget.setVisible(False)
        
        self.orientation = QComboBox()
        self.orientation.addItems(["Auto", "↕ Retrato", "↔ Paisagem"])
        
        self.dpi_spin = QSpinBox()
        self.dpi_spin.setRange(72, 1200)
        self.dpi_spin.setValue(300)
        
        self.auto_rotate = QCheckBox("Rotação automática")
        self.auto_rotate.setChecked(True)
        
        layout.addRow("Tamanho:", self.paper_size)
        layout.addRow("", self.custom_size_widget)
        layout.addRow("Orientação:", self.orientation)
        layout.addRow("DPI:", self.dpi_spin)
        layout.addRow("", self.auto_rotate)
        
    def _setup_tab_color(self):
        layout = QFormLayout(self.tab_color)
        
        self.color_profile = QComboBox()
        self.color_profile.addItems(["sRGB", "Adobe RGB", "ProPhoto", "Display P3", "CMYK"])
        
        self.intent = QComboBox()
        self.intent.addItems(["Percepção", "Colorimétrico Relativo", "Saturação", "Colorimétrico Absoluto"])
        
        self.bpc = QCheckBox("Compensação Ponto Preto")
        self.bpc.setChecked(True)
        
        self.embed_icc = QCheckBox("Incorporar perfil ICC")
        self.embed_icc.setChecked(True)
        
        layout.addRow("Perfil:", self.color_profile)
        layout.addRow("Intenção:", self.intent)
        layout.addRow("", self.bpc)
        layout.addRow("", self.embed_icc)

    def _setup_tab_adjust(self):
        layout = QFormLayout(self.tab_adjust)
        
        self.sharpness_slider = self._create_slider(0, 100, 0)
        self.brightness_slider = self._create_slider(-100, 100, 0)
        self.contrast_slider = self._create_slider(-100, 100, 0)
        self.saturation_slider = self._create_slider(-100, 100, 0)

        layout.addRow("Nitidez:", self.sharpness_slider)
        layout.addRow("Brilho:", self.brightness_slider)
        layout.addRow("Contraste:", self.contrast_slider)
        layout.addRow("Saturação:", self.saturation_slider)

    def _setup_tab_output(self):
        layout = QVBoxLayout(self.tab_output)
        form = QFormLayout()
        
        self.format_combo = QComboBox()
        self.format_combo.addItems(["JPEG", "TIFF 8-bit", "TIFF 16-bit", "PNG"])
        
        self.quality_slider = self._create_slider(1, 100, 95)
        
        self.out_dir = QLineEdit()
        self.out_dir.setPlaceholderText("Pasta de destino...")
        btn_browse = QPushButton()
        btn_browse.setIcon(IconManager.icon("fa5s.folder-open"))
        btn_browse.setFixedWidth(32)
        btn_browse.clicked.connect(self._browse_output)
        
        dir_layout = QHBoxLayout()
        dir_layout.addWidget(self.out_dir)
        dir_layout.addWidget(btn_browse)
        
        self.name_pattern = QLineEdit("")
        self.name_pattern.setPlaceholderText("Em branco mantém o nome original ou use {nome_original}")
        
        self.preset_combo = QComboBox()
        
        self.btn_delete_preset = QPushButton()
        self.btn_delete_preset.setIcon(IconManager.icon("fa5s.trash-alt"))
        self.btn_delete_preset.setFixedWidth(32)
        self.btn_delete_preset.setToolTip("Excluir Preset")
        self.btn_delete_preset.clicked.connect(self.delete_selected_preset)
        
        self.btn_refresh_presets = QPushButton("🔄")
        self.btn_refresh_presets.setFixedWidth(32)
        self.btn_refresh_presets.setToolTip("Recarregar Presets")
        self.btn_refresh_presets.clicked.connect(self.load_presets)
        
        preset_layout = QHBoxLayout()
        preset_layout.addWidget(self.preset_combo)
        preset_layout.addWidget(self.btn_delete_preset)
        preset_layout.addWidget(self.btn_refresh_presets)
        
        self.load_presets()

        form.addRow("Formato:", self.format_combo)
        form.addRow("Qualidade:", self.quality_slider)
        form.addRow("Destino:", dir_layout)
        form.addRow("Padrão:", self.name_pattern)
        form.addRow("Preset de Layout:", preset_layout)
        
        layout.addLayout(form)
        layout.addStretch()

    def _create_slider(self, min_val, max_val, default_val) -> QSlider:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_val, max_val)
        slider.setValue(default_val)
        slider.setSingleStep(1)
        return slider

    def load_presets(self):
        self.preset_combo.clear()
        self.preset_combo.addItem("Nenhum (Original)", None)
        try:
            lm = LayoutManager()
            for p in lm.get_all_presets():
                self.preset_combo.addItem(p.name, p.id)
        except Exception as e:
            logger.error(f"Failed to load presets: {e}")

    def delete_selected_preset(self):
        preset_id = self.preset_combo.currentData()
        if not preset_id:
            return
            
        reply = QMessageBox.question(
            self, 'Confirmar Exclusão', 
            f'Tem certeza que deseja excluir o preset selecionado?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, 
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            lm = LayoutManager()
            if lm.delete_preset(preset_id):
                self.load_presets()
            else:
                QMessageBox.warning(self, "Erro", "Falha ao excluir o preset.")
                
    def _browse_output(self):
        folder = QFileDialog.getExistingDirectory(self, "Selecionar Destino")
        if folder:
            self.out_dir.setText(folder)

    def _connect_signals(self):
        self.brightness_slider.valueChanged.connect(self._on_brightness_changed)
        self.contrast_slider.valueChanged.connect(self._on_contrast_changed)
        self.saturation_slider.valueChanged.connect(self._on_saturation_changed)
        
        self.paper_size.currentTextChanged.connect(self._on_paper_size_changed)
        self.custom_width.valueChanged.connect(self._emit_custom_format)
        self.custom_height.valueChanged.connect(self._emit_custom_format)
        self.dpi_spin.valueChanged.connect(self._emit_print_settings)
        self.orientation.currentTextChanged.connect(self._emit_print_settings)
        
        # Initialize default state
        self._on_paper_size_changed(self.paper_size.currentText())

    def current_format_str(self) -> str:
        text = self.paper_size.currentText()
        if text == "Personalizado...":
            return f"{self.custom_width.value():g}x{self.custom_height.value():g} cm"
        return text

    def _emit_print_settings(self, *_args):
        fmt = self.current_format_str()
        self.format_changed.emit(fmt)
        self.print_settings_changed.emit(fmt, self.dpi_spin.value(), self.orientation.currentText())

    def _on_paper_size_changed(self, text: str):
        if text == "Personalizado...":
            self.custom_size_widget.setVisible(True)
            self._emit_custom_format()
        else:
            self.custom_size_widget.setVisible(False)
            self._emit_print_settings()
            
    def _emit_custom_format(self):
        if self.paper_size.currentText() == "Personalizado...":
            self._emit_print_settings()
            
    def _save_custom_size(self):
        w = self.custom_width.value()
        h = self.custom_height.value()
        size_str = f"{w:g}x{h:g} cm"
        
        # Check if it already exists
        for i in range(self.paper_size.count()):
            if self.paper_size.itemText(i) == size_str:
                self.paper_size.setCurrentIndex(i)
                return
                
        # Insert before "Personalizado..."
        idx = self.paper_size.count() - 1
        self.paper_size.insertItem(idx, size_str)
        self.paper_size.setCurrentIndex(idx)
        
        # Save to QSettings
        custom_sizes = self.settings.value("custom_paper_sizes", [])
        if not isinstance(custom_sizes, list):
            custom_sizes = []
        if size_str not in custom_sizes:
            custom_sizes.append(size_str)
            self.settings.setValue("custom_paper_sizes", custom_sizes)

    @Slot(str)
    def set_selected_image(self, image_id: str | None):
        self.current_image_id = image_id
        if not image_id or not self.catalog_manager:
            self.current_state = None
            self.tab_adjust.setEnabled(False)
            return

        image_data = self.catalog_manager._repository.get_image_by_id(image_id)
        if not image_data:
            self.current_state = None
            self.tab_adjust.setEnabled(False)
            return
            
        state_json = image_data.get("metadata_json")
        self.current_state = ImageState.from_json(state_json) if state_json else ImageState()
        
        self._update_controls_from_state()
        self.tab_adjust.setEnabled(True)

    def _update_controls_from_state(self):
        if not self.current_state:
            return
        
        self.brightness_slider.blockSignals(True)
        self.contrast_slider.blockSignals(True)
        self.saturation_slider.blockSignals(True)
        
        self.brightness_slider.setValue(int(self.current_state.tone.brightness * SLIDER_FACTOR))
        self.contrast_slider.setValue(int(self.current_state.tone.contrast * SLIDER_FACTOR))
        self.saturation_slider.setValue(int(self.current_state.tone.saturation * SLIDER_FACTOR))

        self.brightness_slider.blockSignals(False)
        self.contrast_slider.blockSignals(False)
        self.saturation_slider.blockSignals(False)

    def _save_and_notify(self):
        if not self.current_image_id or not self.current_state or not self.catalog_manager:
            return
            
        state_json = self.current_state.to_json()
        self.catalog_manager._repository.update_field(
            self.current_image_id, "metadata_json", state_json
        )
        self.adjustments_changed.emit(self.current_image_id)

    @Slot(int)
    def _on_brightness_changed(self, value: int):
        if self.current_state:
            self.current_state.tone.brightness = value / SLIDER_FACTOR
            self._save_and_notify()

    @Slot(int)
    def _on_contrast_changed(self, value: int):
        if self.current_state:
            self.current_state.tone.contrast = value / SLIDER_FACTOR
            self._save_and_notify()
            
    @Slot(int)
    def _on_saturation_changed(self, value: int):
        if self.current_state:
            self.current_state.tone.saturation = value / SLIDER_FACTOR
            self._save_and_notify()
