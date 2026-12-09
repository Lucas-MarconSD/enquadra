"""
Photo Batch Pro
================

Dialogs: Contains custom dialog boxes for the application.
"""
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton


class BaseDialog(QDialog):
    """
    Base dialog for application modal windows.
    """

    def __init__(self, title: str, message: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self._setup_ui(message)

    def _setup_ui(self, message: str) -> None:
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(message))
        ok_button = QPushButton("OK")
        ok_button.clicked.connect(self.accept)
        layout.addWidget(ok_button)
        self.setLayout(layout)
