"""
Implementação de ImageExporter usando a biblioteca Pillow.
"""
from pathlib import Path

from .pipeline_result import PipelineResult
from .exporter import ImageExporter
from .job_settings import ExportSettings


class PillowImageExporter(ImageExporter):
    """Exporta uma imagem para um arquivo usando Pillow."""

    def export(self, result: PipelineResult, settings: ExportSettings) -> None:
        """
        Salva a imagem final com base nas configurações de exportação.
        """
        output_path_str = self._build_output_path(result.source_path, settings)
        output_path = Path(output_path_str)

        # Garante que o diretório de saída exista
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Converte para RGB se o formato de saída não suportar transparência (ex: JPEG)
        image_to_save = result.final_image
        if settings.format.upper() == "JPEG" and image_to_save.mode in ("RGBA", "P"):
            image_to_save = image_to_save.convert("RGB")

        # Salva a imagem com as configurações especificadas
        image_to_save.save(
            output_path,
            format=settings.format,
            quality=settings.quality,
            optimize=True,
        )

    def _build_output_path(self, source_path_str: str, settings: ExportSettings) -> str:
        """
        Constrói o caminho do arquivo de saída com base em um padrão.

        Substitui os placeholders:
        - {original_path}: Diretório do arquivo original.
        - {original_filename}: Nome do arquivo original sem extensão.
        - {ext}: Extensão do arquivo de saída.
        """
        source_path = Path(source_path_str)
        original_path = source_path.parent
        original_filename = source_path.stem
        ext = settings.format.lower()

        return settings.output_path_pattern.replace(
            "{original_path}", str(original_path)
        ).replace(
            "{original_filename}", original_filename
        ).replace(
            "{ext}", ext
        )