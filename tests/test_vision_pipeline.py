import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.cache_manager import CacheManager
from core.image_engine.render_pipeline import RenderPipeline
from core.models.image_state import ImageState
from models.image_item import ImageItem
from workers.vision_worker import VisionWorker


def test_vision_pipeline_integration():
    """
    Simulates the flow: FolderScanner -> CatalogManager -> VisionWorker -> RenderPipeline
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        db_path = tmp / "test_vision_pipeline.db"
        catalog = CatalogManager(db_path)
        cache = CacheManager(tmp / "test_cache")

        try:
            img_path = str(tmp / "fake_img.jpg")
            img_data = np.zeros((100, 100, 3), dtype=np.uint8)
            cv2.imwrite(img_path, img_data)

            item = ImageItem(
                name="fake_img.jpg",
                path=img_path,
                extension=".jpg",
                size=1024,
            )
            catalog.add_images([item])

            cache.get_thumbnail_path = MagicMock(return_value=Path(img_path))

            worker = VisionWorker(catalog, cache)
            worker.run()

            db_data = catalog.get_image_data_by_id(item.id)
            state = ImageState.from_json(db_data["metadata_json"])
            assert state.vision is not None
            assert "center" in state.vision.get("subject_center", {}) or state.vision.get("subject_center") is not None

            pipeline = RenderPipeline(catalog, None)
            success = pipeline.apply_smart_crop(item.id, target_ratio=1.0, image_width=100, image_height=100)
            assert success is True

            db_data = catalog.get_image_data_by_id(item.id)
            state = ImageState.from_json(db_data["metadata_json"])
            assert state.crop is not None
            assert state.crop.width == 1.0
            assert state.crop.height == 1.0
        finally:
            catalog.close()
