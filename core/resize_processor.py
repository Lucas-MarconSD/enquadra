"""
Implementação de ImageProcessor para redimensionamento de imagem.
"""
from PIL import Image

from core.job_settings import ResizeSettings
from core.processor import ImageProcessor


class ResizeProcessor(ImageProcessor[ResizeSettings]):
    """
    Processador que redimensiona uma imagem para as dimensões especificadas.
    """

    @property
    def name(self) -> str:
        """Retorna o nome único do processador."""
        return "resize"

    def process(self, image: Image.Image, settings: ResizeSettings) -> Image.Image:
        """
        Redimensiona a imagem usando o filtro Lanczos para alta qualidade.
        """
        # Image.Resampling.LANCZOS é um filtro de alta qualidade para downscaling.
        new_size = (settings.width, settings.height)
        resized_image = image.resize(new_size, Image.Resampling.LANCZOS)
        return resized_image