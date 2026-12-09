import numpy as np
from PIL import Image

from core.catalog.catalog_manager import CatalogManager
from core.models.image_state import CropState, ImageState
from models.image_item import ImageItem
from workers.export_worker import ExportWorker


def test_export_worker_smart_frames_off_center_subject_and_writes_dpi_cm(tmp_path):
    src_dir = tmp_path / "src"
    out_dir = tmp_path / "out"
    src_dir.mkdir()

    # Cria foto paisagem 1200x600: esquerda branca, direita com objeto azul forte
    arr = np.full((600, 1200, 3), 245, dtype=np.uint8)
    arr[140:460, 920:1140] = (20, 60, 210)  # RGB azul-escuro à direita
    src_path = src_dir / "retrato_direita.png"
    Image.fromarray(arr, mode="RGB").save(src_path)

    catalog = CatalogManager(tmp_path / "cat.db")
    try:
        item = ImageItem(
            name="retrato_direita.png",
            path=str(src_path),
            extension=".png",
            size=src_path.stat().st_size,
            dimensions=(1200, 600),
        )
        catalog.add_images([item])

        # Exporta em PNG e JPEG usando formato 10x15 cm @ 300 DPI (3:2 -> 1772x1182 px em paisagem)
        # com name_pattern vazio (deve preservar nome original).
        for fmt, ext in (("PNG", ".png"), ("JPEG", ".jpg")):
            worker = ExportWorker(
                catalog_manager=catalog,
                selected_ids=[item.id],
                output_dir=str(out_dir),
                output_format=fmt,
                quality=95,
                target_ratio=10 / 15,
                name_pattern="",
                width_cm=10.0,
                height_cm=15.0,
                dpi=300,
                orientation="Auto",
            )
            results = []
            worker.signals.finished.connect(lambda ok, err: results.append((ok, err)))
            worker.run()

            assert results == [(1, 0)]
            exported_file = out_dir / f"retrato_direita{ext}"
            assert exported_file.exists()

            with Image.open(exported_file) as out_img:
                assert out_img.size == (1772, 1182)
                dpi = out_img.info.get("dpi")
                assert dpi is not None and round(dpi[0]) == 300 and round(dpi[1]) == 300
                # Verifica que o objeto azul da direita foi preservado (não cortado por recorte central!)
                out_arr = np.array(out_img.convert("RGB"))
                blue_pixels = np.sum((out_arr[:, :, 2] > 170) & (out_arr[:, :, 0] < 60))
                assert blue_pixels > 50_000
    finally:
        catalog.close()


def test_export_worker_preserves_manual_crop_and_tracks_errors(tmp_path):
    src_dir = tmp_path / "src"
    out_dir = tmp_path / "out"
    src_dir.mkdir()

    # Foto 1000x500: metade esquerda vermelha, metade direita verde
    arr = np.zeros((500, 1000, 3), dtype=np.uint8)
    arr[:, :500] = (220, 20, 20)
    arr[:, 500:] = (20, 200, 20)
    ok_path = src_dir / "manual_left.png"
    Image.fromarray(arr, mode="RGB").save(ok_path)

    catalog = CatalogManager(tmp_path / "cat.db")
    try:
        item_ok = ImageItem(
            name="manual_left.png",
            path=str(ok_path),
            extension=".png",
            size=100,
            dimensions=(1000, 500),
        )
        item_missing = ImageItem(
            name="missing.jpg",
            path=str(src_dir / "missing.jpg"),
            extension=".jpg",
            size=100,
            dimensions=(1000, 500),
        )
        catalog.add_images([item_ok, item_missing])

        # Operador definiu manualmente a metade esquerda (vermelha) para 3x4/1:1
        manual_state = ImageState(
            crop=CropState(x=0.0, y=0.0, width=0.5, height=1.0),
            crop_source="manual",
            crop_format_key="10x15 cm|Auto",
        )
        catalog._repository.update_field(item_ok.id, "metadata_json", manual_state.to_json())

        events = []
        finished = []
        worker = ExportWorker(
            catalog_manager=catalog,
            selected_ids=[item_ok.id, item_missing.id],
            output_dir=str(out_dir),
            output_format="JPEG",
            quality=95,
            target_ratio=10 / 15,
            name_pattern="{nome_original}",
            width_cm=10.0,
            height_cm=15.0,
            dpi=300,
            orientation="Auto",
        )
        worker.signals.item_processed.connect(lambda i, s: events.append((i, s)))
        worker.signals.finished.connect(lambda ok, err: finished.append((ok, err)))
        worker.run()

        assert events == [(item_ok.id, True), (item_missing.id, False)]
        assert finished == [(1, 1)]

        out_file = out_dir / "manual_left.jpg"
        assert out_file.exists()
        with Image.open(out_file) as res:
            # Crop manual era quadrado (500x500), em Auto -> lado maior/menor igual 1182x1182 ou 1772x1182;
            # O fundamental: 100% da área exportada deve ser vermelha (lado esquerdo manual preservado!)
            arr_out = np.array(res.convert("RGB"))
            assert arr_out[:, :, 0].mean() > 180
            assert arr_out[:, :, 1].mean() < 60
    finally:
        catalog.close()


