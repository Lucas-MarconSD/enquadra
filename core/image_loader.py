"""
Define o contrato para carregadores de imagem.
"""
from abc import ABC, abstractmethod

from PIL import Image


class ImageLoader(ABC):
    """Contrato para carregar uma imagem de uma fonte para um objeto PIL.Image."""

    @abstractmethod
    def load(self, path: str) -> Image.Image:
        """
        Carrega uma imagem a partir do caminho fornecido.
        Levanta:
            FileNotFoundError: Se o caminho não existir.
            ValueError: Se o arquivo não for um formato de imagem suportado.
        """
        pass