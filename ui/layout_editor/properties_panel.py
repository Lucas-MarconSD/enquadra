import logging
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QDoubleSpinBox, QFormLayout, QGroupBox, 
    QComboBox, QPushButton, QMessageBox
)

logger = logging.getLogger(__name__)

class LayoutSettingsPanel(QWidget):
    """
    Panel to configure the layout page and photo sizes.
    """
    generate_requested = Signal(tuple, str, tuple, float, tuple) # page_size, orientation, margins, spacing, photo_size
    add_slot_requested = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(280)
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        from core.ui import FontManager
        title = QLabel("Configuração do Layout")
        title.setFont(FontManager.get_subtitle_font())
        layout.addWidget(title)
        
        # --- Page Config ---
        page_group = QGroupBox("Página")
        page_form = QFormLayout()
        
        self.page_size_cb = QComboBox()
        self.page_size_cb.addItem("A4 (21x29.7 cm)", (21.0, 29.7))
        self.page_size_cb.addItem("A3 (29.7x42 cm)", (29.7, 42.0))
        self.page_size_cb.addItem("Carta (21.59x27.94 cm)", (21.59, 27.94))
        
        self.orientation_cb = QComboBox()
        self.orientation_cb.addItem("Retrato", "retrato")
        self.orientation_cb.addItem("Paisagem", "paisagem")
        
        page_form.addRow("Tamanho:", self.page_size_cb)
        page_form.addRow("Orientação:", self.orientation_cb)
        
        # Margins
        self.margin_top = self._create_spin(1.0)
        self.margin_right = self._create_spin(1.0)
        self.margin_bottom = self._create_spin(1.0)
        self.margin_left = self._create_spin(1.0)
        
        page_form.addRow("Margem Sup:", self.margin_top)
        page_form.addRow("Margem Dir:", self.margin_right)
        page_form.addRow("Margem Inf:", self.margin_bottom)
        page_form.addRow("Margem Esq:", self.margin_left)
        
        page_group.setLayout(page_form)
        layout.addWidget(page_group)
        
        # --- Photo Config ---
        photo_group = QGroupBox("Fotos")
        photo_form = QFormLayout()
        
        self.photo_size_cb = QComboBox()
        self.photo_size_cb.addItem("10x15 cm", (10.0, 15.0))
        self.photo_size_cb.addItem("15x21 cm", (15.0, 21.0))
        self.photo_size_cb.addItem("3x4 cm", (3.0, 4.0))
        self.photo_size_cb.addItem("5x7 cm", (5.0, 7.0))
        self.photo_size_cb.addItem("13x18 cm", (13.0, 18.0))
        
        self.spacing = self._create_spin(0.5)
        
        photo_form.addRow("Tamanho:", self.photo_size_cb)
        photo_form.addRow("Espaçamento:", self.spacing)
        
        photo_group.setLayout(photo_form)
        layout.addWidget(photo_group)
        
        # Generate Button
        from core.ui import StyleManager
        self.btn_generate = QPushButton("Gerar Layout Automático")
        StyleManager.apply_button(self.btn_generate, variant="primary")
        self.btn_generate.clicked.connect(self._on_generate)
        layout.addWidget(self.btn_generate)
        
        # Add Slot Button
        self.btn_add_slot = QPushButton("Adicionar Slot Manualmente")
        StyleManager.apply_button(self.btn_add_slot, variant="primary")
        self.btn_add_slot.clicked.connect(self._on_add_slot)
        layout.addWidget(self.btn_add_slot)
        
        layout.addStretch()
        
    def _create_spin(self, default_val: float) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(0.0, 50.0)
        spin.setDecimals(1)
        spin.setSuffix(" cm")
        spin.setValue(default_val)
        return spin
        
    def _on_generate(self):
        page_size = self.page_size_cb.currentData()
        orientation = self.orientation_cb.currentData()
        
        margins = (
            self.margin_top.value(),
            self.margin_right.value(),
            self.margin_bottom.value(),
            self.margin_left.value()
        )
        
        spacing = self.spacing.value()
        photo_size = self.photo_size_cb.currentData()
        
        self.generate_requested.emit(page_size, orientation, margins, spacing, photo_size)

    def _on_add_slot(self):
        self.add_slot_requested.emit()