def test_page_composer_auto_rotates_mismatched_orientation():
    """Fotos retrato em slot paisagem (e vice-versa) devem girar 90 graus sem cortar bordas."""
    from core.layout_engine.page_composer import PageComposer
    from core.layout_engine.page_layout import PageLayout, PlacedPhoto

    # Foto retrato 1000x1500: topo azul, centro verde, base vermelha
    portrait_arr = np.zeros((1500, 1000, 3), dtype=np.uint8)
    portrait_arr[:250, :, 2] = 255
    portrait_arr[250:1250, :, 1] = 255
    portrait_arr[1250:, :, 0] = 255
    portrait_img = Image.fromarray(portrait_arr, mode="RGB")

    page = PageLayout(
        page_number=1,
        preset_id="test_rot",
        dpi=300,
        width_px=2000,
        height_px=1500,
        placed_photos=[
            PlacedPhoto(
                image=portrait_img,
                original_path="portrait_bands.png",
                original_name="portrait_bands.png",
                item_id="p1",
                index=0,
                x_px=50,
                y_px=50,
                width_px=1772,
                height_px=1182,
            )
        ],
    )
    composed = PageComposer.compose(page)
    slot_crop = np.array(composed.crop((50, 50, 50 + 1772, 50 + 1182)).convert("RGB"))
    blue_pixels = np.sum((slot_crop[:, :, 2] > 180) & (slot_crop[:, :, 0] < 60))
    red_pixels = np.sum((slot_crop[:, :, 0] > 180) & (slot_crop[:, :, 2] < 60))
    assert blue_pixels > 10_000
    assert red_pixels > 10_000

    # Caso inverso: foto paisagem 1500x1000 em slot retrato 1182x1772
    landscape_arr = np.zeros((1000, 1500, 3), dtype=np.uint8)
    landscape_arr[:, :250, 2] = 255
    landscape_arr[:, 250:1250, 1] = 255
    landscape_arr[:, 1250:, 0] = 255
    landscape_img = Image.fromarray(landscape_arr, mode="RGB")

    page_inv = PageLayout(
        page_number=1,
        preset_id="test_rot_inv",
        dpi=300,
        width_px=1500,
        height_px=2000,
        placed_photos=[
            PlacedPhoto(
                image=landscape_img,
                original_path="landscape_bands.png",
                original_name="landscape_bands.png",
                item_id="l1",
                index=0,
                x_px=50,
                y_px=50,
                width_px=1182,
                height_px=1772,
            )
        ],
    )
    composed_inv = PageComposer.compose(page_inv)
    slot_crop_inv = np.array(composed_inv.crop((50, 50, 50 + 1182, 50 + 1772)).convert("RGB"))
    blue_inv = np.sum((slot_crop_inv[:, :, 2] > 180) & (slot_crop_inv[:, :, 0] < 60))
    red_inv = np.sum((slot_crop_inv[:, :, 0] > 180) & (slot_crop_inv[:, :, 2] < 60))
    assert blue_inv > 10_000
    assert red_inv > 10_000


def test_export_worker_layout_mode_auto_rotates_portrait_in_landscape_slot(tmp_path, monkeypatch):
    """No modo molde, foto retrato em slot paisagem deve ser girada 90 graus ao exportar."""
    from config import settings
    from core.layout_engine.layout_manager import LayoutManager
    from core.layout_engine.layout_preset import LayoutPreset, PageConfig, PhotoConfig, PlacementConfig

    appdata = tmp_path / "appdata"
    presets_dir = appdata / "presets"
    presets_dir.mkdir(parents=True)
    monkeypatch.setattr(settings, "APP_DATA_DIR", str(appdata))

    preset = LayoutPreset(
        id="molde_paisagem_teste",
        name="Molde Paisagem Teste",
        page=PageConfig(width_cm=21.0, height_cm=29.7, dpi=300, orientation="vertical"),
        photo=PhotoConfig(width_cm=15.0, height_cm=10.0, photos_per_page=1, spacing_cm=0.5),
        placements=[
            PlacementConfig(x_cm=1.0, y_cm=1.0, width_cm=15.0, height_cm=10.0, rotation=90)
        ],
    )
    LayoutManager(presets_dir=presets_dir).save_preset(preset, "molde_paisagem_teste.json")

    src_dir = tmp_path / "src"
    out_dir = tmp_path / "out"
    src_dir.mkdir()

    # Foto retrato 1000x1500: faixa azul no topo, verde no centro, vermelha na base
    arr = np.zeros((1500, 1000, 3), dtype=np.uint8)
    arr[:220, :, 2] = 255
    arr[220:1280, :, 1] = 255
    arr[1280:, :, 0] = 255
    portrait_path = src_dir / "retrato_molde.png"
    Image.fromarray(arr, mode="RGB").save(portrait_path)

    catalog = CatalogManager(tmp_path / "cat_layout.db")
    try:
        item = ImageItem(
            name="retrato_molde.png",
            path=str(portrait_path),
            extension=".png",
            size=portrait_path.stat().st_size,
            dimensions=(1000, 1500),
        )
        catalog.add_images([item])

        worker = ExportWorker(
            catalog_manager=catalog,
            selected_ids=[item.id],
            output_dir=str(out_dir),
            output_format="JPEG",
            quality=95,
            target_ratio=10 / 15,
            name_pattern="",
            layout_preset_id="molde_paisagem_teste",
            project_name="TestMolde",
            orientation="Vertical",
        )
        results = []
        worker.signals.finished.connect(lambda ok, err: results.append((ok, err)))
        worker.run()

        assert results == [(1, 0)]
        out_page = out_dir / "TestMolde_Pagina_01.jpg"
        assert out_page.exists()

        with Image.open(out_page) as page_img:
            page_arr = np.array(page_img.convert("RGB"))
            # Slot ocupa ~ (118..1890, 118..1299) em 300 DPI; tanto azul quanto vermelho devem sobreviver
            blue_pixels = np.sum((page_arr[:, :, 2] > 180) & (page_arr[:, :, 0] < 60))
            red_pixels = np.sum((page_arr[:, :, 0] > 180) & (page_arr[:, :, 2] < 60))
            assert blue_pixels > 50_000
            assert red_pixels > 50_000
    finally:
        catalog.close()


