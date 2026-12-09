"""
Photo Batch Pro
================

Constantes: Define valores fixos para toda a aplicação.

Este arquivo centraliza as constantes para evitar strings/números mágicos e
fornecer uma única fonte de verdade para os dados fixos da aplicação.
"""
from typing import Final

# Informações da Aplicação
APP_NAME: Final[str] = "Photo Batch Pro"
APP_VERSION: Final[str] = "0.3.0"
ORGANIZATION_NAME: Final[str] = "Pixel Perfect Inc." # Usado para QSettings

# Formatos de Arquivo para Diálogos de Arquivo (Padrões Glob)
SUPPORTED_IMAGE_FORMATS: Final[tuple[str, ...]] = (
    "*.jpg",
    "*.jpeg",
    "*.png",
    "*.bmp",
    "*.tiff",
    "*.webp",
    "*.cr2",
    "*.nef",
    "*.arw",
    "*.dng",
)
