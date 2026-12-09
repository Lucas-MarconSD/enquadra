from pathlib import Path

import pytest
from PIL import Image

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.plugins.qt_decoder import QtImageDecoder
from core.image_quality.print_formats import (
    parse_print_format,
    resolve_orientation_dims,
    target_pixels_for_print,
)
from core.models.image_state import CropState, ImageState
from workers.folder_scanner_worker import FolderScannerWorker
from PySide6.QtCore import QSize


def test_print_format_parsing_and_pixels():
    assert parse_print_format("3x4 cm") == (3.0, 4.0)
    assert parse_print_format("5x7 cm") == (5.0, 7.0)
    assert parse_print_format("10x15 cm") == (10.0, 15.0)
    assert parse_print_format("12,5x18 cm") == (12.5, 18.0)
    assert parse_print_format("invalido") is None

    # Auto adapta para foto paisagem vs retrato
    assert resolve_orientation_dims(10.0, 15.0, 4000, 3000, "Auto") == (15.0, 10.0)
    assert resolve_orientation_dims(10.0, 15.0, 3000, 4000, "Auto") == (10.0, 15.0)
    assert resolve_orientation_dims(10.0, 15.0, 4000, 3000, "↕ Retrato") == (10.0, 15.0)
    assert resolve_orientation_dims(10.0, 15.0, 3000, 4000, "↔ Paisagem") == (15.0, 10.0)

    w_px, h_px = target_pixels_for_print(10.0, 15.0, 300, 3000, 4000, "Auto")
    assert (w_px, h_px) == (1182, 1772)


def test_qt_decoder_respects_exif_orientation_and_rejects_corrupt(tmp_path):
    img_path = tmp_path / "rotated.jpg"
    # Cria imagem 200x100 com tag EXIF Orientation = 6 (90 deg CW -> visual 100x200)
    img = Image.new("RGB", (200, 100), (20, 120, 220))
    exif = Image.Exif()
    exif[0x0112] = 6
    img.save(img_path, format="JPEG", exif=exif.tobytes())

    decoder = QtImageDecoder()
    size = decoder.load_size(str(img_path))
    assert size is not None
    assert (size.width(), size.height()) == (100, 200)

    qimg, orig_size, err = decoder.load_image(str(img_path), requested_size=QSize(50, 50))
    assert err == ""
    assert qimg is not None
    # Deve preservar proporção 1:2 (25x50), sem distorcer para 50x50
    assert (qimg.width(), qimg.height()) == (25, 50)

    bad_path = tmp_path / "corrupt.jpg"
    bad_path.write_bytes(b"nao sou um jpeg valido")
    assert decoder.load_size(str(bad_path)) is None


def test_folder_scanner_populates_dimensions_and_counts_invalid(tmp_path):
    valid_img = tmp_path / "ok.png"
    Image.new("RGB", (640, 480), "red").save(valid_img)
    corrupt_img = tmp_path / "broken.jpg"
    corrupt_img.write_bytes(b"broken")
    (tmp_path / "notes.txt").write_text("ignorar")

    catalog = CatalogManager(tmp_path / "cat.db")
    try:
        summaries = []
        worker = FolderScannerWorker(str(tmp_path), catalog)
        worker.scan_summary.connect(lambda a, s, inv: summaries.append((a, s, inv)))
        worker.run()

        assert summaries == [(1, 0, 1)]
        assert catalog.get_image_count() == 1
        ids = catalog.get_all_image_ids()
        data = catalog.get_image_data_by_id(ids[0])
        assert (data["width"], data["height"]) == (640, 480)
    finally:
        catalog.close()


def test_image_state_crop_source_roundtrip_and_sanitization():
    state = ImageState(
        crop=CropState(x=0.1, y=0.2, width=0.5, height=0.5),
        crop_source="manual",
        crop_format_key="10x15 cm|Auto",
    )
    loaded = ImageState.from_json(state.to_json())
    assert loaded.crop_source == "manual"
    assert loaded.crop_format_key == "10x15 cm|Auto"

    bad = ImageState.from_json('{"crop_source": "invalid_value", "crop_format_key": 123}')
    assert bad.crop_source == "auto"
    assert bad.crop_format_key == ""
