from abc import ABC, abstractmethod
from typing import Tuple, List, Optional
from PySide6.QtGui import QImage
from PySide6.QtCore import QSize


class ImageDecoder(ABC):
    """
    Interface base abstrata para todos os decodificadores de imagem do Image Engine V2.
    Inspirado no `PQCImagePlugin` do PhotoQt, separa a leitura rápida de dimensões
    (load_size) do carregamento pesado (load_image).
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """O nome do decodificador (ex: 'QtDecoder', 'PillowDecoder')."""
        pass

    @property
    @abstractmethod
    def supported_extensions(self) -> List[str]:
        """Lista de extensões suportadas (ex: ['jpg', 'jpeg', 'png'])."""
        pass

    @property
    @abstractmethod
    def supported_mimetypes(self) -> List[str]:
        """Lista de mimetypes suportados (ex: ['image/jpeg', 'image/png'])."""
        pass

    @property
    def is_thread_safe(self) -> bool:
        """
        Indica se o decodificador suporta concorrência (multi-threading).
        Se False, o Loader deverá serializar requisições para este plugin.
        """
        return True

    @abstractmethod
    def load_size(self, path: str) -> Optional[QSize]:
        """
        Lê apenas as dimensões da imagem (sem carregar os pixels pesados).
        Útil para montar metadados super rápidos.
        """
        pass

    @abstractmethod
    def load_image(self, path: str, requested_size: Optional[QSize] = None) -> Tuple[Optional[QImage], Optional[QSize], str]:
        """
        Carrega e decodifica a imagem a partir do disco.
        
        Args:
            path: Caminho completo para o arquivo de imagem.
            requested_size: Se fornecido, o decoder deve (se possível) escalar a imagem 
                            durante o carregamento ou logo após, para salvar memória.
                            
        Returns:
            Uma tupla contendo:
            1. O objeto QImage gerado (ou None se falhou)
            2. O tamanho original (QSize) da imagem antes de qualquer redimensionamento.
            3. Uma string de erro (vazia se houver sucesso).
        """
        pass
