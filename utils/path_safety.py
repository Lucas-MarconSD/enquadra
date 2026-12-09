"""
Photo Batch Pro
================

Path Safety: helpers para nomes de arquivo e caminhos seguros.

Evita path traversal (``..``, caminhos absolutos, separadores) e
sobrescrita silenciosa de arquivos.
"""
import re
from pathlib import Path

# Caracteres proibidos em nomes de arquivo no Windows (e controles).
_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
_MAX_STEM_LEN = 150


def safe_filename(name: str, fallback: str = "sem_titulo") -> str:
    """
    Converte um texto arbitrário em um nome de arquivo (sem diretórios).

    Separadores de caminho e caracteres inválidos viram ``_``; pontos/espaços
    nas pontas são removidos; nomes reservados do Windows são prefixados.
    """
    cleaned = _INVALID_CHARS.sub("_", name or "").strip(" .")
    # Remove sequências de ".." residuais (ex.: "a..b" é válido, mas ".." sozinho não).
    if cleaned in ("", ".", ".."):
        cleaned = fallback
    cleaned = cleaned[:_MAX_STEM_LEN].rstrip(" .") or fallback
    if cleaned.split(".")[0].upper() in _RESERVED_NAMES:
        cleaned = f"_{cleaned}"
    return cleaned


def is_within(base: Path, target: Path) -> bool:
    """True se ``target`` (resolvido) estiver dentro de ``base`` (resolvido)."""
    base_resolved = Path(base).resolve()
    target_resolved = Path(target).resolve()
    return base_resolved == target_resolved or base_resolved in target_resolved.parents


def unique_path(path: Path) -> Path:
    """Retorna ``path`` se livre; senão acrescenta ``_1``, ``_2``... antes da extensão."""
    path = Path(path)
    if not path.exists():
        return path
    counter = 1
    while True:
        candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1