def test_layout_editor_rotate_slot_preserves_pixmap_and_persists_rotation(tmp_path):
    """Ao girar um slot no editor, mantém a foto vinculada, gira o preview 90° e salva rotação no preset."""
    import os
    from PySide6.QtGui import QImage, QPainter, QPixmap
    from PySide6.QtWidgets import QApplication, QStyleOptionGraphicsItem

    from core.layout_editor_app.controller import LayoutEditorController
    from core.layout_engine.layout_manager import LayoutManager
    from ui.layout_editor.page_canvas import PageCanvas

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    _app = QApplication.instance() or QApplication([])

    presets_dir = tmp_path / "presets"
    presets_dir.mkdir()
    layout_manager = LayoutManager(presets_dir=presets_dir)
    controller = LayoutEditorController(layout_manager)
    canvas = PageCanvas(controller)
    controller.document.document_changed.connect(canvas.refresh_slots)
    controller.document.slots_generated.connect(canvas.refresh_slots)
    canvas.refresh_page()

    # Cria slot padrão (retrato 10x15) e vincula imagem retrato (100x150: azul no topo, verde no meio, vermelho na base)
    controller.add_empty_slot()
    slot = controller.document.slots[0]
    orig_w, orig_h = slot.width_cm, slot.height_cm

    portrait_arr = np.zeros((150, 100, 3), dtype=np.uint8)
    portrait_arr[:30, :, 2] = 255
    portrait_arr[30:120, :, 1] = 255
    portrait_arr[120:, :, 0] = 255
    img_path = tmp_path / "slot_portrait.png"
    Image.fromarray(portrait_arr, mode="RGB").save(img_path)

    pix = QPixmap(str(img_path))
    assert not pix.isNull()
    controller.assign_photo_to_slot(
        slot.id,
        {"id": "img1", "name": "slot_portrait.png", "path": str(img_path), "pixmap": pix},
    )

    # Gira slot para paisagem (dimensões trocam, _rotation = 90)
    controller.rotate_slot(slot.id)
    assert (slot.width_cm, slot.height_cm) == (orig_h, orig_w)
    assert getattr(slot, "_rotation", 0) == 90

    # Verifica se o item no canvas preservou o pixmap após refresh_slots
    item = canvas.slot_items[slot.id]
    assert item.pixmap is not None and not item.pixmap.isNull()
    assert item.width_px > item.height_px

    # Renderiza SlotGraphicsItem.paint e garante rotação visual (ambas as faixas azul e vermelha aparecem)
    target_img = QImage(int(item.width_px), int(item.height_px), QImage.Format.Format_ARGB32)
    target_img.fill(0)
    painter = QPainter(target_img)
    try:
        item.paint(painter, QStyleOptionGraphicsItem(), None)
    finally:
        painter.end()

    ptr = target_img.constBits()
    rendered = np.frombuffer(ptr, dtype=np.uint8).reshape((target_img.height(), target_img.width(), 4))
    # ARGB32 little-endian -> BGRA: canal 0 = B, canal 2 = R
    blue_px = np.sum((rendered[:, :, 0] > 180) & (rendered[:, :, 2] < 60))
    red_px = np.sum((rendered[:, :, 2] > 180) & (rendered[:, :, 0] < 60))
    assert blue_px > 5_000
    assert red_px > 5_000

    # Salva preset e confirma persistência de rotation=90 e dimensões trocadas
    assert controller.save_preset("Preset Rotacionado") is True
    loaded = layout_manager.get_preset_by_id("preset_rotacionado")
    assert loaded is not None
    assert len(loaded.placements) == 1
    assert loaded.placements[0].rotation == 90
    assert (loaded.placements[0].width_cm, loaded.placements[0].height_cm) == (orig_h, orig_w)


