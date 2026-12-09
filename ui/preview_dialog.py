"""
Photo Batch Pro
================

Preview Dialog: Full-screen modal overlay for image preview.
"""
import os
import logging
from typing import List

from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QColor, QKeyEvent, QPixmap, QIcon
from PySide6.QtWidgets import (
    QDialog, QPushButton, QVBoxLayout, QHBoxLayout, QGraphicsScene,
    QGraphicsPixmapItem, QGraphicsTextItem, QSpacerItem, QSizePolicy, QLabel, QWidget
)

from ui.preview_graphics_view import PreviewGraphicsView
from core.ui import StyleManager, FontManager, ColorPalette

logger = logging.getLogger(__name__)


class PreviewDialog(QDialog):
    """
    A professional, full-screen dialog for viewing an image.
    Modal with 95% opacity dark background.
    """

    def __init__(self, all_paths: List[str], current_index: int, parent=None):
        super().__init__(parent)
        self.all_paths = all_paths
        self.current_index = -1
        self.is_fit_mode = True
        self._preloaded_pixmaps: dict[int, QPixmap] = {}

        # Set modal and frameless with opacity
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        StyleManager.apply_dialog(self)

        # Graphics Scene setup
        self.scene = QGraphicsScene(self)
        self.pixmap_item = QGraphicsPixmapItem()
        self.scene.addItem(self.pixmap_item)

        # Custom Graphics View
        self.view = PreviewGraphicsView(self.scene, self)
        self.view.setObjectName("PreviewView")
        self.view.setStyleSheet("background: transparent; border: none;") # We can leave this inline since it's just transparency for the graphics view, or add it to StyleManager. Let's add a quick method.
        # Wait, StyleManager doesn't have apply_preview_view. Let's just leave this specific transparent one.
        self.view.installEventFilter(self)

        self._setup_ui()
        self.navigateToIndex(current_index)

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)

        # --- Top Bar ---
        top_bar = QHBoxLayout()
        self.lbl_title = QLabel("Preview")
        self.lbl_title.setTextFormat(Qt.TextFormat.PlainText)
        self.lbl_title.setFont(FontManager.get_title_font())
        self.lbl_dimensions = QLabel("0x0 px")
        self.lbl_dimensions.setFont(FontManager.get_body_font())
        self.lbl_dimensions.setStyleSheet(f"color: {ColorPalette.Text.SECONDARY};")
        
        btn_fit = self._create_btn("Fit", self.on_fit_clicked)
        btn_100 = self._create_btn("100%", self.on_zoom_100_clicked)
        btn_200 = self._create_btn("200%", self.on_zoom_200_clicked)
        
        btn_close = self._create_btn("✕ Fechar", self.accept)
        StyleManager.apply_button(btn_close, variant="danger")

        top_bar.addWidget(self.lbl_title)
        top_bar.addSpacing(10)
        top_bar.addWidget(self.lbl_dimensions)
        top_bar.addStretch()
        top_bar.addWidget(btn_fit)
        top_bar.addWidget(btn_100)
        top_bar.addWidget(btn_200)
        top_bar.addSpacing(20)
        top_bar.addWidget(btn_close)
        
        # --- Center View with Navigation ---
        center_layout = QHBoxLayout()
        btn_prev = self._create_btn("◀", self.navigateToPrevious)
        btn_prev.setFixedSize(50, 100)
        StyleManager.apply_button(btn_prev, variant="ghost")
        
        btn_next = self._create_btn("▶", self.navigateToNext)
        btn_next.setFixedSize(50, 100)
        StyleManager.apply_button(btn_next, variant="ghost")
        
        center_layout.addWidget(btn_prev)
        center_layout.addWidget(self.view, 1)
        center_layout.addWidget(btn_next)
        
        # --- Bottom Bar ---
        bottom_bar = QHBoxLayout()
        self.lbl_paper = QLabel("Papel: A4")
        self.lbl_profile = QLabel("Perfil: sRGB")
        self.lbl_status = QLabel("Status: Pronto")
        
        bottom_bar.addWidget(self.lbl_paper)
        bottom_bar.addSpacing(20)
        bottom_bar.addWidget(self.lbl_profile)
        bottom_bar.addStretch()
        bottom_bar.addWidget(self.lbl_status)
        
        # Assemble
        main_layout.addLayout(top_bar)
        main_layout.addLayout(center_layout, 1)
        main_layout.addLayout(bottom_bar)

        self.showFullScreen()

    def _create_btn(self, text, callback) -> QPushButton:
        btn = QPushButton(text)
        btn.clicked.connect(callback)
        StyleManager.apply_button(btn, variant="primary")
        return btn

    def eventFilter(self, watched, event) -> bool:
        if watched is self.view and event.type() == QEvent.Type.Wheel:
            if event.modifiers() == Qt.KeyboardModifier.ControlModifier:
                self.is_fit_mode = False
        return super().eventFilter(watched, event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.is_fit_mode:
            self.view.fit_to_screen()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Right, Qt.Key.Key_PageDown):
            self.navigateToNext()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_PageUp):
            self.navigateToPrevious()
        elif key == Qt.Key.Key_Escape:
            self.accept()
        else:
            super().keyPressEvent(event)

    def navigateToNext(self) -> None:
        self.navigateToIndex(self.current_index + 1)

    def navigateToPrevious(self) -> None:
        self.navigateToIndex(self.current_index - 1)

    def navigateToIndex(self, index: int) -> None:
        if not (0 <= index < len(self.all_paths)) or index == self.current_index:
            return

        self.current_index = index
        file_path = self.all_paths[self.current_index]

        self.lbl_title.setText(f"{os.path.basename(file_path)} ({index + 1}/{len(self.all_paths)})")

        pixmap = self._preloaded_pixmaps.get(index, QPixmap(file_path))

        if pixmap.isNull():
            self.on_image_load_failed(file_path)
        else:
            self.on_image_loaded(pixmap)

        # Pre-load neighbors
        self._preloaded_pixmaps.clear()
        if self.current_index + 1 < len(self.all_paths):
            self._preloaded_pixmaps[self.current_index + 1] = QPixmap(self.all_paths[self.current_index + 1])
        if self.current_index - 1 >= 0:
            self._preloaded_pixmaps[self.current_index - 1] = QPixmap(self.all_paths[self.current_index - 1])

    def on_image_loaded(self, pixmap: QPixmap) -> None:
        self._clear_scene_messages()
        self.pixmap_item.setPixmap(pixmap)
        self.scene.setSceneRect(pixmap.rect())
        self.lbl_dimensions.setText(f"{pixmap.width()} x {pixmap.height()} px")
        if self.is_fit_mode:
            self.view.fit_to_screen()

    def on_image_load_failed(self, path: str) -> None:
        self._clear_scene_messages()
        self.pixmap_item.setPixmap(QPixmap())
        error_text = self.scene.addText(f"Failed to load image:\n{os.path.basename(path)}")
        error_text.setDefaultTextColor(QColor("red"))
        self.lbl_dimensions.setText("0 x 0 px")

    def _clear_scene_messages(self) -> None:
        for item in self.scene.items():
            if isinstance(item, QGraphicsTextItem):
                self.scene.removeItem(item)

    def on_fit_clicked(self) -> None:
        self.is_fit_mode = True
        self.view.fit_to_screen()

    def on_zoom_100_clicked(self) -> None:
        self.is_fit_mode = False
        self.view.set_zoom_level(1.0)

    def on_zoom_200_clicked(self) -> None:
        self.is_fit_mode = False
        self.view.set_zoom_level(2.0)
