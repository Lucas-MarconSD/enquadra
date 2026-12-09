import math
from typing import List
from core.layout_engine.layout_preset import LayoutPreset, PlacementConfig

class PlacementCalculator:
    """Calculates the physical placement of photos on a page."""

    @staticmethod
    def calculate_placements(preset: LayoutPreset) -> List[PlacementConfig]:
        """
        Calculates the PlacementConfig for each photo on the page.
        Returns a list of PlacementConfig.
        """
        dpi = preset.page.dpi
        
        # If manual placements are provided, use them directly
        if preset.placements:
            # We return them up to the configured number of photos, or all if photos_per_page isn't strictly enforced
            return preset.placements[:preset.photo.photos_per_page]

        # Otherwise, auto-calculate based on margins and spacing.
        # We will attempt a simple vertical/horizontal flow.
        
        page_w = preset.page.width_px()
        page_h = preset.page.height_px()
        
        photo_w = preset.photo.width_px(dpi)
        photo_h = preset.photo.height_px(dpi)
        
        margin_top = int(math.ceil((preset.page.margin_top_cm / 2.54) * dpi))
        margin_bottom = int(math.ceil((preset.page.margin_bottom_cm / 2.54) * dpi))
        margin_left = int(math.ceil((preset.page.margin_left_cm / 2.54) * dpi))
        margin_right = int(math.ceil((preset.page.margin_right_cm / 2.54) * dpi))
        
        spacing = int(math.ceil((preset.photo.spacing_cm / 2.54) * dpi))
        
        usable_w = page_w - margin_left - margin_right
        usable_h = page_h - margin_top - margin_bottom
        
        cols = max(1, (usable_w + spacing) // (photo_w + spacing))
        rows = max(1, (usable_h + spacing) // (photo_h + spacing))
        
        placements = []
        count = 0
        
        actual_cols = min(cols, preset.photo.photos_per_page)
        actual_rows = math.ceil(preset.photo.photos_per_page / actual_cols) if actual_cols > 0 else 1
        
        block_w = actual_cols * photo_w + (actual_cols - 1) * spacing
        block_h = actual_rows * photo_h + (actual_rows - 1) * spacing
        
        start_x = margin_left
        if preset.align_horizontal == "center":
            start_x = margin_left + max(0, (usable_w - block_w) // 2)
        elif preset.align_horizontal == "right":
            start_x = page_w - margin_right - block_w
            
        start_y = margin_top
        if preset.align_vertical == "center":
            start_y = margin_top + max(0, (usable_h - block_h) // 2)
        elif preset.align_vertical == "bottom":
            start_y = page_h - margin_bottom - block_h
            
        for r in range(rows):
            for c in range(cols):
                if count >= preset.photo.photos_per_page:
                    break
                    
                x_px = start_x + c * (photo_w + spacing)
                y_px = start_y + r * (photo_h + spacing)
                
                # Convert back to cm for the config
                x_cm = (x_px / dpi) * 2.54
                y_cm = (y_px / dpi) * 2.54
                
                placements.append(PlacementConfig(
                    x_cm=x_cm,
                    y_cm=y_cm,
                    width_cm=preset.photo.width_cm,
                    height_cm=preset.photo.height_cm
                ))
                count += 1
                
        return placements
