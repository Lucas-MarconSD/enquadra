from dataclasses import dataclass

@dataclass
class PhotoPlacement:
    """
    Representa as coordenadas exatas e rotação de uma foto dentro de uma página (folha).
    As coordenadas são em pixels.
    """
    x: int
    y: int
    width: int
    height: int
    rotation_degrees: int = 0
    
    @property
    def is_rotated(self) -> bool:
        return self.rotation_degrees % 180 != 0
