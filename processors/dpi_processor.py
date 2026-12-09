from PIL.Image import Image
from models.processing_options import DpiOptions
from processors.base_processor import BaseProcessor

class DpiProcessor(BaseProcessor[DpiOptions]):
    """
    A processor dedicated to setting the DPI of an image.
    """
    def process(self, image: Image, settings: DpiOptions) -> Image:
        """
        Sets the DPI of the image based on the provided DpiOptions.
        
        Note: The actual Pillow logic is not yet implemented.
        """
        # The pipeline ensures this processor only runs if settings.enabled is True.
        # Placeholder for DPI logic
        # print(f"Setting DPI to {settings.dpi}...")
        pass
        return image
