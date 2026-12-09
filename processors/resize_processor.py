from PIL.Image import Image
from models.processing_options import ResizeOptions
from processors.base_processor import BaseProcessor

class ResizeProcessor(BaseProcessor[ResizeOptions]):
    """
    A processor dedicated to resizing an image.
    """
    def process(self, image: Image, settings: ResizeOptions) -> Image:
        """
        Resizes the image based on the provided ResizeOptions.

        If keep_aspect_ratio is True, the image is scaled down to fit
        within the specified width and height, maintaining its aspect ratio.
        
        Args:
            image: The Pillow Image to process.
            settings: The resize settings.

        Returns:
            The resized image.
        """
        # The pipeline ensures this processor only runs if settings.enabled is True.
        
        img_copy = image.copy()
        
        if settings.keep_aspect_ratio:
            img_copy.thumbnail((settings.width, settings.height))
        else:
            img_copy = img_copy.resize((settings.width, settings.height))
            
        return img_copy
