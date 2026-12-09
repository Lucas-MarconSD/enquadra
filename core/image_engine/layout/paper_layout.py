from abc import ABC, abstractmethod
from typing import List
from .photo_placement import PhotoPlacement

class PaperLayout(ABC):
    """
    Interface base para cálculos de diagramação de folhas.
    """
    
    @property
    @abstractmethod
    def paper_width(self) -> int:
        pass
        
    @property
    @abstractmethod
    def paper_height(self) -> int:
        pass
        
    @abstractmethod
    def calculate_layout(self, format_name: str) -> List[PhotoPlacement]:
        """
        Retorna uma lista de posições para preencher a folha baseada no formato fotográfico dado.
        
        Args:
            format_name: String representando o formato (ex: '10x15', '3x4').
            
        Returns:
            Lista de PhotoPlacement configuradas.
        """
        pass
