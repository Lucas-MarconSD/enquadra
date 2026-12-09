"""
Photo Batch Pro
================

Thumbnail Service: Manages background thumbnail generation and caching.
"""
import logging
from PySide6.QtCore import QObject, Signal, QThreadPool, QSize
from PySide6.QtGui import QImage

from services.image_cache_service import ImageCacheService
from workers.thumbnail_worker import ThumbnailWorker

logger = logging.getLogger(__name__)

class ThumbnailService(QObject):
    """
    A service for managing background thumbnail generation and caching.
    """
    thumbnail_ready = Signal(str, QImage)  # item_id, image
    thumbnail_error = Signal(str, str)      # item_id, error_message

    def __init__(self, cache_size: int = 200, parent=None):
        super().__init__(parent)
        self.cache = ImageCacheService(max_size=cache_size)
        self.thread_pool = QThreadPool()
        # Set max threads to a reasonable number to avoid overwhelming the system
        # Using half of the available cores is a safe default.
        self.thread_pool.setMaxThreadCount(max(1, self.thread_pool.maxThreadCount() // 2))
        logger.info(f"ThumbnailService initialized with a cache of {cache_size} and {self.thread_pool.maxThreadCount()} threads.")

    def request_thumbnail(self, item_id: str, path: str, size: QSize):
        """
        Requests a thumbnail for a given path.
        It first checks the cache. If not found, it starts a background worker.
        """
        cache_key = f"{path}_{size.width()}x{size.height()}"
        cached_image = self.cache.get(cache_key)
        if cached_image:
            logger.debug(f"Cache hit for thumbnail: {item_id}")
            self.thumbnail_ready.emit(item_id, cached_image)
            return

        logger.debug(f"Cache miss for thumbnail: {item_id}. Starting worker.")
        worker = ThumbnailWorker(item_id, path, size)
        worker.signals.finished.connect(self._on_thumbnail_finished)
        worker.signals.error.connect(self.thumbnail_error) # Can connect directly
        self.thread_pool.start(worker)

    def _on_thumbnail_finished(self, item_id: str, path: str, size: QSize, image: QImage, original_size: QSize, duration: float):
        """
        Slot for when a worker successfully generates a thumbnail.
        Caches the result and emits the thumbnail_ready signal.
        """
        # --- PERF METRICS (temporary) ---
        logger.info(
            f"[PERF] ThumbnailWorker for {item_id} finished in {duration:.4f}s. "
            f"Original size: {original_size.width()}x{original_size.height()}."
        )
        # --- END PERF METRICS ---

        cache_key = f"{path}_{size.width()}x{size.height()}"
        logger.debug(f"Worker finished for {item_id}. Caching with key: {cache_key}")
        self.cache.put(cache_key, image)
        self.thumbnail_ready.emit(item_id, image)
        
    def shutdown(self):
        """Waits for all threads to finish."""
        logger.info("Shutting down ThumbnailService thread pool.")
        self.thread_pool.waitForDone()
