"""
Photo Batch Pro
================

Icon Manager: Provides a centralized way to access application icons.

This utility simplifies icon management, allowing for easier updates or
theming of icons in the future.
"""
import os

from PySide6.QtGui import QIcon

_ICON_BASE_PATH = os.path.join(os.path.dirname(__file__), "..", "assets", "icons")


def get_icon(name: str) -> QIcon:
    """
    Retrieves a QIcon by its name.

    Args:
        name: The filename of the icon (e.g., 'open-folder.svg').

    Returns:
        A QIcon instance for the requested icon. Returns an empty QIcon
        if not found.
    """
    path = os.path.join(_ICON_BASE_PATH, name)
    if not os.path.exists(path):
        # In a real scenario, log this warning
        # logging.warning(f"Icon not found: {path}")
        return QIcon()
    return QIcon(path)
