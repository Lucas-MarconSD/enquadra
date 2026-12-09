"""
Define os modelos de dados para as configurações relacionadas a um trabalho (job).
"""
from dataclasses import dataclass, field
from typing import Optional


# --- Definições de Configurações de Processamento Específicas ---

@dataclass
class ResizeSettings:
    """Configurações para a operação de redimensionamento."""
    width: int
    height: int
    # Outras opções como 'mode' (e.g., 'stretch', 'fit', 'fill') podem ser adicionadas.

# Futuras configurações de processamento podem ser adicionadas aqui:
# @dataclass
# class CropSettings: ...

# --- Agregadores de Configuração ---


@dataclass
class ProcessingSettings:
    """Configurações para as etapas de processamento de imagem."""
    # Cada etapa de processamento é agora um atributo tipado e opcional.
    # A ordem de aplicação pode ser definida pelo pipeline que consome estas configs.
    resize: Optional[ResizeSettings] = None
    # crop: Optional[CropSettings] = None

@dataclass
class ExportSettings:
    """Configurações para exportar a imagem final."""

    format: str = "JPEG"
    quality: int = 95
    output_path_pattern: str = "{original_path}/processed/{original_filename}.{ext}"


# Futuras expansões podem ser adicionadas aqui:
# @dataclass
# class LayoutSettings: ...
#
# @dataclass
# class AISettings: ...


@dataclass
class JobSettings:
    """
    Agrega todas as configurações para um trabalho de processamento.
    Este objeto é passado através do pipeline de processamento.
    """

    processing: ProcessingSettings = field(default_factory=ProcessingSettings)
    export: ExportSettings = field(default_factory=ExportSettings)
    # layout: LayoutSettings = field(default_factory=LayoutSettings)
    # ai: AISettings = field(default_factory=AISettings)