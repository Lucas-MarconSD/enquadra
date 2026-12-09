"""
Photo Batch Pro
================

Image Item Widget: Custom widget for the grid view.
"""
import logging
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QMouseEvent
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QCheckBox,
    QFrame
)

from ui.ui_constants import (
    THUMBNAIL_WIDTH,
    THUMBNAIL_HEIGHT,
    ITEM_WIDTH,
    ITEM_HEIGHT,
)
from ui.widgets.crop_overlay_widget import CropOverlayWidget
from core.image_quality.quality_analyzer import QualityAnalyzer
from core.image_quality.quality_result import QualityLevel

logger = logging.getLogger(__name__)

class ImageItemWidget(QFrame):
    """
    A lightweight widget to display a single image thumbnail and name.
    It is a "dumb" widget configured by its parent view.
    """
    clicked = Signal(str)  # Emits the item_id
    selection_changed = Signal(str, bool) # Emits item_id, is_selected

    def __init__(self, parent=None):
        super().__init__(parent)
        self.item_id: str | None = None
        self.original_width: int = 0
        self.original_height: int = 0
        self._setup_ui()
        self.setMouseTracking(True)

    def _setup_ui(self) -> None:
        """Initializes the UI components of the widget."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(4)
        self.setLayout(layout)

        # Thumbnail Container
        self.thumbnail_container = QWidget()
        self.thumbnail_container.setFixedSize(THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT)
        
        self.thumbnail_label = QLabel(self.thumbnail_container)
        self.thumbnail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail_label.setFixedSize(THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT)
        from core.ui import StyleManager
        StyleManager.apply_thumbnail_default(self.thumbnail_label)

        # Crop Overlay
        self.crop_overlay = CropOverlayWidget(self.thumbnail_container)
        self.crop_overlay.setFixedSize(THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT)

        # Overlay Checkbox (Top-Left)
        self.checkbox = QCheckBox(self.thumbnail_container)
        self.checkbox.move(8, 8)
        self.checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
        # Modern, discreet checkbox. Transparent when unchecked, solid blue when checked.
        StyleManager.apply_thumbnail_checkbox(self.checkbox)
        self.checkbox.toggled.connect(self._on_checkbox_toggled)

        # Overlay Dimension Label (Bottom-Right)
        self.dimension_label = QLabel("...", self.thumbnail_container)
        self.dimension_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)
        StyleManager.apply_thumbnail_dimension(self.dimension_label)
        # Position will be updated in resizeEvent or manually
        self.dimension_label.move(THUMBNAIL_WIDTH - 60, THUMBNAIL_HEIGHT - 20)
        self.dimension_label.setFixedSize(55, 16)
        font = self.dimension_label.font()
        font.setPointSize(7)
        self.dimension_label.setFont(font)
        self.dimension_label.setVisible(False) # Hide by default unless it has a crop

        self.name_label = QLabel("...")
        self.name_label.setTextFormat(Qt.TextFormat.PlainText)  # nomes de arquivo nunca são HTML
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_label.setWordWrap(True)

        layout.addWidget(self.thumbnail_container)
        layout.addWidget(self.name_label)

        self.clear()

    def set_item_data(self, item_id: str, name: str, dimensions: str = "", is_selected: bool = False, original_width: int = 0, original_height: int = 0):
        """Configures the widget with basic data."""
        self.item_id = item_id
        self.original_width = original_width
        self.original_height = original_height
        self.name_label.setText(name)
        if dimensions:
            self.dimension_label.setText(dimensions)
            self.dimension_label.setVisible(True)
        else:
            self.dimension_label.setText("")
            self.dimension_label.setVisible(False)
        
        # Block signals to prevent emitting selection_changed during setup
        self.checkbox.blockSignals(True)
        self.checkbox.setChecked(is_selected)
        self._update_selection_style(is_selected)
        self.checkbox.blockSignals(False)
        
        self.setVisible(True)

    def _update_selection_style(self, selected: bool):
        """Updates the visual border of the thumbnail when selected via QSS."""
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)
        
        from core.ui import StyleManager
        StyleManager.apply_thumbnail_selection(self.thumbnail_label, selected)

    def evaluate_quality(self, width_cm: float, height_cm: float, dpi: int = 300):
        if not self.original_width or not self.original_height:
            return
            
        result = QualityAnalyzer.analyze(
            self.original_width, self.original_height, 
            width_cm, height_cm, dpi
        )
        
        # Determine border color
        color = "#007acc"
        if result.level == QualityLevel.WARNING:
            color = "#f39c12" # yellow/orange
        elif result.level == QualityLevel.CRITICAL:
            color = "#e74c3c" # red
            
        if self.checkbox.isChecked():
            from core.ui import StyleManager
            StyleManager.apply_thumbnail_selection(self.thumbnail_label, True, color)
            
        tooltip = (
            f"<b>Resolução original:</b> {self.original_width}x{self.original_height}<br>"
            f"<b>Recomendado:</b> {result.required_width_px}x{result.required_height_px}<br>"
            f"<i>{result.message}</i>"
        )
        self.thumbnail_label.setToolTip(tooltip)
        
    def clear_quality(self):
        self.thumbnail_label.setToolTip("")
        self._update_selection_style(self.checkbox.isChecked())

    def set_thumbnail(self, pixmap: QPixmap):
        """Sets the thumbnail pixmap."""
        if not pixmap.isNull():
            # Scale the pixmap to fit the label while maintaining aspect ratio
            scaled_pix = pixmap.scaled(
                self.thumbnail_label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.thumbnail_label.setPixmap(scaled_pix)
            self.crop_overlay.set_image_size(scaled_pix.size())

    def clear(self):
        """Resets the widget to an empty, invisible state."""
        self.item_id = None
        self.thumbnail_label.clear()
        from core.ui import StyleManager
        StyleManager.apply_thumbnail_default(self.thumbnail_label)
        self.name_label.setText("...")
        self.dimension_label.setText("")
        self.checkbox.blockSignals(True)
        self.checkbox.setChecked(False)
        self.checkbox.blockSignals(False)
        self.setVisible(False)

    def is_selected(self) -> bool:
        """Returns True if the widget is selected."""
        return self.checkbox.isChecked()

    def set_selected(self, selected: bool):
        """Programmatically sets the selection state."""
        self.checkbox.setChecked(selected)
        self._update_selection_style(selected)

    def _on_checkbox_toggled(self, checked: bool):
        """Handles the internal checkbox toggle."""
        self._update_selection_style(checked)
        if self.item_id:
            self.selection_changed.emit(self.item_id, checked)

    def set_crop_ratio(self, ratio: float | None):
        """Sets the crop ratio for the visual overlay."""
        self.crop_overlay.set_crop_ratio(ratio)

    def set_crop_box(
        self,
        crop_box: tuple[float, float, float, float] | None,
        crop_source: str = "auto",
    ):
        """Sets the exact normalized crop box (auto or manual) on the thumbnail."""
        self.crop_overlay.set_crop_box(crop_box, crop_source)

    def apply_crop_from_metadata(self, metadata_json: str | None) -> None:
        """Updates thumbnail overlay from persisted ImageState metadata_json."""
        if not metadata_json:
            self.crop_overlay.set_crop_box(None, "auto")
            return
        from core.models.image_state import ImageState
        state = ImageState.from_json(metadata_json)
        if state.crop:
            self.crop_overlay.set_crop_box(
                (state.crop.x, state.crop.y, state.crop.width, state.crop.height),
                state.crop_source,
            )
        else:
            self.crop_overlay.set_crop_box(None, "auto")

    def mousePressEvent(self, event: QMouseEvent):
        """Emits a signal when the widget is clicked."""
        if self.item_id:
            self.clicked.emit(self.item_id)
            # Also toggle selection on click if desired, 
            # but usually clicking the item itself just selects it for preview
            # and clicking the checkbox marks it for batch processing.
            # I will leave the click for preview only for now.
        super().mousePressEvent(event)