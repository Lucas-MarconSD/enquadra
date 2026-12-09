import logging
import os
from typing import Dict, Optional
from core.layout_editor_app.model import LayoutDocument, PhotoSlotModel
from core.layout_engine.layout_manager import LayoutManager, slugify_preset_id
from core.layout_engine.layout_preset import (
    LayoutPreset, PageConfig, PhotoConfig, PlacementConfig,
    MIN_DPI, MAX_DPI, MAX_PAGE_CM, MAX_PAGE_PIXELS,
)
from core.layout_engine.placement import PlacementCalculator

logger = logging.getLogger(__name__)

class LayoutEditorController:
    """
    Controller that connects the Layout Editor UI actions to the Domain Models.
    """
    def __init__(self, layout_manager: LayoutManager, render_pipeline=None):
        self.layout_manager = layout_manager
        self.render_pipeline = render_pipeline
        self.document = LayoutDocument()

    def update_page_settings(self, page_size: tuple[float, float], orientation: str, margins: tuple[float, float, float, float], spacing_cm: float, photo_size: tuple[float, float]):
        """Updates the root document settings."""
        if orientation == "paisagem":
            self.document.page_width_cm = max(page_size)
            self.document.page_height_cm = min(page_size)
        else:
            self.document.page_width_cm = min(page_size)
            self.document.page_height_cm = max(page_size)
            
        self.document.orientation = orientation
        self.document.margins = margins
        self.document.spacing_cm = spacing_cm
        self.document.target_photo_width_cm = photo_size[0]
        self.document.target_photo_height_cm = photo_size[1]
        
    def generate_slots(self):
        """Calculates and generates the empty photo slots based on current settings."""
        # Create a temporary preset to use the existing PlacementCalculator
        preset = LayoutPreset(
            id="temp_calc",
            name="Temp",
            page=PageConfig(
                width_cm=self.document.page_width_cm,
                height_cm=self.document.page_height_cm,
                dpi=self.document.dpi,
                margin_top_cm=self.document.margins[0],
                margin_right_cm=self.document.margins[1],
                margin_bottom_cm=self.document.margins[2],
                margin_left_cm=self.document.margins[3]
            ),
            photo=PhotoConfig(
                width_cm=self.document.target_photo_width_cm,
                height_cm=self.document.target_photo_height_cm,
                spacing_cm=self.document.spacing_cm,
                photos_per_page=999 # Maximize
            )
        )
        
        placements = PlacementCalculator.calculate_placements(preset)
        
        slots = []
        for p in placements:
            slot = PhotoSlotModel()
            slot.x_cm = p.x_cm
            slot.y_cm = p.y_cm
            slot.width_cm = p.width_cm
            slot.height_cm = p.height_cm
            slots.append(slot)
            
        self.document.set_slots(slots)
        logger.info(f"Generated {len(slots)} slots for the layout.")

    def add_empty_slot(self):
        """Manually adds a new empty slot in the center of the page using the current target photo size."""
        slot = PhotoSlotModel()
        
        # Place roughly in center
        slot.x_cm = (self.document.page_width_cm - self.document.target_photo_width_cm) / 2
        slot.y_cm = (self.document.page_height_cm - self.document.target_photo_height_cm) / 2
        
        slot.width_cm = self.document.target_photo_width_cm
        slot.height_cm = self.document.target_photo_height_cm
        
        slots = list(self.document.slots)
        slots.append(slot)
        self.document.set_slots(slots)
        logger.info("Manually added an empty slot.")

    def remove_slot(self, slot_id: str):
        """Removes a specific slot from the document."""
        slots = [s for s in self.document.slots if s.id != slot_id]
        if len(slots) != len(self.document.slots):
            self.document.set_slots(slots)
            logger.info(f"Removed slot {slot_id}.")

    def rotate_slot(self, slot_id: str):
        """Rotates a slot 90 degrees by swapping its width and height."""
        slot = self.get_slot_by_id(slot_id)
        if slot:
            # Swap dimensions and track slot rotation
            slot.width_cm, slot.height_cm = slot.height_cm, slot.width_cm
            slot._rotation = (getattr(slot, "_rotation", 0) + 90) % 360
            
            # Reposition slightly to keep center in the same place
            diff_w = slot.width_cm - slot.height_cm
            diff_h = slot.height_cm - slot.width_cm
            slot.x_cm -= diff_w / 2
            slot.y_cm -= diff_h / 2
            
            # Emit property_changed to trigger specific redraw, or just trigger full redraw
            # Reusing set_slots triggers a full redraw which is fine for now
            self.document.set_slots(list(self.document.slots))
            logger.info(f"Rotated slot {slot_id} 90 degrees.")

    def get_slot_by_id(self, slot_id: str) -> Optional[PhotoSlotModel]:
        for slot in self.document.slots:
            if slot.id == slot_id:
                return slot
        return None

    def assign_photo_to_slot(self, slot_id: str, image_data: Dict):
        """Assigns a photo to a specific slot."""
        slot = self.get_slot_by_id(slot_id)
        if slot:
            slot.link_image(image_data)

    def swap_slots(self, slot_id_1: str, slot_id_2: str):
        """Swaps the linked images between two slots."""
        slot1 = self.get_slot_by_id(slot_id_1)
        slot2 = self.get_slot_by_id(slot_id_2)
        if slot1 and slot2:
            img1 = slot1.linked_image
            img2 = slot2.linked_image
            
            if img2:
                slot1.link_image(img2)
            else:
                slot1.clear_image()
                
            if img1:
                slot2.link_image(img1)
            else:
                slot2.clear_image()

    def clear_slot(self, slot_id: str):
        """Clears a specific slot."""
        slot = self.get_slot_by_id(slot_id)
        if slot:
            slot.clear_image()

    def update_photo_position(self, slot_id: str, x_cm: float, y_cm: float):
        """Called by the UI if a slot is manually moved on the canvas."""
        slot = self.get_slot_by_id(slot_id)
        if slot:
            slot.x_cm = x_cm
            slot.y_cm = y_cm

    def save_preset(self, preset_name: str) -> bool:
        """Saves the current document state as a LayoutPreset via LayoutManager."""
        try:
            placements = []
            for i, slot in enumerate(self.document.slots):
                p = PlacementConfig(
                    x_cm=slot.x_cm,
                    y_cm=slot.y_cm,
                    width_cm=slot.width_cm,
                    height_cm=slot.height_cm,
                    rotation=getattr(slot, "_rotation", 0),
                    alignment="top-left"
                )
                placements.append(p)
                
            preset = LayoutPreset(
                id=slugify_preset_id(preset_name),
                name=preset_name,
                page=PageConfig(
                    width_cm=self.document.page_width_cm,
                    height_cm=self.document.page_height_cm,
                    dpi=self.document.dpi,
                    margin_top_cm=self.document.margins[0],
                    margin_right_cm=self.document.margins[1],
                    margin_bottom_cm=self.document.margins[2],
                    margin_left_cm=self.document.margins[3]
                ),
                photo=PhotoConfig(
                    width_cm=self.document.target_photo_width_cm,
                    height_cm=self.document.target_photo_height_cm,
                    spacing_cm=self.document.spacing_cm,
                    photos_per_page=len(placements)
                ),
                placements=placements
            )
            
            self.layout_manager.save_preset(preset, f"{preset.id}.json")
            logger.info(f"Preset '{preset_name}' saved successfully.")
            return True
        except Exception as e:
            logger.error(f"Failed to save preset '{preset_name}': {e}", exc_info=True)
            return False

    def export_page(self, file_path: str):
        """
        Renders the entire page layout to an image file.
        Uses RenderPipeline to get the cropped versions of the photos.
        """
        if self.render_pipeline is None:
            raise RuntimeError("RenderPipeline não inicializado para exportação da página.")

        from core.layout_engine.page_layout import PageLayout, PlacedPhoto
        from core.layout_engine.page_composer import PageComposer
        
        dpi = int(self.document.dpi)
        if not (MIN_DPI <= dpi <= MAX_DPI):
            raise ValueError(f"DPI fora do intervalo permitido [{MIN_DPI}, {MAX_DPI}]: {dpi}")
        if not (1.0 <= self.document.page_width_cm <= MAX_PAGE_CM and 1.0 <= self.document.page_height_cm <= MAX_PAGE_CM):
            raise ValueError("Dimensões da página fora do limite permitido.")

        # Calculate full page size in pixels
        page_width_px = int((self.document.page_width_cm / 2.54) * dpi)
        page_height_px = int((self.document.page_height_cm / 2.54) * dpi)
        if page_width_px <= 0 or page_height_px <= 0 or (page_width_px * page_height_px) > MAX_PAGE_PIXELS:
            raise ValueError("Dimensões da página excedem o limite máximo de pixels.")

        out_dir = os.path.dirname(os.path.abspath(file_path))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        
        page = PageLayout(
            page_number=1,
            preset_id="editor",
            width_px=page_width_px,
            height_px=page_height_px,
            dpi=dpi,
        )
        
        for index, slot in enumerate(self.document.slots):
            if not slot.linked_image:
                continue
                
            image_id = slot.linked_image.get("image_id")
            if not image_id:
                continue
                
            # Render the image with crops/adjustments
            img = self.render_pipeline.render_image(image_id)
            if not img:
                logger.warning(f"Failed to render image {image_id} for layout export.")
                continue
                
            # Calculate slot dimensions in pixels
            x_px = int((slot.x_cm / 2.54) * dpi)
            y_px = int((slot.y_cm / 2.54) * dpi)
            w_px = int((slot.width_cm / 2.54) * dpi)
            h_px = int((slot.height_cm / 2.54) * dpi)
            
            placed_photo = PlacedPhoto(
                image=img,
                original_path=slot.linked_image.get("path", ""),
                original_name=os.path.basename(slot.linked_image.get("path", "")),
                item_id=image_id,
                index=index,
                x_px=x_px,
                y_px=y_px,
                width_px=w_px,
                height_px=h_px
            )
            page.add_photo(placed_photo)
            
        final_img = PageComposer.compose(page)
        
        # Save image with correct DPI
        final_img.save(file_path, dpi=(dpi, dpi), quality=95)
        logger.info(f"Page exported successfully to {file_path}")
