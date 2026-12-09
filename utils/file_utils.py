"""
Photo Batch Pro
================

File Utilities: Helper functions for file and path operations.
"""
import os
from typing import List

from PySide6.QtCore import QUrl

# Set of supported image file extensions (case-insensitive)
# Includes common raster formats and some RAW formats.
SUPPORTED_IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff",
    ".cr2", ".nef", ".arw", ".dng"
}


def is_image_file(filename: str) -> bool:
    """Checks if a filename has a supported image extension using PluginManager."""
    if not filename:
        return False
    _, ext = os.path.splitext(filename)
    from core.image_engine.plugin_manager import PluginManager
    ext_without_dot = ext.lstrip('.').lower()
    decoder = PluginManager().get_decoder_for_extension(ext_without_dot)
    return decoder is not None


def get_local_file_paths(urls: List[QUrl]) -> List[str]:
    """
    Converts a list of QUrls to a list of local file paths.
    Filters out non-local files.
    """
    paths = []
    for url in urls:
        if url.isLocalFile():
            paths.append(url.toLocalFile())
    return paths
