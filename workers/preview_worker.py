"""
Workers: Preview Worker
=======================

Worker responsible for generating thumbnails and previews in the background.
"""
import logging
from pathlib import Path
from PySide6.QtCore import QObject, Signal, Slot

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.cache_manager import CacheManager
from core.image_engine.preview_generator import PreviewGenerator

logger = logging.getLogger(__name__)

class PreviewWorker(QObject):
    """
    A QObject worker that runs in a background thread to generate image previews
    and thumbnails without blocking the UI.
    """
    finished = Signal()
    progress = Signal(int)  # Reports progress as a percentage

    def __init__(
        self,
        catalog_manager: CatalogManager,
        cache_manager: CacheManager,
        parent: QObject | None = None
    ):
        super().__init__(parent)
        self.catalog_manager = catalog_manager
        self.cache_manager = cache_manager
        self.preview_generator = PreviewGenerator()
        self._is_running = True

    @Slot()
    def run(self):
        """
        The main work method. Iterates through all catalog images and generates
        previews/thumbnails if they are missing.
        """
        logger.info("PreviewWorker started.")
        
        # Fetch all image data at once to avoid N+1 queries.
        all_image_data = self.catalog_manager.get_paginated_view_data(
            0, self.catalog_manager.get_image_count()
        )
        
        total_images = len(all_image_data)
        if total_images == 0:
            logger.info("No images in catalog. PreviewWorker finished.")
            self.finished.emit()
            return

        batch_updated_ids = []
        thumbnails_generated = 0

        for i, image_data in enumerate(all_image_data):
            if not self._is_running:
                logger.info("PreviewWorker interrupted.")
                break
            
            if self._process_image(image_data):
                batch_updated_ids.append(image_data.get("id"))
                thumbnails_generated += 1
                
            # Report progress and emit batch updates
            if len(batch_updated_ids) >= 20:
                self.catalog_manager.items_updated.emit(batch_updated_ids)
                batch_updated_ids.clear()
            
            progress_percent = int((i + 1) / total_images * 100)
            self.progress.emit(progress_percent)
            
        if batch_updated_ids:
            self.catalog_manager.items_updated.emit(batch_updated_ids)

        logger.info(f"--- PREVIEW WORKER AUDIT ---")
        logger.info(f"Imagens recebidas pelo worker: {total_images}")
        logger.info(f"Thumbnails geradas com sucesso: {thumbnails_generated}")
        logger.info("PreviewWorker finished its run.")
        self.finished.emit()

    def _process_image(self, image_data: dict) -> bool:
        """
        Generates and saves thumbnail and preview for a single image.
        Returns True if a thumbnail was generated and updated.
        """
        image_id = image_data.get("id")
        original_path_str = image_data.get("path")

        if not image_id or not original_path_str:
            logger.warning(f"Missing id or path in image_data: {image_data}")
            return False

        updated = False
        # Backfill de dimensões caso o catálogo antigo tenha registros com width/height == 0.
        if not image_data.get("width") or not image_data.get("height"):
            from core.image_engine.plugin_manager import PluginManager
            decoder = PluginManager().get_decoder_for_extension(Path(original_path_str).suffix.lower())
            if decoder:
                img_size = decoder.load_size(original_path_str)
                if img_size:
                    self.catalog_manager._repository.update_dimensions(
                        image_id, img_size.width(), img_size.height()
                    )
                    updated = True

        # 1. Process Thumbnail
        thumb_path = self.cache_manager.get_thumbnail_path(original_path_str)
        if not thumb_path.exists():
            if self.preview_generator.generate_thumbnail(Path(original_path_str), thumb_path):
                self.catalog_manager.update_thumbnail_path(image_id, str(thumb_path), emit_signal=False)
                updated = True

        # 2. Process Preview (can be added later)
        # preview_path = self.cache_manager.get_preview_path(original_path_str)
        # if not preview_path.exists():
        #     if self.preview_generator.generate_preview(Path(original_path_str), preview_path):
        #         self.catalog_manager.update_preview_path(image_id, str(preview_path))
        
        return updated


    @Slot()
    def stop(self):
        """Stops the worker."""
        self._is_running = False
