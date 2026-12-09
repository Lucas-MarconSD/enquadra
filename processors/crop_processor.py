from PIL.Image import Image
from models.processing_options import CropOptions
from processors.base_processor import BaseProcessor

class CropProcessor(BaseProcessor[CropOptions]):
    """
    A processor dedicated to cropping an image.
    
    Note: This is a placeholder for future implementation.
    """
    def process(self, image: Image, settings: CropOptions) -> Image:
        """
        Crops the image based on the provided CropOptions.
        
        Note: The actual Pillow logic is not yet implemented.
        """
        # The pipeline ensures this processor only runs if settings.enabled is True.
        # Placeholder for crop logic
        # print("Cropping image...")
        pass
        return image
