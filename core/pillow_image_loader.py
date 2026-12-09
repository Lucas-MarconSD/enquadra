"""
Implementação de ImageLoader usando a biblioteca Pillow.
"""
from PIL import Image, UnidentifiedImageError

from core.image_loader import ImageLoader


class PillowImageLoader(ImageLoader):
    """Carrega uma imagem de um caminho de arquivo usando Pillow."""

    def load(self, path: str) -> Image.Image:
        """
        Carrega uma imagem a partir do caminho fornecido.

        Levanta:
            FileNotFoundError: Se o caminho não existir.
            ValueError: Se o arquivo não for um formato de imagem suportado.
        """
        try:
            with Image.open(path) as img:
                img.load()
                return img
        except FileNotFoundError:
            raise
        except UnidentifiedImageError as e:
            raise ValueError(f"Unsupported image format or corrupt file: {path}") from e
        except Exception as e:
            raise IOError(f"An unexpected error occurred while loading image: {path}") from e