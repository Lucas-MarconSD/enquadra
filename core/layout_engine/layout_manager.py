import glob
import logging
import os
import re
import shutil
from typing import List, Optional

from config import settings
from core.layout_engine.layout_preset import LayoutPreset

logger = logging.getLogger(__name__)

_SLUG_INVALID = re.compile(r"[^a-z0-9_-]+")


def slugify_preset_id(value: str) -> str:
    """Converte um texto em um ID seguro para usar como nome de arquivo."""
    slug = _SLUG_INVALID.sub("_", str(value).strip().lower()).strip("_")
    return slug[:80] or "preset"


class LayoutManager:
    """Manages loading, saving, and listing LayoutPresets."""

    def __init__(self, presets_dir: Optional[str] = None):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        builtin_dir = os.path.join(current_dir, "presets")

        if presets_dir is None:
            # Presets de usuário ficam em %APPDATA% (fora do diretório do código-fonte).
            self.presets_dir = os.path.join(settings.APP_DATA_DIR, "presets")
            first_run = not os.path.exists(self.presets_dir)
            os.makedirs(self.presets_dir, exist_ok=True)
            if first_run and os.path.isdir(builtin_dir):
                self._seed_builtin_presets(builtin_dir)
        else:
            self.presets_dir = presets_dir
            os.makedirs(self.presets_dir, exist_ok=True)

    def _seed_builtin_presets(self, builtin_dir: str) -> None:
        """Copia presets padrão incluídos no pacote apenas na primeira inicialização."""
        for filepath in glob.glob(os.path.join(builtin_dir, "*.json")):
            dest = os.path.join(self.presets_dir, os.path.basename(filepath))
            if not os.path.exists(dest):
                try:
                    shutil.copy2(filepath, dest)
                except OSError as e:
                    logger.warning(f"Não foi possível copiar preset padrão {filepath}: {e}")

    def _preset_path(self, preset_id_or_filename: str) -> str:
        """
        Resolve o caminho do arquivo de um preset, garantindo que ele fique
        dentro de ``presets_dir`` (impede path traversal).
        """
        stem = preset_id_or_filename
        if stem.lower().endswith(".json"):
            stem = stem[:-5]
        path = os.path.realpath(os.path.join(self.presets_dir, slugify_preset_id(stem) + ".json"))
        base = os.path.realpath(self.presets_dir)
        if os.path.dirname(path) != base:
            raise ValueError(f"ID de preset inválido: {preset_id_or_filename!r}")
        return path

    def get_all_presets(self) -> List[LayoutPreset]:
        """Loads all JSON presets from the presets directory."""
        presets = []
        search_path = os.path.join(self.presets_dir, "*.json")
        for filepath in glob.glob(search_path):
            try:
                preset = self.load_preset(filepath)
                presets.append(preset)
            except Exception as e:
                logger.warning(f"Preset ignorado (inválido): {os.path.basename(filepath)}: {e}")
        return presets

    def load_preset(self, filepath: str) -> LayoutPreset:
        """Loads a single preset from a JSON file."""
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            return LayoutPreset.from_json(content)

    def get_preset_by_id(self, preset_id: str) -> Optional[LayoutPreset]:
        """Finds a preset by its ID."""
        presets = self.get_all_presets()
        for p in presets:
            if p.id == preset_id:
                return p
        return None

    def save_preset(self, preset: LayoutPreset, filename: str) -> str:
        """Saves a preset to the presets directory (nome de arquivo sanitizado)."""
        filepath = self._preset_path(filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(preset.to_json())

        return filepath

    def delete_preset(self, preset_id: str) -> bool:
        """Deletes a preset by its ID."""
        try:
            filepath = self._preset_path(preset_id)
        except ValueError as e:
            logger.error(f"Exclusão de preset recusada: {e}")
            return False
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
                return True
            except Exception as e:
                logger.error(f"Falha ao excluir preset {preset_id}: {e}")
                return False
        return False
