"""
Image Engine: Render Pipeline
=============================

Coordinates the rendering of an image with its non-destructive adjustments.
"""
import logging
from pathlib import Path
from PIL import Image
from PySide6.QtGui import QImage, QPixmap

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.gpu_accelerator import GpuAccelerator
from core.models.image_state import ImageState

logger = logging.getLogger(__name__)

class RenderPipeline:
    """
    A high-level service for rendering images with adjustments for UI display.
    """

    def __init__(self, catalog_manager: CatalogManager, accelerator: GpuAccelerator):
        self.catalog_manager = catalog_manager
        self.accelerator = accelerator

    def render_preview(self, image_id: str) -> QImage | None:
        """
        Renders a preview of an image with its current adjustments.

        This method loads an image, applies its non-destructive adjustment
        recipe via the GPU accelerator (with CPU fallback), and returns a QImage.
        """
        processed_img = self.render_image(image_id)
        if processed_img:
            return self._pil_to_qimage(processed_img)
        return None

    def render_image(self, image_id: str) -> Image.Image | None:
        """
        Loads an image, applies adjustments, and returns a PIL Image.
        """
        image_data = self.catalog_manager.get_image_data_by_id(image_id)
        if not image_data:
            logger.warning(f"Could not render image for non-existent image ID: {image_id}")
            return None

        # For now, we load the original. In a future step, we'd load a cached preview.
        image_path_str = image_data.get("path")
        if not image_path_str:
            logger.error(f"No valid path found for image ID: {image_id}")
            return None

        ext = Path(image_path_str).suffix.lower()
        from core.image_engine.plugin_manager import PluginManager
        pm = PluginManager()
        decoder = pm.get_decoder_for_extension(ext)
        
        if not decoder:
            logger.error(f"RenderPipeline failed: No decoder for {ext}")
            return None
            
        try:
            img_qimage, orig_size, err = decoder.load_image(image_path_str)
            if not img_qimage:
                logger.error(f"RenderPipeline failed to load {image_path_str}: {err}")
                return None
                
            from PIL.ImageQt import fromqimage
            img = fromqimage(img_qimage)
            if img.mode != "RGB" and img.mode != "RGBA":
                img = img.convert("RGB")
                
            # Load the adjustment state from the database
            state_json = image_data.get("metadata_json")
            state = ImageState.from_json(state_json)
            
            # Get the standardized list of operations
            operations = state.to_operations_list()
            
            # Apply the processing via the accelerator
            processed_img = self.accelerator.apply_pipeline(img, operations)
            
            return processed_img

        except FileNotFoundError:
            logger.error(f"Image file not found for rendering: {image_path_str}")
        except Exception as e:
            logger.error(f"An unexpected error occurred during rendering for {image_id}: {e}")
        
        return None

    def apply_smart_crop(self, image_id: str, target_ratio: float, image_width: int, image_height: int) -> bool:
        """
        Reads vision metadata and applies the smart crop to the image state.
        
        Args:
            image_id: The ID of the image to process.
            target_ratio: The target aspect ratio (width / height).
            image_width: Original image width.
            image_height: Original image height.
            
        Returns:
            True if successful, False otherwise.
        """
        image_data = self.catalog_manager.get_image_data_by_id(image_id)
        if not image_data:
            return False
            
        state_json = image_data.get("metadata_json")
        state = ImageState.from_json(state_json)
        
        if not state.vision:
            logger.debug(f"No vision metadata found for {image_id}. Smart crop skipped.")
            return False
            
        from core.image_engine.vision.composition_analyzer import CompositionAnalyzer
        from core.models.image_state import CropState
        
        analyzer = CompositionAnalyzer()
        crop_px = analyzer.get_recommended_crop(state.vision, image_width, image_height, target_ratio)
        
        # Convert pixel crop to relative CropState (0.0 - 1.0)
        state.crop = CropState(
            x=crop_px["x"] / image_width,
            y=crop_px["y"] / image_height,
            width=crop_px["width"] / image_width,
            height=crop_px["height"] / image_height
        )
        
        # Save back to database
        new_json = state.to_json()
        self.catalog_manager._repository.update_field(image_id, "metadata_json", new_json)
        
        # We don't trigger re-render here; the UI will call render_preview next if needed
        return True

    def _pil_to_qimage(self, pil_image: Image.Image) -> QImage:
        """Converts a PIL Image to a QImage."""
        from PIL.ImageQt import ImageQt
        return QImage(ImageQt(pil_image)).copy()
