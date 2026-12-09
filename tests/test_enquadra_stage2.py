from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np
import pytest

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.cache_manager import CacheManager
from core.image_engine.render_pipeline import RenderPipeline
from core.image_engine.vision.composition_analyzer import CompositionAnalyzer, VISION_VERSION
from core.image_engine.vision.face_detector import FaceDetector
from core.image_engine.vision.subject_detector import SubjectDetector
from core.models.image_state import CropState, ImageState
from models.image_item import ImageItem
from workers.vision_worker import VisionWorker


def test_composition_preserves_right_side_person_and_headroom():
    analyzer = CompositionAnalyzer()
    # Pessoa posicionada bem à direita em foto paisagem 1000x500
    faces = [{
        "bbox": [0.78, 0.20, 0.14, 0.28],
        "left_eye": [0.82, 0.29],
        "right_eye": [0.88, 0.29],
        "center": [0.85, 0.34],
    }]
    vision = analyzer.analyze(faces=faces, subject={"center": [0.85, 0.5]})

    # Corte 1:1 (500x500) numa foto 1000x500: jamais deve centralizar em x=250!
    crop = analyzer.get_recommended_crop(vision, 1000, 500, 1.0, orientation="Auto")
    assert crop["width"] == 500 and crop["height"] == 500
    assert crop["x"] >= 460
    assert crop["x"] <= int(0.78 * 1000)
    assert crop["x"] + crop["width"] >= int(0.92 * 1000)


def test_composition_contains_multiple_faces_without_clipping():
    analyzer = CompositionAnalyzer()
    faces = [
        {"bbox": [0.18, 0.20, 0.10, 0.20], "left_eye": [0.21, 0.27], "right_eye": [0.25, 0.27], "center": [0.23, 0.30]},
        {"bbox": [0.65, 0.22, 0.10, 0.20], "left_eye": [0.68, 0.29], "right_eye": [0.72, 0.29], "center": [0.70, 0.32]},
    ]
    vision = analyzer.analyze(faces=faces, subject={"center": [0.5, 0.5]})
    crop = analyzer.get_recommended_crop(vision, 1000, 500, 3 / 2, orientation="↔ Paisagem")
    # 3:2 de 1000x500 -> 750x500; deve conter os dois rostos (180..750)
    assert crop["width"] == 750 and crop["height"] == 500
    assert crop["x"] <= 180
    assert crop["x"] + crop["width"] >= 750


def test_composition_respects_explicit_portrait_vs_landscape():
    analyzer = CompositionAnalyzer()
    vision = analyzer.analyze(faces=[], subject={"center": [0.5, 0.5]})
    # Imagem paisagem 1000x800, formato 10x15 forçado para Retrato (2:3)
    crop_portrait = analyzer.get_recommended_crop(vision, 1000, 800, 10 / 15, orientation="↕ Retrato")
    assert crop_portrait["width"] < crop_portrait["height"]
    assert crop_portrait["height"] == 800

    # Mesmo arquivo forçado para Paisagem (3:2)
    crop_land = analyzer.get_recommended_crop(vision, 1000, 800, 10 / 15, orientation="↔ Paisagem")
    assert crop_land["width"] > crop_land["height"]
    assert crop_land["width"] == 1000


def test_subject_detector_tracks_off_center_element():
    # Imagem 1000x500 toda uniforme à esquerda, objeto de alto contraste à direita
    img = np.full((500, 1000, 3), 240, dtype=np.uint8)
    cv2.rectangle(img, (760, 140), (930, 380), (20, 40, 180), -1)
    cv2.circle(img, (845, 260), 45, (255, 255, 255), 4)

    subject = SubjectDetector().detect(img)
    assert subject["has_subject"] is True
    assert subject["center"][0] > 0.65
    assert subject["bbox"] is not None

    analyzer = CompositionAnalyzer()
    vision = analyzer.analyze(faces=[], subject=subject)
    crop = analyzer.get_recommended_crop(vision, 1000, 500, 1.0, orientation="Auto")
    # O recorte 500x500 precisa se deslocar para a direita, preservando o objeto
    assert crop["x"] > 350
    assert crop["x"] + crop["width"] >= 900


def test_vision_worker_preserves_manual_crop_and_avoids_reanalysis(tmp_path):
    db_path = tmp_path / "cat.db"
    catalog = CatalogManager(db_path)
    cache = CacheManager(tmp_path / "cache")
    try:
        img_path = tmp_path / "foto.jpg"
        cv2.imwrite(str(img_path), np.full((500, 1000, 3), 120, dtype=np.uint8))

        item = ImageItem(name="foto.jpg", path=str(img_path), extension=".jpg", size=100, dimensions=(1000, 500))
        catalog.add_images([item])

        # Marca ajuste manual prévio
        manual_state = ImageState(
            crop=CropState(x=0.12, y=0.0, width=0.5, height=1.0),
            crop_source="manual",
            crop_format_key="10x15 cm|Auto",
        )
        catalog._repository.update_field(item.id, "metadata_json", manual_state.to_json())

        worker = VisionWorker(
            catalog, cache, target_ratio=1.0, orientation="Auto", format_key="10x15 cm|Auto"
        )
        worker.run()

        after = ImageState.from_json(catalog.get_image_data_by_id(item.id)["metadata_json"])
        assert after.vision.get("version") == VISION_VERSION
        # Ajuste manual NÃO foi sobrescrito!
        assert after.crop_source == "manual"
        assert pytest.approx(after.crop.x, abs=1e-4) == 0.12

        # Segunda execução não deve re-detectar faces (já tem version == 2)
        worker.face_detector.detect = MagicMock(side_effect=AssertionError("Não deveria reanalisar"))
        worker.run()

        # RenderPipeline também preserva manual a menos que force=True
        pipeline = RenderPipeline(catalog, None)
        assert pipeline.apply_smart_crop(item.id, 1.0, 1000, 500) is False
        assert pipeline.apply_smart_crop(item.id, 1.0, 1000, 500, force=True) is True
    finally:
        catalog.close()


def test_face_detector_handles_empty_image():
    detector = FaceDetector()
    assert detector.detect(np.zeros((0, 0, 3), dtype=np.uint8)) == []
    detector.close()
