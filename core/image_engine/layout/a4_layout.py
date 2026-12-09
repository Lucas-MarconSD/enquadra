import logging
from typing import List

from .paper_layout import PaperLayout
from .photo_placement import PhotoPlacement

logger = logging.getLogger(__name__)

class A4Layout(PaperLayout):
    """
    Motor de layout para folha A4 (210 x 297 mm) em 300 DPI.
    """
    
    def __init__(self, spacing_px: int = 20):
        # A4 em 300 DPI
        self._width = 2480
        self._height = 3508
        self._spacing = spacing_px

    @property
    def paper_width(self) -> int:
        return self._width

    @property
    def paper_height(self) -> int:
        return self._height

    def calculate_layout(self, format_name: str) -> List[PhotoPlacement]:
        if "10x15" in format_name:
            return self._layout_10x15()
        elif "13x18" in format_name:
            return self._layout_13x18()
        elif "3x4" in format_name:
            return self._layout_3x4()
        else:
            logger.warning(f"Formato {format_name} não suportado para diagramação A4. Retornando layout vazio.")
            return []

    def _layout_10x15(self) -> List[PhotoPlacement]:
        """
        10x15cm em 300 DPI = ~ 1181 x 1772 px.
        Cabem 3 fotos: 2 verticais no topo, 1 horizontal embaixo.
        """
        w, h = 1181, 1772
        placements = []
        
        # 2 verticais
        top_row_width = w * 2 + self._spacing
        total_height = h + self._spacing + w # A foto inferior é deitada (altura=w)
        
        start_y = (self._height - total_height) // 2
        start_x_top = (self._width - top_row_width) // 2
        
        # Top-left (em pé)
        placements.append(PhotoPlacement(x=start_x_top, y=start_y, width=w, height=h))
        # Top-right (em pé)
        placements.append(PhotoPlacement(x=start_x_top + w + self._spacing, y=start_y, width=w, height=h))
        
        # Bottom (deitada)
        bottom_y = start_y + h + self._spacing
        start_x_bottom = (self._width - h) // 2 # A largura da foto deitada é h (1772)
        placements.append(PhotoPlacement(x=start_x_bottom, y=bottom_y, width=h, height=w, rotation_degrees=90))
        
        return placements

    def _layout_13x18(self) -> List[PhotoPlacement]:
        """
        13x18cm em 300 DPI = ~ 1535 x 2126 px.
        Cabem 2 fotos horizontais (deitadas) empilhadas.
        """
        w, h = 1535, 2126
        placements = []
        
        total_height = w * 2 + self._spacing
        start_y = (self._height - total_height) // 2
        start_x = (self._width - h) // 2
        
        # Top (deitada)
        placements.append(PhotoPlacement(x=start_x, y=start_y, width=h, height=w, rotation_degrees=90))
        # Bottom (deitada)
        placements.append(PhotoPlacement(x=start_x, y=start_y + w + self._spacing, width=h, height=w, rotation_degrees=90))
        
        return placements

    def _layout_3x4(self) -> List[PhotoPlacement]:
        """
        3x4cm em 300 DPI = ~ 354 x 472 px.
        Preenche a folha com uma malha regular.
        """
        w, h = 354, 472
        placements = []
        
        cols = (self._width - self._spacing) // (w + self._spacing)
        rows = (self._height - self._spacing) // (h + self._spacing)
        
        grid_w = cols * w + (cols - 1) * self._spacing
        grid_h = rows * h + (rows - 1) * self._spacing
        
        start_x = (self._width - grid_w) // 2
        start_y = (self._height - grid_h) // 2
        
        for r in range(rows):
            for c in range(cols):
                px = start_x + c * (w + self._spacing)
                py = start_y + r * (h + self._spacing)
                placements.append(PhotoPlacement(x=px, y=py, width=w, height=h))
                
        return placements
