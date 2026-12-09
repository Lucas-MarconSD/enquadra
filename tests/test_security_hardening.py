import os
from pathlib import Path

import pytest
from PIL import Image

from config import settings
from core.catalog.catalog_manager import CatalogManager
from core.image_engine.cache_manager import CacheManager
from core.layout_engine.layout_manager import LayoutManager, slugify_preset_id
from core.layout_engine.layout_preset import LayoutPreset
from core.models.image_state import ImageState
from core.session.photo_session import PhotoSession
from models.image_item import ImageItem
from utils.path_safety import is_within, safe_filename, unique_path
from workers.export_worker import ExportWorker


# --- safe_filename -----------------------------------------------------------

@pytest.mark.parametrize("hostile", [
    "..\\..\\Documentos\\x",
    "../../etc/passwd",
    "C:\\Windows\\system32\\evil",
    "/abs/path",
    "a|b?c*d",
])
def test_safe_filename_has_no_separators(hostile):
    result = safe_filename(hostile)
    assert "/" not in result and "\\" not in result and ":" not in result
    assert result not in ("", ".", "..")


def test_safe_filename_fallback_and_reserved():
    assert safe_filename("") == "sem_titulo"
    assert safe_filename("..") == "sem_titulo"
    assert safe_filename("CON") == "_CON"


# --- is_within / unique_path -------------------------------------------------

def test_is_within(tmp_path):
    assert is_within(tmp_path, tmp_path / "a.jpg")
    assert not is_within(tmp_path, tmp_path / ".." / "outside.jpg")


def test_unique_path_never_overwrites(tmp_path):
    first = tmp_path / "foto.jpg"
    first.write_bytes(b"x")
    second = unique_path(first)
    assert second != first and second.name == "foto_1.jpg"
    second.write_bytes(b"y")
    assert unique_path(first).name == "foto_2.jpg"


# --- presets -----------------------------------------------------------------

def test_slugify_preset_id():
    assert slugify_preset_id("Meu Preset 10x15") == "meu_preset_10x15"
    assert "/" not in slugify_preset_id("../../x") and "\\" not in slugify_preset_id("..\\..\\x")
    assert slugify_preset_id("") == "preset"


def test_layout_manager_defaults_to_app_data_dir(monkeypatch, tmp_path):
    fake_app_data = tmp_path / "appdata"
    monkeypatch.setattr(settings, "APP_DATA_DIR", str(fake_app_data))
    manager = LayoutManager()
    assert Path(manager.presets_dir).resolve().parent == fake_app_data.resolve()


def test_save_and_delete_preset_stay_inside_dir(tmp_path):
    presets_dir = tmp_path / "presets"
    manager = LayoutManager(str(presets_dir))
    path = manager.save_preset(LayoutPreset(), "../../evil")
    assert os.path.dirname(os.path.realpath(path)) == os.path.realpath(presets_dir)
    assert not (tmp_path / "evil.json").exists()
    assert manager.delete_preset("../../evil") is True
    assert manager.delete_preset("../../nao_existe") is False


def test_preset_roundtrip_is_valid():
    preset = LayoutPreset()
    assert LayoutPreset.from_json(preset.to_json()).page.dpi == preset.page.dpi


@pytest.mark.parametrize("patch", [
    ('"dpi": 300', '"dpi": 1000000'),
    ('"width_cm": 21.0', '"width_cm": 1e9'),
    ('"dpi": 300', '"dpi": 0'),
])
def test_preset_rejects_extreme_values(patch):
    raw = LayoutPreset().to_json().replace(*patch, 1)
    with pytest.raises(ValueError):
        LayoutPreset.from_json(raw)


# --- sessões e estado --------------------------------------------------------

def test_session_id_must_be_uuid():
    session = PhotoSession.from_dict({"session_id": "../../evil", "name": "x", "root_path": "."})
    assert "/" not in session.session_id and ".." not in session.session_id


@pytest.mark.parametrize("raw_json", [
    "not-json",
    "[1, 2, 3]",
    '{"tone": "invalid"}',
    '{"tone": {"brightness": 0.2, "extra_field": 1}, "unknown": true}',
])
def test_image_state_from_json_handles_malformed_input(raw_json):
    state = ImageState.from_json(raw_json)
    assert isinstance(state, ImageState)


# --- exportação, cache e repositório -----------------------------------------

def test_export_worker_resolves_safely_and_prepares_rgba(tmp_path):
    db_path = tmp_path / "cat.db"
    catalog = CatalogManager(db_path)
    try:
        src = tmp_path / "foto.jpg"
        src.write_bytes(b"original")
        worker = ExportWorker(
            catalog_manager=catalog,
            selected_ids=[],
            output_dir=str(tmp_path),
            output_format="JPEG",
            quality=150,
            target_ratio=None,
            name_pattern="../../foto",
        )
        assert worker.quality == 100
        resolved = worker._resolve_output_path(safe_filename("../../foto") + ".jpg", source_path=str(src))
        assert is_within(tmp_path, resolved)
        assert resolved != src

        rgba = Image.new("RGBA", (10, 10), (255, 0, 0, 128))
        rgb = ExportWorker._prepare_for_format(rgba, "JPEG")
        assert rgb.mode == "RGB"
    finally:
        catalog.close()


def test_cache_manager_invalidates_on_file_change(tmp_path):
    cache = CacheManager(tmp_path / "cache")
    img = tmp_path / "pic.jpg"
    img.write_bytes(b"v1")
    first = cache.get_thumbnail_path(str(img))
    img.write_bytes(b"v2-modified")
    second = cache.get_thumbnail_path(str(img))
    assert first != second


def test_repository_escapes_like_wildcards(tmp_path):
    catalog = CatalogManager(tmp_path / "cat.db")
    try:
        item_a = ImageItem(name="a.jpg", path=r"C:\100%_fotos\a.jpg", extension=".jpg", size=10)
        item_b = ImageItem(name="b.jpg", path=r"C:\1000X_fotos\b.jpg", extension=".jpg", size=10)
        catalog.add_images([item_a, item_b])
        found = catalog._repository.get_all_image_paths_in_folder(r"C:\100%_fotos")
        assert found == [r"C:\100%_fotos\a.jpg"]
    finally:
        catalog.close()
