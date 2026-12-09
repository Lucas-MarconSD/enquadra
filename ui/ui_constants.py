"""
Photo Batch Pro
================

UI Constants: Centralized constants for UI components.

This file contains all magic numbers and strings related to the UI layer.
Changing these values will automatically update the entire application.
"""
from typing import Final

# Window Sizing
WINDOW_MIN_WIDTH: Final[int] = 1024
WINDOW_MIN_HEIGHT: Final[int] = 768
WINDOW_DEFAULT_WIDTH: Final[int] = 1280
WINDOW_DEFAULT_HEIGHT: Final[int] = 800

# Virtual Queue View - Item Sizing
ITEM_WIDTH: Final[int] = 160
ITEM_HEIGHT: Final[int] = 160
HORIZONTAL_SPACING: Final[int] = 10
VERTICAL_SPACING: Final[int] = 10

# Virtual Queue View - Virtualization
VIRTUALIZATION_BUFFER_ROWS: Final[int] = 2
"""Number of rows to keep in memory as buffer when scrolling."""

WIDGET_CREATION_BATCH_SIZE: Final[int] = 10
"""Number of widgets to create per event loop cycle to avoid freezing the UI."""

# Virtual Queue View - Thumbnail
THUMBNAIL_WIDTH: Final[int] = 140
THUMBNAIL_HEIGHT: Final[int] = 100

# Preview Panel
PREVIEW_THUMBNAIL_WIDTH: Final[int] = 480
PREVIEW_THUMBNAIL_HEIGHT: Final[int] = 320

# Batch Processing
BATCH_SHUTDOWN_TIMEOUT_MS: Final[int] = 30000
"""Timeout in milliseconds for graceful batch shutdown."""

# Toolbar
TOOLBAR_ICON_SIZE: Final[int] = 24

# Status Bar Messages
STATUS_READY: Final[str] = "Ready"
STATUS_SHUTTING_DOWN: Final[str] = "Shutting down workers..."
STATUS_GOODBYE: Final[str] = "Goodbye!"

# Dialog Messages
OPEN_FOLDER_TITLE: Final[str] = "Open Folder"
SEARCH_PLACEHOLDER: Final[str] = "Search images by name..."
