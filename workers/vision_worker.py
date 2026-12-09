import logging
import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from PySide6.QtCore import QObject, QSize, Signal

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.cache_manager import CacheManager
from core.image_engine.plugin_manager import PluginManager
from core.image_engine.vision.composition_analyzer import CompositionAnalyzer, VISION_VERSION
from core.image_engine.vision.face_detector import FaceDetector
from core.image_engine.vision.subject_detector import SubjectDetector
from core.models.image_state import CropState, ImageState

logger = logging.getLogger(__name__)

ANALYSIS_MAX_SIZE = QSize(640, 640)


class VisionWorker(QObject):
    """
    Background worker that runs OpenCV face/eye/saliency analysis and stores
    the resulting composition metadata (and optional auto crop) in SQLite.
    """

    started = Signal()
    progress = Signal(int, int)       # current, total
    item_analyzed = Signal(str)       # image_id
    finished = Signal()
    error = Signal(str)

    def __init__(
        self,
        catalog_manager: CatalogManager,
        cache_manager: CacheManager,
        target_ratio: float | None = None,
        orientation: str = "Auto",
        format_key: str = "",
        target_ids: list[str] | None = None,
        parent: QObject | None = None,
    ):
        super().__init__(parent)
        self.catalog_manager = catalog_manager
        self.cache_manager = cache_manager
        self.target_ratio = target_ratio
        self.orientation = orientation
        self.format_key = format_key
        self.target_ids = target_ids
        self.is_running = True

        self.face_detector = FaceDetector()
        self.subject_detector = SubjectDetector()
        self.analyzer = CompositionAnalyzer()
        self.plugin_manager = PluginManager()

    def _load_analysis_frame(self, image_data: dict) -> Optional[np.ndarray]:
        """
        Carrega uma versão até 640px (respeitando EXIF) via PluginManager para
        detecção facial muito mais precisa que em miniaturas de 200px, com fallback
        para o thumbnail em cache.
        """
        original_path = image_data.get("path")
        if original_path and Path(original_path).exists():
            ext = Path(original_path).suffix.lower()
            decoder = self.plugin_manager.get_decoder_for_extension(ext)
            if decoder:
                qimg, _, _ = decoder.load_image(original_path, requested_size=ANALYSIS_MAX_SIZE)
                if qimg and not qimg.isNull():
                    from PIL.ImageQt import fromqimage

                    pil_img = fromqimage(qimg).convert("RGB")
                    rgb = np.array(pil_img)
                    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

        thumbnail_path = image_data.get("thumbnail_path")
        if not thumbnail_path and original_path:
            thumb = self.cache_manager.get_thumbnail_path(original_path)
            if thumb and Path(thumb).exists():
                thumbnail_path = str(thumb)

        if thumbnail_path:
            return self._read_image(thumbnail_path)
        return None

    def analyze_item_sync(
        self,
        img_id: str,
        target_ratio: float | None = None,
        orientation: str = "Auto",
        format_key: str = "",
    ) -> ImageState | None:
        """
        Analisa (se ainda não tiver visão atualizada) e aplica o enquadramento
        automático para um item, respeitando ajustes manuais.
        """
        image_data = self.catalog_manager.get_image_data_by_id(img_id)
        if not image_data:
            return None

        state = ImageState.from_json(image_data.get("metadata_json"))
        changed = False

        if not state.vision or state.vision.get("version") != VISION_VERSION:
            cv_img = self._load_analysis_frame(image_data)
            if cv_img is None:
                logger.warning(f"VisionWorker could not read image for {img_id}")
                return state

            faces = self.face_detector.detect(cv_img)
            subject = self.subject_detector.detect(cv_img)
            state.vision = self.analyzer.analyze(faces, subject)
            changed = True

        ratio = target_ratio if target_ratio is not None else self.target_ratio
        if ratio and state.crop_source != "manual":
            w = image_data.get("width") or 0
            h = image_data.get("height") or 0
            if (w <= 0 or h <= 0) and image_data.get("path"):
                dec = self.plugin_manager.get_decoder_for_extension(
                    Path(image_data["path"]).suffix.lower()
                )
                sz = dec.load_size(image_data["path"]) if dec else None
                if sz:
                    w, h = sz.width(), sz.height()
                    self.catalog_manager._repository.update_dimensions(img_id, w, h)
            if w > 0 and h > 0:
                eff_key = format_key or self.format_key
                if state.crop is None or (eff_key and state.crop_format_key != eff_key):
                    crop_px = self.analyzer.get_recommended_crop(
                        state.vision, w, h, ratio, orientation=orientation
                    )
                    state.crop = CropState(
                        x=crop_px["x"] / w,
                        y=crop_px["y"] / h,
                        width=crop_px["width"] / w,
                        height=crop_px["height"] / h,
                    )
                    state.crop_source = "auto"
                    if eff_key:
                        state.crop_format_key = eff_key
                    changed = True

        if changed:
            self.catalog_manager._repository.update_field(
                img_id, "metadata_json", state.to_json()
            )
        return state

    def run(self):
        """Main execution loop for processing vision data."""
        self.started.emit()
        logger.info("VisionWorker started.")

        try:
            all_ids = (
                list(self.target_ids)
                if self.target_ids is not None
                else self.catalog_manager.get_all_image_ids()
            )
            total = len(all_ids)
            if not all_ids:
                logger.info("No images in catalog. VisionWorker finished.")
                self.finished.emit()
                return

            processed_count = 0
            for idx, img_id in enumerate(all_ids):
                if not self.is_running:
                    logger.info("VisionWorker interrupted.")
                    break

                prev = self.catalog_manager.get_image_data_by_id(img_id)
                prev_json = prev.get("metadata_json") if prev else None
                state = self.analyze_item_sync(
                    img_id,
                    target_ratio=self.target_ratio,
                    orientation=self.orientation,
                    format_key=self.format_key,
                )
                if state is not None:
                    processed_count += 1
                    if state.to_json() != prev_json:
                        self.item_analyzed.emit(img_id)

                self.progress.emit(idx + 1, total)
                time.sleep(0.005)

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
