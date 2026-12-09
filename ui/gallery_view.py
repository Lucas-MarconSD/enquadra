"""
UI: Gallery View
================

A truly virtualized gallery view for displaying thousands of images
from the database catalog without high memory usage.
"""
import logging
import math
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QRect, Signal, Slot
from PySide6.QtGui import QPixmap, QPainter
from PySide6.QtWidgets import QAbstractScrollArea, QWidget

from core.catalog.catalog_manager import CatalogManager
from ui.ui_constants import (
    ITEM_WIDTH,
    ITEM_HEIGHT,
    HORIZONTAL_SPACING,
    VERTICAL_SPACING,
)
from ui.widgets.image_item_widget import ImageItemWidget

logger = logging.getLogger(__name__)

class GalleryView(QAbstractScrollArea):
    """
    A scroll area that efficiently displays items from the database catalog
    by only loading data for the visible portion of the viewport.
    """
    item_clicked = Signal(str)

    def __init__(self, catalog_manager: CatalogManager, parent: QWidget | None = None):
        super().__init__(parent)
        self.catalog_manager = catalog_manager

        # --- Layout & Sizing ---
        self.item_size = QSize(ITEM_WIDTH, ITEM_HEIGHT)
        self.h_spacing = HORIZONTAL_SPACING
        self.v_spacing = VERTICAL_SPACING
        self._columns = 0
        self._total_items = 0
        self._item_rects: list[QRect] = []

        # --- Virtualization State ---
        self._active_widgets: dict[str, ImageItemWidget] = {}
        self._visible_item_data: dict[str, dict] = {}
        self.selected_ids: set[str] = set()
        self.current_crop_ratio: float | None = None
        self.current_width_cm: float | None = None
        self.current_height_cm: float | None = None
        self.current_crop_format_str: str = ""

        self._connect_signals()

        # The viewport is where the widgets will live
        self.setViewport(QWidget(self))
        self.viewport().setMouseTracking(True)
        
        self.verticalScrollBar().valueChanged.connect(self._on_scroll)
        
        self.reload_items()

    def reload_catalog(self):
        """Re-initializes the view with a new catalog manager."""
        self._connect_signals()
        self.selected_ids.clear()
        self.reload_items()

    def _connect_signals(self):
        """Connect to the catalog manager to be notified of data changes."""
        if self.catalog_manager:
            self.catalog_manager.catalog_changed.connect(self.reload_items)
            self.catalog_manager.items_updated.connect(self._on_items_updated)

    @Slot()
    def select_all(self):
        """Selects all items currently in the catalog."""
        if not self.catalog_manager:
            return
        # A simple way to select all is to fetch all IDs from the catalog.
        all_ids = self.catalog_manager.get_all_image_ids()
        self.selected_ids = set(all_ids)
        # Update currently visible widgets
        for item_id, widget in self._active_widgets.items():
            widget.set_selected(True)
            widget.set_crop_ratio(self.current_crop_ratio)
            widget.dimension_label.setText(self.current_crop_format_str)
            widget.dimension_label.setVisible(bool(self.current_crop_ratio))
            if self.current_width_cm and self.current_height_cm:
                widget.evaluate_quality(self.current_width_cm, self.current_height_cm)
        logger.info(f"Selected all {len(self.selected_ids)} items.")

    @Slot()
    def deselect_all(self):
        """Deselects all items."""
        self.selected_ids.clear()
        for item_id, widget in self._active_widgets.items():
            widget.set_selected(False)
            widget.set_crop_ratio(None)
            widget.dimension_label.setVisible(False)
            widget.clear_quality()
        logger.info("Deselected all items.")

    @Slot(str)
    def set_global_crop_format(self, format_str: str):
        """Sets the global crop format and updates all selected items instantly."""
        # Map stores: (ratio, width_cm, height_cm)
        format_map = {
            "10x15 cm": (2/3, 10.0, 15.0),
            "13x18 cm": (13/18, 13.0, 18.0),
            "15x21 cm": (15/21, 15.0, 21.0),
            "20x30 cm": (2/3, 20.0, 30.0),
            "3x4": (3/4, 3.0, 4.0),
            "A4": (1/1.414, 21.0, 29.7),
            "A3": (1/1.414, 29.7, 42.0),
            "A3+": (1/1.44, 32.9, 48.3)
        }
        
        self.current_crop_ratio = None
        self.current_width_cm = None
        self.current_height_cm = None
        self.current_crop_format_str = format_str if format_str else ""
        
        for key, val in format_map.items():
            if key in format_str:
                self.current_crop_ratio, self.current_width_cm, self.current_height_cm = val
                break
                
        if self.current_crop_ratio is None:
            import re
            m = re.search(r'([\d\.]+)x([\d\.]+) cm', format_str.replace(',', '.'))
            if m:
                w, h = float(m.group(1)), float(m.group(2))
                self.current_crop_ratio = min(w, h) / max(w, h) if w != h else 1.0 # usually ratio is shortest / longest for portrait logic, wait, in map 10x15 is 2/3. So w/h.
                self.current_crop_ratio = w / h if h != 0 else 1.0
                self.current_width_cm = w
                self.current_height_cm = h
                
        # Update all active widgets that are selected
        for item_id, widget in self._active_widgets.items():
            if item_id in self.selected_ids:
                widget.set_crop_ratio(self.current_crop_ratio)
                # Show the text dimension
                widget.dimension_label.setText(format_str)
                widget.dimension_label.setVisible(bool(self.current_crop_ratio))
                
                if self.current_width_cm and self.current_height_cm:
                    widget.evaluate_quality(self.current_width_cm, self.current_height_cm)
                else:
                    widget.clear_quality()

    @Slot(str, bool)
    def _on_selection_changed(self, item_id: str, is_selected: bool):
        """Updates the internal set when a widget is manually checked/unchecked."""
        if is_selected:
            self.selected_ids.add(item_id)
            widget = self._active_widgets.get(item_id)
            if widget:
                widget.set_crop_ratio(self.current_crop_ratio)
                widget.dimension_label.setText(self.current_crop_format_str)
                widget.dimension_label.setVisible(bool(self.current_crop_ratio))
                if self.current_width_cm and self.current_height_cm:
                    widget.evaluate_quality(self.current_width_cm, self.current_height_cm)
        else:
            self.selected_ids.discard(item_id)
            widget = self._active_widgets.get(item_id)
            if widget:
                widget.set_crop_ratio(None)
                widget.dimension_label.setVisible(False)
                widget.clear_quality()

    @Slot()
    def reload_items(self):
        """
        Reloads the entire view. Fetches the new total item count
        and recalculates the layout without destroying widgets manually
        (let the virtualizer handle it).
        """
        logger.debug("Reloading all items in GalleryView.")
        if self.catalog_manager:
            self._total_items = self.catalog_manager.get_image_count()
        else:
            self._total_items = 0
        
        logger.info(f"--- GALLERY VIEW AUDIT ---")
        logger.info(f"Quantidade carregada pela GalleryView: {self._total_items}")
        
        # Clear visible data cache to force a refresh on next update
        self._visible_item_data.clear()
        
        self.recalculate_layout()

    def recalculate_layout(self):
        """
        Recalculates column count and the total height of the scroll area
        based on the current viewport width and total item count.
        """
        viewport_width = self.viewport().width()
        logger.debug(f"recalculate_layout called. viewport_width={viewport_width}, total_items={self._total_items}")
        if viewport_width == 0:
            return

        self._columns = max(1, math.floor((viewport_width - self.h_spacing) / (self.item_size.width() + self.h_spacing)))
        
        total_rows = math.ceil(self._total_items / self._columns) if self._columns > 0 else 0
        total_height = total_rows * (self.item_size.height() + self.v_spacing) + self.v_spacing
        
        self.verticalScrollBar().setRange(0, max(0, total_height - self.viewport().height()))
        
        # Smooth Scrolling Configuration
        self.verticalScrollBar().setSingleStep(30)
        # Use a fraction of the viewport for page step to make pg-down smoother
        self.verticalScrollBar().setPageStep(self.viewport().height() // 2)
        
        self.update_visible_widgets()

    def update_visible_widgets(self):
        """
        The core of the virtualization. Determines which items should be
        visible and creates/updates/destroys widgets accordingly.
        """
        logger.debug(f"update_visible_widgets called. total_items={self._total_items}, columns={self._columns}")
        if not self.catalog_manager or self._total_items == 0 or self._columns == 0:
            return

        scroll_y = self.verticalScrollBar().value()
        viewport_height = self.viewport().height()
        row_height = self.item_size.height() + self.v_spacing

        # Calculate the range of visible item indices
        first_visible_row = max(0, math.floor(scroll_y / row_height))
        last_visible_row = math.ceil((scroll_y + viewport_height) / row_height)
        
        start_index = first_visible_row * self._columns
        # Limit to the actual number of items
        end_index = min(self._total_items, (last_visible_row + 1) * self._columns)
        
        logger.debug(f"visible rows: {first_visible_row} to {last_visible_row}. start={start_index}, end={end_index}")
        
        # Fetch the data for the visible items from the database
        limit = end_index - start_index
        if limit <= 0:
            return

        self._visible_item_data = {
            item['id']: item for item in self.catalog_manager.get_paginated_view_data(start_index, limit)
        }
        visible_ids = set(self._visible_item_data.keys())

        # Destroy widgets that are no longer visible
        ids_to_destroy = set(self._active_widgets.keys()) - visible_ids
        for item_id in ids_to_destroy:
            widget = self._active_widgets.pop(item_id)
            widget.setParent(None)
            widget.deleteLater()

        # Create or update widgets for visible items
        for i, item_id in enumerate(visible_ids):
            item_data = self._visible_item_data[item_id]
            
            # Calculate widget geometry
            current_index = start_index + i
            row = current_index // self._columns
            col = current_index % self._columns
            x = self.h_spacing + col * (self.item_size.width() + self.h_spacing)
            y = self.v_spacing + row * (self.item_size.height() + self.v_spacing)
            
            rect = QRect(x, y, self.item_size.width(), self.item_size.height())

            widget = self._active_widgets.get(item_id)
            if not widget:
                # Create a new widget if it doesn't exist
                widget = self._create_widget(item_id, item_data)
            
            # Update its position relative to the scrollbar
            widget.setGeometry(rect.translated(0, -scroll_y))

    def _create_widget(self, item_id: str, item_data: dict) -> ImageItemWidget:
        """Creates and configures a new ImageItemWidget."""
        logger.debug(f"Creating widget for item_id={item_id}, name={item_data.get('name')}")
        widget = ImageItemWidget(parent=self.viewport())
        
        # Determine selection state
        is_selected = item_id in self.selected_ids
        
        dim_str = self.current_crop_format_str if (is_selected and self.current_crop_ratio) else ""
        
        widget.set_item_data(
            item_id, 
            item_data.get('name', ''), 
            dimensions=dim_str,
            is_selected=is_selected,
            original_width=item_data.get('width', 0),
            original_height=item_data.get('height', 0)
        )
        
        if is_selected:
            widget.set_crop_ratio(self.current_crop_ratio)
            if self.current_width_cm and self.current_height_cm:
                widget.evaluate_quality(self.current_width_cm, self.current_height_cm)
        
        # Load the thumbnail from the cached path
        thumb_path_str = item_data.get('thumbnail_path')
        if thumb_path_str and Path(thumb_path_str).exists():
            widget.set_thumbnail(QPixmap(thumb_path_str))
        
        widget.clicked.connect(self.item_clicked)
        widget.selection_changed.connect(self._on_selection_changed)
        
        self._active_widgets[item_id] = widget
        widget.show()
        return widget

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.recalculate_layout()

    @Slot(int)
    def _on_scroll(self, value):
        self.update_visible_widgets()

    @Slot(list)
    def _on_items_updated(self, updated_ids: list[str]):
        """
        Handles updates for specific items, e.g., when a thumbnail is generated.
        Fetches data in a single batch to be efficient.
        """
        # Filter for only the widgets that are currently active/visible
        ids_to_update = [item_id for item_id in updated_ids if item_id in self._active_widgets]
        if not ids_to_update or not self.catalog_manager:
            return

        # Fetch data for all visible, updated items in one query
        updated_items_data = self.catalog_manager.get_images_by_ids(ids_to_update)

        for item_data in updated_items_data:
            item_id = item_data.get('id')
            widget = self._active_widgets.get(item_id)
            if widget:
                thumb_path_str = item_data.get('thumbnail_path')
                if thumb_path_str and Path(thumb_path_str).exists():
                    widget.set_thumbnail(QPixmap(thumb_path_str))
                        
    def paintEvent(self, event):
        # The base class QAbstractScrollArea does not have a default paintEvent that works
        # well with a custom viewport widget. We can add a simple background paint here if needed.
        # Or simply pass to avoid any default painting.
        pass

