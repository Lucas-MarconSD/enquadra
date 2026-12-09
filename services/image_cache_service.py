"""
This module defines the LRU (Least Recently Used) cache for storing image data.
"""
import collections
import threading


class ImageCacheService:
    """
    Manages an in-memory LRU cache for images (QImage, QPixmap) to
    minimize disk I/O and improve performance.
    Thread-safe for concurrent access from multiple worker threads.
    """
    def __init__(self, max_size: int = 100):
        self.max_size = max_size
        self.cache = collections.OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str):
        """
        Retrieves an item from the cache. Returns None if not found.
        Thread-safe.
        """
        with self._lock:
            if key not in self.cache:
                return None
            self.cache.move_to_end(key)
            return self.cache[key]

    def put(self, key: str, value: object):
        """
        Adds an item to the cache. If the cache is full, the least recently
        used item is removed.
        Thread-safe.
        """
        with self._lock:
            self.cache[key] = value
            self.cache.move_to_end(key)
            if len(self.cache) > self.max_size:
                self.cache.popitem(last=False)

    def clear(self):
        """
        Clears all items from the cache.
        Thread-safe.
        """
        with self._lock:
            self.cache.clear()
