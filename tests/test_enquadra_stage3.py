import os

import pytest
from PIL import Image
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.gpu_accelerator import GpuAccelerator
from core.image_engine.render_pipeline import RenderPipeline
from core.models.image_state import CropState, ImageState
from models.image_item import ImageItem
from ui.widgets.preview_panel import PreviewPanel


def _ensure_qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_render_pipeline_include_crop_toggle_and_manual_isolation(tmp_path):
    catalog = CatalogManager(tmp_path / "cat.db")
    try:
        p1 = tmp_path / "a.jpg"
        p2 = tmp_path / "b.jpg"
        Image.new("RGB", (800, 400), "blue").save(p1)
        Image.new("RGB", (800, 400), "green").save(p2)

        item1 = ImageItem(name="a.jpg", path=str(p1), extension=".jpg", size=100, dimensions=(800, 400))
        item2 = ImageItem(name="b.jpg", path=str(p2), extension=".jpg", size=100, dimensions=(800, 400))
        catalog.add_images([item1, item2])

        pipeline = RenderPipeline(catalog, GpuAccelerator())
        updated = []
        catalog.items_updated.connect(lambda ids: updated.extend(ids))

        assert pipeline.save_manual_crop(item1.id, 0.5, 0.0, 0.5, 1.0, format_key="1:1|Auto") is True
        assert item1.id in updated

        # Original sem corte mantém 800x400; resultado final aplica o corte 400x400
        full_img = pipeline.render_image(item1.id, include_crop=False)
        cropped_img = pipeline.render_image(item1.id, include_crop=True)
        assert full_img.size == (800, 400)
        assert cropped_img.size == (400, 400)

        # Item 2 não foi afetado pelo ajuste manual do item 1
        state2 = ImageState.from_json(catalog.get_image_data_by_id(item2.id)["metadata_json"])
        assert state2.crop is None
        assert state2.crop_source == "auto"
    finally:
        catalog.close()


def test_preview_panel_manual_commit_and_mode_switch(tmp_path):
    _ensure_qapp()
    catalog = CatalogManager(tmp_path / "cat.db")
    try:
        p1 = tmp_path / "foto.jpg"
        Image.new("RGB", (1000, 500), "purple").save(p1)
        item = ImageItem(name="foto.jpg", path=str(p1), extension=".jpg", size=100, dimensions=(1000, 500))
        catalog.add_images([item])

        pipeline = RenderPipeline(catalog, GpuAccelerator())
        panel = PreviewPanel(pipeline)
        panel.set_print_settings("10x15 cm", 300, "Auto")
        panel.current_image_id = item.id

        # Simula render concluído em modo Enquadramento (Original)
        qimg = QImage(1000, 500, QImage.Format.Format_RGB888)
        panel._on_render_finished(item.id, qimg, False)
        assert panel.view.crop_overlay.isVisible() is True

        # Simula operador arrastando caixa manualmente
        panel._on_manual_crop_committed(0.25, 0.0, 0.5, 1.0)
        saved = ImageState.from_json(catalog.get_image_data_by_id(item.id)["metadata_json"])
        assert saved.crop_source == "manual"
        assert pytest.approx(saved.crop.x, abs=1e-4) == 0.25
        assert "Manual" in panel.lbl_crop_status.text()

        # Modo Resultado Final oculta caixa interativa
        panel._show_result_mode = True
        panel._on_render_finished(item.id, QImage(500, 500, QImage.Format.Format_RGB888), True)
        assert panel.view.crop_overlay.isVisible() is False
    finally:
        catalog.close()
