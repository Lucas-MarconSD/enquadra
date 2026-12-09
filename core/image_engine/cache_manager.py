"""
Image Engine: Cache Manager
===========================

Manages the persistent file-based cache for thumbnails and previews.
"""
import hashlib
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

class CacheManager:
    """
    Handles the creation of cache directories and provides paths for cached items.
    """

    def __init__(self, cache_base_dir: Path):
        self.base_dir = cache_base_dir
        self.thumbnails_dir = self.base_dir / "thumbnails"
        self.previews_dir = self.base_dir / "previews"
        self._create_cache_dirs()

    def _create_cache_dirs(self):
        """Creates the cache directories if they don't exist."""
        try:
            self.thumbnails_dir.mkdir(parents=True, exist_ok=True)
            self.previews_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"Cache directories ensured at {self.base_dir}")
        except OSError as e:
            logger.error(f"Failed to create cache directories: {e}")
            raise

    def _get_cache_filename(self, original_path: str) -> str:
        """
        Creates a unique, filesystem-safe filename for a cached image
        by hashing its original path and (when accessible) mtime + size
        to avoid serving stale thumbnails if the file changes on disk.
        """
        key = original_path
        try:
            st = os.stat(original_path)
            key = f"{original_path}|{st.st_mtime_ns}|{st.st_size}"
        except OSError:
            pass
        path_hash = hashlib.sha256(key.encode('utf-8')).hexdigest()
        original_extension = Path(original_path).suffix
        return f"{path_hash}{original_extension}"

    def get_thumbnail_path(self, original_path: str) -> Path:
        """
        Returns the full path for a thumbnail associated with the original image.
        """
        filename = self._get_cache_filename(original_path)
        return self.thumbnails_dir / filename

    def get_preview_path(self, original_path: str) -> Path:
        """
        Returns the full path for a preview associated with the original image.
        """
        filename = self._get_cache_filename(original_path)
        return self.previews_dir / filename

    def check_thumbnail_exists(self, original_path: str) -> bool:
        """Checks if a thumbnail exists for the given original path."""
        return self.get_thumbnail_path(original_path).exists()

    def check_preview_exists(self, original_path: str) -> bool:
        """Checks if a preview exists for the given original path."""
        return self.get_preview_path(original_path).exists()
