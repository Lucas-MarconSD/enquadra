from typing import List, Tuple, Any
from PIL.Image import Image

from models.processing_options import ProcessingOptions
from processors.base_processor import BaseProcessor
from processors.resize_processor import ResizeProcessor
from processors.dpi_processor import DpiProcessor
from processors.crop_processor import CropProcessor
# Import other processors as they are created
# from .format_processor import FormatProcessor


class ProcessingPipeline:
    """
    Orchestrates the execution of a sequence of image processors.
    """

    def __init__(self, options: ProcessingOptions):
        """
        Initializes the pipeline and configures the necessary processors
        based on the provided options.
        """
        self.processors: List[Tuple[BaseProcessor, Any]] = self._configure_processors(options)

    def _configure_processors(self, options: ProcessingOptions) -> List[Tuple[BaseProcessor, Any]]:
        """
        Dynamically creates a list of processor instances and their settings
        based on the enabled options in ProcessingOptions.
        """
        processors = []

        if options.resize.enabled:
            processors.append((ResizeProcessor(), options.resize))

        if options.dpi.enabled:
            processors.append((DpiProcessor(), options.dpi))
        
        if options.crop.enabled:
            processors.append((CropProcessor(), options.crop))

        # Add other processors here as they are implemented
        # e.g., if options.format.enabled:
        #     processors.append((FormatProcessor(), options.format))

        return processors

    def execute(self, image: Image) -> Image:
        """
        Executes the configured processing steps in sequence on an image.

        Args:
            image (Image): The initial Pillow Image object.

        Returns:
            Image: The final Image object after all transformations.
        """
        processed_image = image
        for processor, settings in self.processors:
            processed_image = processor.process(processed_image, settings)
        return processed_image
