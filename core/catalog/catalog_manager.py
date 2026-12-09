"""
Core Catalog: Catalog Manager
=============================

High-level service for managing the image catalog. This is the main
interface for the UI and workers to interact with the catalog.
"""
import logging
from pathlib import Path
from PySide6.QtCore import QObject, Signal

from core.catalog.database import initialize_database
from core.catalog.image_repository import ImageRepository
from models.image_item import ImageItem

logger = logging.getLogger(__name__)

class CatalogManager(QObject):
    """
    Orchestrates catalog operations and notifies the UI of changes.
    This replaces the old in-memory QueueManager.
    """
    # Signals to notify the UI about changes to the catalog
    catalog_changed = Signal()  # Emitted when items are added, removed, or the DB is reset
    items_updated = Signal(list)  # Emitted with a list of updated item IDs

    def __init__(self, database_path: Path, parent: QObject | None = None):
        super().__init__(parent)
        try:
            self._conn = initialize_database(database_path)
            self._repository = ImageRepository(self._conn)
            logger.info("CatalogManager initialized successfully.")
        except ConnectionError as e:
            logger.fatal(f"Could not initialize CatalogManager: {e}")
            # In a real app, you might want to show an error dialog and exit
            raise

    def add_images(self, items: list[ImageItem]):
        """Adds a list of ImageItem objects to the database."""
        if not items:
            return

        for item in items:
            self._repository.add_or_update_image(item)
        
        logger.info(f"Processed {len(items)} images for the catalog.")
        self.catalog_changed.emit()

    def get_image_count(self) -> int:
        """Returns the total number of images in the catalog."""
        return self._repository.get_image_count()
        
    def get_all_image_ids(self) -> list[str]:
        """Returns a list of all image IDs in the catalog."""
        return self._repository.get_all_image_ids()
        
    def get_paginated_view_data(
        self, offset: int, limit: int, search_query: str = ""
    ) -> list[dict]:
        """Gets a page of data required for the gallery view."""
        return self._repository.get_paginated_images(offset, limit, search_query=search_query)

    def get_all_summaries(self, search_query: str = "") -> list[dict]:
        """Retorna metadados leves para contagem, filtros de qualidade e modelo virtual."""
        return self._repository.get_all_summaries(search_query=search_query)

    def remove_images(self, image_ids: list[str]) -> int:
        """Remove imagens apenas do catálogo da sessão, preservando os originais."""
        removed = self._repository.delete_by_ids(image_ids)
        if removed:
            self.catalog_changed.emit()
        return removed

    def get_images_by_ids(self, image_ids: list[str]) -> list[dict[str, any]]:
        """Retrieves full data for a list of image IDs."""
        return self._repository.get_images_by_ids(image_ids)

    def get_image_data_by_id(self, image_id: str):
        """Retrieves all data for a single image by its ID."""
        return self._repository.get_image_by_id(image_id)

    def update_thumbnail_path(self, image_id: str, thumb_path: str, emit_signal: bool = True):
        """Updates the thumbnail path for an image and optionally notifies listeners."""
        self._repository.update_field(image_id, "thumbnail_path", thumb_path)
        if emit_signal:
            self.items_updated.emit([image_id])

    def close(self):
        """Closes the database connection."""
        if hasattr(self, "_repository") and self._repository:
            with self._repository._lock:
                self._repository._closed = True
                if self._conn:
                    self._conn.close()
                    logger.info("Database connection closed.")
        elif self._conn:
            self._conn.close()
            logger.info("Database connection closed.")

