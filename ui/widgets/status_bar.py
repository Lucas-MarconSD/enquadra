"""
Photo Batch Pro
================

Status Bar: Custom status bar with progress and counters.
"""
from PySide6.QtWidgets import QStatusBar, QLabel, QProgressBar, QHBoxLayout, QWidget

class CustomStatusBar(QStatusBar):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("CustomStatusBar")
        self._setup_ui()

    def _setup_ui(self):
        # Counters
        self.lbl_total = QLabel("Total: 0")
        self.lbl_done = QLabel("Concluído: 0")
        self.lbl_pending = QLabel("Pendente: 0")
        self.lbl_error = QLabel("Erro: 0")
        
        from core.ui import StyleManager
        StyleManager.apply_error_text(self.lbl_error)
        
        self.addWidget(self.lbl_total)
        self.addWidget(QLabel(" | "))
        self.addWidget(self.lbl_done)
        self.addWidget(QLabel(" | "))
        self.addWidget(self.lbl_pending)
        self.addWidget(QLabel(" | "))
        self.addWidget(self.lbl_error)
        
        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(200)
        self.progress_bar.setFixedHeight(14)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        StyleManager.apply_progress_bar(self.progress_bar)
        
        # Add to permanent widget (right side)
        right_widget = QWidget()
        right_layout = QHBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 10, 0)
        
        self.lbl_eta = QLabel("ETA: --:--")
        self.lbl_info = QLabel("300 DPI · sRGB")
        
        right_layout.addWidget(self.lbl_eta)
        right_layout.addWidget(self.progress_bar)
        right_layout.addWidget(self.lbl_info)
        
        self.addPermanentWidget(right_widget)

    def update_counters(self, total: int, done: int, pending: int, errors: int):
        self.lbl_total.setText(f"Total: {total}")
        self.lbl_done.setText(f"Concluído: {done}")
        self.lbl_pending.setText(f"Pendente: {pending}")
        self.lbl_error.setText(f"Erro: {errors}")
        
    def set_progress(self, percent: int, eta: str = "--:--"):
        self.progress_bar.setValue(percent)
        self.lbl_eta.setText(f"ETA: {eta}")
