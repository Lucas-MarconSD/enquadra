"""
Image Engine: Preview Generator
===============================

Contains the logic for generating thumbnail and preview images from an original file.
"""
import logging
from pathlib import Path
from PIL import Image

logger = logging.getLogger(__name__)

# Use a reasonably high-quality setting for JPEG previews
JPEG_QUALITY = 85

# Define standard sizes for the generated images
THUMBNAIL_SIZE = (200, 200)
PREVIEW_SIZE = (800, 800)

class PreviewGenerator:
    """
    Generates and saves thumbnail and preview images for a given image file.
    """

    def generate_thumbnail(self, original_path: Path, thumbnail_path: Path) -> bool:
        """
        Generates a thumbnail-sized image.

        :param original_path: Path to the source image.
        :param thumbnail_path: Path to save the generated thumbnail.
        :return: True if successful, False otherwise.
        """
        return self._generate_image(original_path, thumbnail_path, THUMBNAIL_SIZE)

    def generate_preview(self, original_path: Path, preview_path: Path) -> bool:
        """
        Generates a preview-sized image.

        :param original_path: Path to the source image.
        :param preview_path: Path to save the generated preview.
        :return: True if successful, False otherwise.
        """
        return self._generate_image(original_path, preview_path, PREVIEW_SIZE)

    def _generate_image(self, source_path: Path, dest_path: Path, size: tuple[int, int]) -> bool:
        """
        Generic image generation method. Opens an image, resizes it, and saves it.
        """
        if not source_path.exists():
            logger.warning(f"Source image not found for preview generation: {source_path}")
            return False
            
        try:
            ext = source_path.suffix.lower()
            from core.image_engine.plugin_manager import PluginManager
            pm = PluginManager()
            decoder = pm.get_decoder_for_extension(ext)
            
            if not decoder:
                logger.error(f"Failed to generate preview for {source_path}: No decoder found for {ext}")
                return False
                
            img_qimage, orig_size, err = decoder.load_image(str(source_path))
            if not img_qimage:
                logger.error(f"Decoder {decoder.name} failed to load image: {source_path} - {err}")
                return False
                
            from PIL.ImageQt import fromqimage
            img = fromqimage(img_qimage)
                
            # Use thumbnail method for high-quality downscaling
            img.thumbnail(size, Image.Resampling.LANCZOS)
            
            # Ensure the destination directory exists
            dest_path.parent.mkdir(parents=True, exist_ok=True)

            # Convert to RGB if the image has an alpha channel (e.g., RGBA, P)
            # as JPEG format does not support transparency.
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            
            # Save the resized image
            img.save(
                dest_path,
                "jpeg",  # Save previews as JPEGs for space efficiency
                quality=JPEG_QUALITY,
                optimize=True
            )
            logger.debug(f"Successfully generated preview at {dest_path}")
            return True
        except FileNotFoundError:
            logger.error(f"Could not find image file at {source_path} during processing.")
        except Exception as e:
            logger.error(f"Failed to generate preview for {source_path}: {e}")
        
        return False

