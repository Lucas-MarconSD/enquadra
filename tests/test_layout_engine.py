import os
import tempfile
import pytest
from PIL import Image

from core.layout_engine.layout_preset import LayoutPreset, PageConfig, PhotoConfig
from core.layout_engine.page_layout import PageLayout, PlacedPhoto
from core.layout_engine.placement import PlacementCalculator
from core.layout_engine.page_composer import PageComposer

def test_cm_to_px_conversion():
    preset = LayoutPreset()
    # default A4 is 21.0 x 29.7 cm at 300 DPI
    # width = (21.0 / 2.54) * 300 = 2480.31 -> 2481
    # height = (29.7 / 2.54) * 300 = 3507.87 -> 3508
    assert preset.page.width_px() == 2481
    assert preset.page.height_px() == 3508

def test_a4_page_creation():
    preset = LayoutPreset()
    layout = PageLayout(
        page_number=1,
        preset_id=preset.id,
        dpi=preset.page.dpi,
        width_px=preset.page.width_px(),
        height_px=preset.page.height_px()
    )
    assert layout.width_px == 2481
    assert layout.height_px == 3508
    assert not layout.is_full(preset.photo.photos_per_page)

def test_layout_positioning():
    preset = LayoutPreset(
        page=PageConfig(width_cm=21.0, height_cm=35.0, margin_top_cm=0.2, margin_bottom_cm=0.2, margin_left_cm=0.2, margin_right_cm=0.2),
        photo=PhotoConfig(width_cm=10.0, height_cm=15.0, photos_per_page=3, spacing_cm=0.2),
        align_horizontal="center",
        align_vertical="center"
    )
    positions = PlacementCalculator.calculate_placements(preset)
    dpi = preset.page.dpi
    
    # We should have exactly 3 positions
    assert len(positions) == 3
    
    x1, y1 = positions[0].x_px(dpi), positions[0].y_px(dpi)
    x2, y2 = positions[1].x_px(dpi), positions[1].y_px(dpi)
    x3, y3 = positions[2].x_px(dpi), positions[2].y_px(dpi)
    
    assert y1 == y2  # First row
    assert x1 < x2   # Left and Right
    assert y3 > y1   # Second row
    assert x3 == x1  # Aligned to left column

def test_page_composition_and_export():
    preset = LayoutPreset(
        page=PageConfig(width_cm=21.0, height_cm=35.0, margin_top_cm=0.2, margin_bottom_cm=0.2, margin_left_cm=0.2, margin_right_cm=0.2),
        photo=PhotoConfig(width_cm=10.0, height_cm=15.0, photos_per_page=3, spacing_cm=0.2)
    )
    dpi = preset.page.dpi
    
    layout = PageLayout(
        page_number=1, preset_id=preset.id, dpi=dpi,
        width_px=preset.page.width_px(), height_px=preset.page.height_px()
    )
    
    photo_w = preset.photo.width_px(dpi)
    photo_h = preset.photo.height_px(dpi)
    
    # Create 3 solid color images
    colors = ["red", "green", "blue"]
    for i, color in enumerate(colors):
        img = Image.new("RGB", (photo_w, photo_h), color)
        placed = PlacedPhoto(
            image=img,
            original_path=f"path/to/{color}.jpg",
            original_name=f"{color}.jpg",
            item_id=f"id_{i}",
            index=i,
            x_px=0, y_px=0, width_px=photo_w, height_px=photo_h
        )
        layout.add_photo(placed)
        
    placements = PlacementCalculator.calculate_placements(preset)
    for idx, photo in enumerate(layout.placed_photos):
        p = placements[idx]
        photo.x_px = p.x_px(dpi)
        photo.y_px = p.y_px(dpi)
        photo.width_px = p.width_px(dpi)
        photo.height_px = p.height_px(dpi)
        
    composed = PageComposer.compose(layout)
    
    assert composed.size == (layout.width_px, layout.height_px)
    assert composed.info.get('dpi') == (dpi, dpi)
    
    # Optionally save to a temp file
    with tempfile.TemporaryDirectory() as tmpdir:
        out_path = os.path.join(tmpdir, "test_page.jpg")
        composed.save(out_path, format="JPEG", dpi=(dpi, dpi))
        assert os.path.exists(out_path)
