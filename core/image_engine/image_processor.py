"""
Image Engine: Image Processor
=============================

Applies non-destructive adjustments from an ImageState to a PIL Image.
"""
import logging
from PIL import Image, ImageEnhance, ImageOps

from core.models.image_state import ImageState

logger = logging.getLogger(__name__)

class ImageProcessor:
    """
    A class that handles the application of adjustments to an image.
    """

    def apply_operations(self, image: Image.Image, operations: list[dict]) -> Image.Image:
        """
        Applies a list of adjustment operations to an image.
        The order of operations in the list matters.
        """
        if not isinstance(image, Image.Image):
            logger.warning("Invalid image input for ImageProcessor.apply_operations")
            return image

        processed_image = image.copy()

        for op in operations:
            op_type = op.get("type")
            if op_type == "tone":
                processed_image = self._apply_tone(processed_image, op.get("settings", {}))
            elif op_type == "rotation":
                processed_image = self._apply_rotation(processed_image, op.get("degrees", 0.0))
            elif op_type == "flip":
                if op.get("horizontal"):
                    processed_image = ImageOps.mirror(processed_image)
                if op.get("vertical"):
                    processed_image = ImageOps.flip(processed_image)
            elif op_type == "crop":
                processed_image = self._apply_crop(processed_image, op.get("box", {}))
            elif op_type == "resize":
                processed_image = self._apply_resize(
                    processed_image, op.get("width", 0), op.get("height", 0)
                )
        
        return processed_image

    def _apply_tone(self, image: Image.Image, settings: dict) -> Image.Image:
        """Applies brightness, contrast, and saturation from a dictionary."""
        brightness = settings.get("brightness", 0.0)
        contrast = settings.get("contrast", 0.0)
        saturation = settings.get("saturation", 0.0)

        # Brightness
        if brightness != 0.0:
            enhancer = ImageEnhance.Brightness(image)
            factor = 1.0 + brightness
            image = enhancer.enhance(factor)
        
        # Contrast
        if contrast != 0.0:
            enhancer = ImageEnhance.Contrast(image)
            factor = 1.0 + contrast
            image = enhancer.enhance(factor)
            
        # Saturation
        if saturation != 0.0:
            enhancer = ImageEnhance.Color(image)
            factor = 1.0 + saturation
            image = enhancer.enhance(factor)
            
        return image

    def _apply_rotation(self, image: Image.Image, degrees: float) -> Image.Image:
        """Applies rotation."""
        if degrees != 0.0:
            # `expand=True` ensures the new image is large enough to hold the rotated content.
            image = image.rotate(degrees, resample=Image.Resampling.BICUBIC, expand=True)
        return image

    def _apply_crop(self, image: Image.Image, box: dict) -> Image.Image:
        """Applies cropping based on a relative coordinate dictionary."""
        if not box:
            return image
            
        w, h = image.size
        left = max(0, min(w - 1, int(round(box.get("x", 0.0) * w))))
        top = max(0, min(h - 1, int(round(box.get("y", 0.0) * h))))
        right = max(left + 1, min(w, int(round((box.get("x", 0.0) + box.get("width", 1.0)) * w))))
        bottom = max(top + 1, min(h, int(round((box.get("y", 0.0) + box.get("height", 1.0)) * h))))

        if right > left and bottom > top:
            image = image.crop((left, top, right, bottom))
        return image

    def _apply_resize(self, image: Image.Image, width: int, height: int) -> Image.Image:
        """Resizes image to exact pixel dimensions using high-quality LANCZOS."""
        if width > 0 and height > 0 and image.size != (width, height):
            return image.resize((int(width), int(height)), Image.Resampling.LANCZOS)
        return image
