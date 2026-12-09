import json
import math
from dataclasses import dataclass, field, asdict, fields
from typing import List, Optional

# Limites de segurança/estabilidade para presets (podem vir de arquivos de terceiros).
MIN_DPI, MAX_DPI = 36, 1200
MAX_PAGE_CM = 200.0
MAX_PAGE_PIXELS = 250_000_000      # ~ A3 a 1200 dpi
MAX_PLACEMENTS = 500


def _filter_fields(cls, data: dict) -> dict:
    """Mantém apenas chaves conhecidas do dataclass (ignora o restante)."""
    if not isinstance(data, dict):
        raise ValueError("Seção do preset deve ser um objeto JSON.")
    known = {f.name for f in fields(cls)}
    return {k: v for k, v in data.items() if k in known}


def _check_range(name: str, value, low: float, high: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"'{name}' deve ser um número finito.")
    if not (low <= value <= high):
        raise ValueError(f"'{name}' fora do intervalo permitido [{low}, {high}]: {value}")

@dataclass
class PageConfig:
    """Configures the physical page dimensions and layout properties."""
    name: str = "A4"
    width_cm: float = 21.0
    height_cm: float = 29.7
    dpi: int = 300
    orientation: str = "vertical"  # "vertical" or "horizontal"
    
    # Margins in cm
    margin_top_cm: float = 1.0
    margin_bottom_cm: float = 1.0
    margin_left_cm: float = 1.0
    margin_right_cm: float = 1.0

    def width_px(self) -> int:
        return int(math.ceil((self.width_cm / 2.54) * self.dpi))
        
    def height_px(self) -> int:
        return int(math.ceil((self.height_cm / 2.54) * self.dpi))

@dataclass
class PhotoConfig:
    """Configures the physical dimensions of each photo to be placed."""
    width_cm: float = 10.0
    height_cm: float = 15.0
    photos_per_page: int = 3
    spacing_cm: float = 0.5  # Spacing between photos if automatically calculated

    def width_px(self, dpi: int) -> int:
        return int(math.ceil((self.width_cm / 2.54) * dpi))
        
    def height_px(self, dpi: int) -> int:
        return int(math.ceil((self.height_cm / 2.54) * dpi))

@dataclass
class PlacementConfig:
    """Explicitly defines coordinates and size for a specific photo slot."""
    x_cm: float
    y_cm: float
    width_cm: float = 10.0
    height_cm: float = 15.0
    rotation: int = 0
    alignment: str = "center"
    
    def x_px(self, dpi: int) -> int:
        return int(math.ceil((self.x_cm / 2.54) * dpi))
        
    def y_px(self, dpi: int) -> int:
        return int(math.ceil((self.y_cm / 2.54) * dpi))
        
    def width_px(self, dpi: int) -> int:
        return int(math.ceil((self.width_cm / 2.54) * dpi))
        
    def height_px(self, dpi: int) -> int:
        return int(math.ceil((self.height_cm / 2.54) * dpi))

@dataclass
class LayoutPreset:
    """
    Root configuration for a Layout Preset.
    Can be serialized/deserialized to JSON.
    """
    id: str = "default_preset"
    name: str = "Default Preset"
    description: str = ""
    
    page: PageConfig = field(default_factory=PageConfig)
    photo: PhotoConfig = field(default_factory=PhotoConfig)
    
    # Optional manual placements. If empty, placement.py will auto-calculate grid/flow.
    placements: List[PlacementConfig] = field(default_factory=list)
    
    # Global alignment if auto-calculated
    align_horizontal: str = "center"  # "left", "center", "right"
    align_vertical: str = "center"    # "top", "center", "bottom"

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=4)

    @classmethod
    def from_json(cls, json_str: str) -> 'LayoutPreset':
        data = json.loads(json_str)
        if not isinstance(data, dict):
            raise ValueError("Preset inválido: a raiz deve ser um objeto JSON.")
        
        page_data = _filter_fields(PageConfig, data.get("page", {}))
        photo_data = _filter_fields(PhotoConfig, data.get("photo", {}))
        placements_data = data.get("placements", [])
        if not isinstance(placements_data, list) or len(placements_data) > MAX_PLACEMENTS:
            raise ValueError("Lista de placements inválida ou grande demais.")
        
        page_config = PageConfig(**page_data)
        photo_config = PhotoConfig(**photo_data)
        
        placements = []
        for p_data in placements_data:
            p_data = _filter_fields(PlacementConfig, p_data)
            # Backwards compatibility: If the placement data doesn't specify width/height,
            # use the global photo config's width/height.
            if "width_cm" not in p_data:
                p_data["width_cm"] = photo_config.width_cm
            if "height_cm" not in p_data:
                p_data["height_cm"] = photo_config.height_cm
            placements.append(PlacementConfig(**p_data))
        
        preset = cls(
            id=str(data.get("id", "preset")),
            name=str(data.get("name", "Preset")),
            description=str(data.get("description", "")),
            page=page_config,
            photo=photo_config,
            placements=placements,
            align_horizontal=data.get("align_horizontal", "center"),
            align_vertical=data.get("align_vertical", "center")
        )
        preset.validate()
        return preset

    def validate(self) -> None:
        """Valida limites numéricos. Levanta ValueError se o preset for inseguro/inválido."""
        pg, ph = self.page, self.photo
        _check_range("page.dpi", pg.dpi, MIN_DPI, MAX_DPI)
        _check_range("page.width_cm", pg.width_cm, 1.0, MAX_PAGE_CM)
        _check_range("page.height_cm", pg.height_cm, 1.0, MAX_PAGE_CM)
        for margin in ("margin_top_cm", "margin_bottom_cm", "margin_left_cm", "margin_right_cm"):
            _check_range(f"page.{margin}", getattr(pg, margin), 0.0, MAX_PAGE_CM)
        _check_range("photo.width_cm", ph.width_cm, 0.1, MAX_PAGE_CM)
        _check_range("photo.height_cm", ph.height_cm, 0.1, MAX_PAGE_CM)
        _check_range("photo.photos_per_page", ph.photos_per_page, 0, MAX_PLACEMENTS)
        _check_range("photo.spacing_cm", ph.spacing_cm, 0.0, MAX_PAGE_CM)
        if pg.width_px() * pg.height_px() > MAX_PAGE_PIXELS:
            raise ValueError("Página do preset excede o limite de pixels permitido.")
        for i, pl in enumerate(self.placements):
            _check_range(f"placements[{i}].x_cm", pl.x_cm, -MAX_PAGE_CM, MAX_PAGE_CM)
            _check_range(f"placements[{i}].y_cm", pl.y_cm, -MAX_PAGE_CM, MAX_PAGE_CM)
            _check_range(f"placements[{i}].width_cm", pl.width_cm, 0.1, MAX_PAGE_CM)
            _check_range(f"placements[{i}].height_cm", pl.height_cm, 0.1, MAX_PAGE_CM)

