"""
Define o contrato base para todos os processadores de imagem.
"""
from abc import ABC, abstractmethod
from typing import Generic, TypeVar, Any

from PIL import Image

# TSettings será um dataclass de configuração específico (ex: ResizeSettings)
TSettings = TypeVar("TSettings")


class BaseProcessor(Generic[TSettings], ABC):
    """
    Contrato para uma única etapa de processamento (ex: redimensionar, filtro).

    É genérico sobre o tipo de configuração (TSettings) que aceita, garantindo
    que cada processador receba um objeto de configuração fortemente tipado.
    """

    @abstractmethod
    def process(self, image: Image.Image, settings: TSettings) -> Image.Image:
        """
        Aplica uma transformação à imagem usando configurações tipadas.

        Args:
            image: O objeto de imagem Pillow a ser processado.
            settings: O objeto de dataclass contendo as configurações para este processador.

        Returns:
            A imagem processada.
        """
        pass
