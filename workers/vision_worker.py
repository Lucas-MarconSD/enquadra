"""
Vision Worker
=============

Processes images in the background to extract AI metadata (composition, subject, faces).
"""
import logging
import cv2
import numpy as np
import time
from typing import Optional

from PySide6.QtCore import QObject, Signal

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.cache_manager import CacheManager
from core.models.image_state import ImageState

from core.image_engine.vision.face_detector import FaceDetector
from core.image_engine.vision.subject_detector import SubjectDetector
from core.image_engine.vision.composition_analyzer import CompositionAnalyzer

logger = logging.getLogger(__name__)

class VisionWorker(QObject):
    """
    Background worker that runs OpenCV/MediaPipe analysis on thumbnails
    and stores the resulting metadata in the Catalog database.
    """
    started = Signal()
    finished = Signal()
    error = Signal(str)

    def __init__(self, catalog_manager: CatalogManager, cache_manager: CacheManager, parent: QObject | None = None):
        super().__init__(parent)
        self.catalog_manager = catalog_manager
        self.cache_manager = cache_manager
        self.is_running = True
        
        # Instantiate Vision Engine components
        self.face_detector = FaceDetector()
        self.subject_detector = SubjectDetector()
        self.analyzer = CompositionAnalyzer()

    def run(self):
        """Main execution loop for processing vision data."""
        self.started.emit()
        logger.info("VisionWorker started.")

        try:
            # 1. Fetch all image IDs
            all_ids = self.catalog_manager.get_all_image_ids()
            if not all_ids:
                logger.info("No images in catalog. VisionWorker finished.")
                self.finished.emit()
                return

            # Batch processing to avoid long UI freezes if DB calls are heavy
            # We process them chunk by chunk
            processed_count = 0
            
            for img_id in all_ids:
                if not self.is_running:
                    logger.info("VisionWorker interrupted.")
                    break

                # 2. Check if we need to process this image
                image_data = self.catalog_manager.get_image_data_by_id(img_id)
                if not image_data:
                    continue
                    
                state_json = image_data.get("metadata_json")
                state = ImageState.from_json(state_json)
                
                # If vision data already exists, skip it
                if state.vision and "face_detected" in state.vision:
                    continue
                    
                # 3. Load Thumbnail (not the full image)
                thumbnail_path = image_data.get("thumbnail_path")
                if not thumbnail_path:
                    # O cache é indexado pelo caminho ORIGINAL da imagem (não pelo id).
                    original_path = image_data.get("path")
                    if not original_path:
                        continue
                    thumb = self.cache_manager.get_thumbnail_path(original_path)
                    if not thumb.exists():
                        continue
                    thumbnail_path = str(thumb)

                # 4. Read thumbnail using OpenCV
                cv_img = self._read_image(thumbnail_path)
                if cv_img is None:
                    logger.warning(f"VisionWorker could not read thumbnail at {thumbnail_path} for {img_id}")
                    continue
                    
                # 5. Run Vision Models
                faces = self.face_detector.detect(cv_img)
                subject = self.subject_detector.detect(cv_img)
                vision_data = self.analyzer.analyze(faces, subject)
                
                # 6. Save back to ImageState
                state.vision = vision_data
                new_json = state.to_json()
                self.catalog_manager._repository.update_field(img_id, "metadata_json", new_json)
                
                processed_count += 1
                
                # Small sleep to prevent starving the UI thread
                time.sleep(0.01)

            logger.info(f"VisionWorker finished its run. Processed {processed_count} images.")
        except Exception as e:
            logger.error(f"VisionWorker encountered an error: {e}", exc_info=True)
            self.error.emit(str(e))
        finally:
            self.face_detector.close()
            self.finished.emit()
            
    @staticmethod
    def _read_image(path) -> Optional[np.ndarray]:
        """
        Lê uma imagem com OpenCV de forma compatível com caminhos Unicode no
        Windows (cv2.imread falha com caracteres não-ASCII).
        """
        try:
            data = np.fromfile(str(path), dtype=np.uint8)
            if data.size == 0:
                return None
            return cv2.imdecode(data, cv2.IMREAD_COLOR)
        except OSError:
            return None

    def stop(self):
        """Stops the worker gracefully."""
        self.is_running = False
