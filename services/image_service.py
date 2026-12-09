"""
This module provides a service to orchestrate image loading, caching, and pre-loading.
"""
from PySide6.QtCore import QObject, Signal, QThreadPool
from services.image_cache_service import ImageCacheService
from workers.image_loader_worker import ImageLoaderWorker

class ImageService(QObject):
    """
    A service that acts as a central point for all image-related operations.
    It uses workers for background loading and a cache for performance.
    """
    image_loaded = Signal(str, object)  # file_path, image_data
    image_load_error = Signal(str, str) # file_path, error_message

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cache_service = ImageCacheService(max_size=50) # Cache up to 50 full images
        self.thread_pool = QThreadPool()
        # Set max thread count to a reasonable number, e.g., 4
        self.thread_pool.setMaxThreadCount(4)

    def request_image(self, file_path: str):
        """
        Requests an image. The service will either retrieve it from the cache
        or schedule a worker to load it from disk.
        """
        # 1. Check cache first
        cached_image = self.cache_service.get(file_path)
        if cached_image is not None:
            self.image_loaded.emit(file_path, cached_image)
            return

        # 2. If not in cache, load from disk using a worker
        worker = ImageLoaderWorker(file_path)
        worker.signals.finished.connect(self._on_loading_finished)
        worker.signals.error.connect(self._on_loading_error)
        self.thread_pool.start(worker)

    def _on_loading_finished(self, file_path: str, image_data: object):
        """
        Slot for worker's finished signal. Caches the image and emits the service signal.
        """
        self.cache_service.put(file_path, image_data)
        self.image_loaded.emit(file_path, image_data)

    def _on_loading_error(self, file_path: str, error_message: str):
        """
        Slot for worker's error signal. Emits the service error signal.
        """
        self.image_load_error.emit(file_path, error_message)
