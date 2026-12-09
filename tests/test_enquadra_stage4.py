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
