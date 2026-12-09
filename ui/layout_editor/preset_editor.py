import logging
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, 
    QDialogButtonBox, QLabel, QMessageBox
)

logger = logging.getLogger(__name__)

class PresetEditorDialog(QDialog):
    """
    Dialog to save the current canvas layout as a Preset.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Salvar Preset de Layout")
        self.setFixedWidth(300)
        
        self.preset_name = ""
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        info = QLabel("Salvar a disposição atual da página como um preset reutilizável.")
        info.setWordWrap(True)
        layout.addWidget(info)
        
        form = QFormLayout()
        self.name_input = QLineEdit()
        form.addRow("Nome do Preset:", self.name_input)
        layout.addLayout(form)
        
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | 
            QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        
    def accept(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Aviso", "O nome do preset não pode estar vazio.")
            return
            
        self.preset_name = name
        super().accept()
