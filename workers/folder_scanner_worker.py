"""
Photo Batch Pro
================

Folder Scanner Worker: Scans a folder for images in the background.
"""
import logging
import os
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.plugin_manager import PluginManager
from models.image_item import ImageItem
from workers.base_worker import BaseWorker

logger = logging.getLogger(__name__)

# Process images in batches to avoid holding too many in memory
SCAN_BATCH_SIZE = 100

class FolderScannerWorker(BaseWorker):
    """
    A worker that recursively scans a directory for supported image files
    and adds them to the central catalog.
    """
    scan_summary = Signal(int, int, int)  # added_count, skipped_existing, invalid_count

    def __init__(
        self,
        folder_path: str,
        catalog_manager: CatalogManager,
        parent: QObject | None = None
    ):
        super().__init__(parent)
        self.folder_path = folder_path
        self.catalog_manager = catalog_manager
        self.is_running = True

    def run(self) -> None:
        """
        Scans the folder, creates ImageItem objects, and adds them to the catalog.
        """
        self.started.emit()
        start_time = time.perf_counter()
        logger.info(f"Starting folder scan for: {self.folder_path}")
        
        files_found = 0
        valid_images = 0
        saved_to_db = 0
        skipped_existing = 0
        invalid_images = 0
        plugin_manager = PluginManager()
        
        try:
            image_batch = []
            # Get a set of paths that are already in the DB for this folder for quick checks
            logger.debug(f"Fetching existing paths for folder: {self.folder_path}")
            existing_paths = {
                os.path.normpath(p)
                for p in self.catalog_manager._repository.get_all_image_paths_in_folder(self.folder_path)
            }
            logger.info(f"Found {len(existing_paths)} existing images in catalog for this folder tree.")

            for root, dirs, files in os.walk(self.folder_path):
                if not self.is_running:
                    logger.info("Folder scan interrupted by user.")
                    break
                
                logger.debug(f"Scanning directory: {root}. Found {len(dirs)} sub-dirs and {len(files)} files.")

                for filename in files:
                    if not self.is_running:
                        break

                    files_found += 1
                    path_str = os.path.normpath(os.path.join(root, filename))
                    if path_str in existing_paths:
                        skipped_existing += 1
                        logger.debug(f"Skipping known file: {path_str}")
                        continue

                    path_obj = Path(path_str)
                    file_ext = path_obj.suffix.lower()
                    decoder = plugin_manager.get_decoder_for_extension(file_ext)

                    if decoder is not None:
                        img_size = decoder.load_size(path_str)
                        if img_size is None:
                            invalid_images += 1
                            logger.warning(f"Invalid or unreadable image skipped: {path_str}")
                            continue
                        valid_images += 1
                        logger.debug(f"Found valid image: {filename} ({img_size.width()}x{img_size.height()})")
                        try:
                            stat = os.stat(path_str)
                            item = ImageItem(
                                name=filename,
                                path=path_str,
                                extension=file_ext,
                                size=stat.st_size,
                                dimensions=(img_size.width(), img_size.height()),
                                created_date=datetime.fromtimestamp(stat.st_ctime),
                            )
                            image_batch.append(item)
                            logger.debug(f"Added {filename} to current batch.")

                            if len(image_batch) >= SCAN_BATCH_SIZE:
                                logger.info(f"Submitting batch of {len(image_batch)} images to CatalogManager.")
                                self.catalog_manager.add_images(image_batch)
                                saved_to_db += len(image_batch)
                                image_batch.clear()

                        except (OSError, ValueError) as e:
                            invalid_images += 1
                            logger.warning(f"Could not process file {path_str}: {e}")
                    else:
                        logger.debug(f"Ignoring non-image file: {filename} (Ext: {file_ext})")
            
            # Add any remaining images in the last batch
            if image_batch:
                logger.info(f"Submitting final batch of {len(image_batch)} images.")
                self.catalog_manager.add_images(image_batch)
                saved_to_db += len(image_batch)

        except Exception as e:
            logger.error(f"Error during folder scan: {e}", exc_info=True)
            self.error.emit(str(e))
        finally:
            duration = time.perf_counter() - start_time
            logger.info(f"--- FOLDER SCAN AUDIT ---")
            logger.info(f"Arquivos encontrados: {files_found}")
            logger.info(f"Imagens validas: {valid_images}")
            logger.info(f"Gravadas no SQLite: {saved_to_db} (inválidas/ilegíveis: {invalid_images})")
            logger.info(f"Tempo total: {duration:.4f}s")
            self.scan_summary.emit(saved_to_db, skipped_existing, invalid_images)
            self.finished.emit()
            
    def stop(self):
        self.is_running = False
