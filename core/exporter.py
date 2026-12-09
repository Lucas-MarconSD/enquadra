"""
Define o contrato para exportadores de imagem.
"""
from abc import ABC, abstractmethod

from .pipeline_result import PipelineResult
from .job_settings import ExportSettings


class ImageExporter(ABC):
    """Contrato para exportar uma imagem processada para um destino."""

    @abstractmethod
    def export(self, result: PipelineResult, settings: ExportSettings) -> None:
        """
        Salva a imagem final com base nas configurações de exportação.

        Args:
            result: O objeto PipelineResult contendo a imagem final e metadados.
            settings: As configurações de exportação (formato, qualidade, caminho, etc.).
        """
        pass