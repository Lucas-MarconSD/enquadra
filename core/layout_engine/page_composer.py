from PIL import Image, ImageOps
from core.layout_engine.page_layout import PageLayout

class PageComposer:
    """Composes a physical page with placed photos."""

    @staticmethod
    def compose(page: PageLayout) -> Image.Image:
        """
        Creates a new canvas for the page and pastes all placed photos onto it.
        Returns the final PIL Image ready to be saved.
        """
        # Create a white canvas matching the page dimensions
        canvas = Image.new("RGB", (page.width_px, page.height_px), "white")
        
        # We need the DPI to save it correctly later, though PIL holds it in info dict sometimes.
        # But for placing, we just work with pixels.
        
        for p in page.placed_photos:
            img = p.image
            
            # Ensure the image fits exactly into the bounding box defined by width_px and height_px.
            # Usually the image should already be cropped to the correct aspect ratio by the processor,
            # but we scale it precisely to the target size just in case.
            if img.size != (p.width_px, p.height_px):
                img = ImageOps.fit(img, (p.width_px, p.height_px), Image.Resampling.LANCZOS)
                
            canvas.paste(img, (p.x_px, p.y_px))
            
        # Store DPI info into the image so that when saved, it uses this DPI.
        canvas.info['dpi'] = (page.dpi, page.dpi)
            
        return canvas
