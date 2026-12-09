"""
Define os contratos (interfaces) para os componentes chave do pipeline de processamento.
Estes contratos garantem que diferentes implementações possam ser trocadas de forma limpa.
"""
from abc import ABC, abstractmethod
from pathlib import Path

from PIL import Image

from core.job_settings import ExportSettings
from .pipeline_result import PipelineResult


class ImageLoader(ABC):
    """
    Contrato para carregar uma imagem de uma fonte.
    """

    @abstractmethod
    def load(self, source_path: Path) -> Image.Image:
        """
        Carrega uma imagem a partir de um caminho de arquivo.

        Args:
            source_path: O caminho para o arquivo de imagem.

        Returns:
            Um objeto Image.Image da biblioteca Pillow.
        """
        pass


class ImageProcessor(ABC):
    """
    Contrato para um único passo de processamento de imagem.
    Esta é a interface que o ProcessingPipeline usa.
    """
    @abstractmethod
    def process(self, image: Image.Image) -> Image.Image:
        """
        Aplica uma transformação a uma imagem.

        Args:
            image: A imagem a ser processada.

        Returns:
            A imagem transformada.
        """
        pass


class ImageExporter(ABC):
    """
    Contrato para exportar o resultado do processamento.
    """

    @abstractmethod
    def export(self, result: PipelineResult, settings: ExportSettings):
        """
        Salva a imagem processada e quaisquer artefatos associados.

        Args:
            result: O objeto PipelineResult contendo a imagem e metadados.
            settings: As configurações de exportação.
        """
        pass
