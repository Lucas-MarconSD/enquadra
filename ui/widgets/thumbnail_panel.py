"""
Photo Batch Pro
================

Thumbnail Panel: Displays a grid or list of image thumbnails for selection.
"""
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


class ThumbnailPanel(QWidget):
    """
    A widget for displaying file thumbnails.
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        placeholder = QLabel("Painel esquerdo vazio")
        placeholder.setObjectName("ThumbnailPlaceholder")
        layout.addWidget(placeholder)
        self.setLayout(layout)
