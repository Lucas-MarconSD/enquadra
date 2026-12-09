"""Modelo virtualizado (QAbstractListModel) conectado ao catálogo SQLite."""
from collections import OrderedDict
import logging
from pathlib import Path

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QObject,
    QRunnable,
    QSize,
    Qt,
    QThreadPool,
    Signal,
    Slot,
)
from PySide6.QtGui import QImage, QImageReader, QPixmap

from core.catalog.catalog_manager import CatalogManager
from core.image_quality.print_formats import parse_print_format
from core.image_quality.quality_analyzer import QualityAnalyzer
from core.image_quality.quality_result import QualityLevel
from core.models.image_state import ImageState
from ui.models.selection_model import PhotoSelectionModel

logger = logging.getLogger(__name__)

PAGE_SIZE = 40
MAX_PIXMAP_CACHE = 480


class _ThumbSignals(QObject):
    loaded = Signal(str, QImage)
    failed = Signal(str, str)


class _ThumbnailLoadTask(QRunnable):
    """Carrega e reduz miniatura fora da thread principal respeitando EXIF."""

    def __init__(self, item_id: str, path_str: str, target_size: QSize):
        super().__init__()
        self.item_id = item_id
        self.path_str = path_str
        self.target_size = target_size
        self.signals = _ThumbSignals()

    @Slot()
    def run(self) -> None:
        try:
            reader = QImageReader(self.path_str)
            reader.setAutoTransform(True)
            if not reader.canRead():
                self.signals.failed.emit(self.item_id, f"Arquivo ilegível: {Path(self.path_str).name}")
                return
            orig_size = reader.size()
            if orig_size.isValid() and (
                orig_size.width() > self.target_size.width()
                or orig_size.height() > self.target_size.height()
            ):
                scaled = orig_size.scaled(
                    self.target_size, Qt.AspectRatioMode.KeepAspectRatio
                )
                reader.setScaledSize(scaled)
            qimg = reader.read()
            if qimg.isNull():
                self.signals.failed.emit(self.item_id, f"Falha ao ler: {Path(self.path_str).name}")
                return
            self.signals.loaded.emit(self.item_id, qimg)
        except Exception as exc:
            self.signals.failed.emit(self.item_id, str(exc))


class GalleryModel(QAbstractListModel):
    """
    Modelo virtualizado de fotografias com:
    - Filtro textual (SQLite LIKE) + filtro por qualidade (Ideais / Atenção / Críticas).
    - Paginação progressiva em lotes de 40 itens ('Carregar mais 40').
    - Carregamento assíncrono de miniaturas em QThreadPool + cache LRU em memória.
    """

    stats_updated = Signal()
    load_error = Signal(str, str)  # item_id, message

    def __init__(
        self,
        selection_model: PhotoSelectionModel,
        catalog_manager: CatalogManager | None = None,
        parent: QObject | None = None,
    ):
        super().__init__(parent)
        self.catalog_manager = catalog_manager
        self.selection_model = selection_model

        self._all_items: list[dict] = []
        self._filtered_items: list[dict] = []
        self._display_limit: int = PAGE_SIZE
        self._counts = (0, 0, 0, 0)  # total, ideal, attention, critical

        self._search_query = ""
        self._quality_filter = "all"
        self._format_str = "15x21 cm"
        self._width_cm = 15.0
        self._height_cm = 21.0
        self._dpi = 300
        self._orientation = "Auto"

        self._pixmap_cache: OrderedDict[str, QPixmap] = OrderedDict()
        self._pending_loads: set[str] = set()
        self._failed_ids: set[str] = set()
        self._pool = QThreadPool.globalInstance()

        self.selection_model.selection_changed.connect(lambda _n: self._refresh_visible_roles())
        self.selection_model.active_changed.connect(lambda _id: self._refresh_visible_roles())

    def set_catalog_manager(self, catalog_manager: CatalogManager | None) -> None:
        self.catalog_manager = catalog_manager
        self._pixmap_cache.clear()
        self._pending_loads.clear()
        self._failed_ids.clear()
        self._display_limit = PAGE_SIZE
        if catalog_manager is not None:
            catalog_manager.catalog_changed.connect(self.reload_from_db)
            catalog_manager.items_updated.connect(self.on_items_updated)
        self.reload_from_db()

    def set_print_settings(self, format_str: str, dpi: int, orientation: str) -> None:
        self._format_str = format_str or "15x21 cm"
        self._dpi = max(72, int(dpi))
        self._orientation = orientation or "Auto"
        dims = parse_print_format(self._format_str)
        if dims:
            self._width_cm, self._height_cm = dims
        self._reclassify_all()

    def set_search_query(self, query: str) -> None:
        clean = (query or "").strip()
        if clean == self._search_query:
            return
        self._search_query = clean
        self._display_limit = PAGE_SIZE
        self.reload_from_db()

    def set_quality_filter(self, filter_key: str) -> None:
        if filter_key == self._quality_filter:
            return
        self._quality_filter = filter_key
        self._display_limit = PAGE_SIZE
        self._apply_quality_filter()

    def reset_filters(self) -> None:
        self._search_query = ""
        self._quality_filter = "all"
        self._display_limit = PAGE_SIZE
        self.reload_from_db()

    def load_more(self, step: int = PAGE_SIZE) -> None:
        if self._display_limit >= len(self._filtered_items):
            return
        old_shown = min(self._display_limit, len(self._filtered_items))
        new_limit = min(len(self._filtered_items), old_shown + max(1, step))
        if new_limit <= old_shown:
            return
        self.beginInsertRows(QModelIndex(), old_shown, new_limit - 1)
        self._display_limit = new_limit
        self.endInsertRows()
        self.stats_updated.emit()

    @Slot()
    def reload_from_db(self) -> None:
        if not self.catalog_manager:
            self.beginResetModel()
            self._all_items = []
            self._filtered_items = []
            self._counts = (0, 0, 0, 0)
            self.endResetModel()
            self.selection_model.prune_missing(set())
            self.stats_updated.emit()
            return

        rows = self.catalog_manager.get_all_summaries(search_query=self._search_query)
        self._all_items = rows
        self._reclassify_all(emit_stats=True)

        # Remove IDs obsoletos se o catálogo foi reduzido sem busca ativa
        if not self._search_query:
            self.selection_model.prune_missing({row["id"] for row in rows})

    @Slot(list)
    def on_items_updated(self, item_ids: list[str]) -> None:
        if not self.catalog_manager or not item_ids:
            return
        id_set = set(item_ids)
        updated_records = {
            rec["id"]: rec for rec in self.catalog_manager.get_images_by_ids(list(id_set))
        }
        if not updated_records:
            return

        for idx, row in enumerate(self._all_items):
            rid = row["id"]
            if rid in updated_records:
                merged = updated_records[rid]
                old_thumb = row.get("thumbnail_path")
                if merged.get("thumbnail_path") != old_thumb:
                    self._pixmap_cache.pop(rid, None)
                    self._failed_ids.discard(rid)
                self._all_items[idx] = merged

        self._reclassify_all(emit_stats=True)

    def _classify_item(self, row: dict) -> str:
        state = ImageState.from_json(row.get("metadata_json"))
        cw = state.crop.width if state.crop else None
        ch = state.crop.height if state.crop else None
        res, _ew, _eh, _edpi = QualityAnalyzer.analyze_effective(
            row.get("width") or 0,
            row.get("height") or 0,
            self._width_cm,
            self._height_cm,
            self._dpi,
            orientation=self._orientation,
            rotation_degrees=state.rotation,
            crop_width_frac=cw,
            crop_height_frac=ch,
        )
        if res.level == QualityLevel.GOOD:
            return "ideal"
        if res.level == QualityLevel.WARNING:
            return "attention"
        return "critical"

    def _reclassify_all(self, emit_stats: bool = True) -> None:
        ideal = attention = critical = 0
        for row in self._all_items:
            q = self._classify_item(row)
            row["quality"] = q
            if q == "ideal":
                ideal += 1
            elif q == "attention":
                attention += 1
            else:
                critical += 1
        self._counts = (len(self._all_items), ideal, attention, critical)
        self._apply_quality_filter(emit_stats=emit_stats)

    def _apply_quality_filter(self, emit_stats: bool = True) -> None:
        self.beginResetModel()
        if self._quality_filter == "all":
            self._filtered_items = list(self._all_items)
        else:
            self._filtered_items = [
                r for r in self._all_items if r.get("quality") == self._quality_filter
            ]
        self.endResetModel()
        if emit_stats:
            self.stats_updated.emit()

    def _refresh_visible_roles(self) -> None:
        cnt = self.rowCount()
        if cnt > 0:
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(cnt - 1, 0),
                [Qt.ItemDataRole.UserRole],
            )

    def counts(self) -> tuple[int, int, int, int]:
        return self._counts

    def total_catalog_count(self) -> int:
        if not self.catalog_manager:
            return 0
        if not self._search_query:
            return len(self._all_items)
        return self.catalog_manager.get_image_count()

    def total_filtered_count(self) -> int:
        return len(self._filtered_items)

    def shown_count(self) -> int:
        return min(self._display_limit, len(self._filtered_items))

    def remaining_count(self) -> int:
        return max(0, len(self._filtered_items) - self.shown_count())

    def ordered_filtered_ids(self) -> list[str]:
        return [r["id"] for r in self._filtered_items]

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return min(self._display_limit, len(self._filtered_items))

    def row_data(self, row_idx: int) -> dict | None:
        if 0 <= row_idx < self.rowCount():
            return self._filtered_items[row_idx]
        return None

    def index_of_id(self, item_id: str) -> QModelIndex:
        for i in range(self.rowCount()):
            if self._filtered_items[i]["id"] == item_id:
                return self.index(i, 0)
        return QModelIndex()

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row_idx = index.row()
        if row_idx < 0 or row_idx >= self.rowCount():
            return None
        row = self._filtered_items[row_idx]
        item_id = row["id"]

        if role == Qt.ItemDataRole.DisplayRole:
            return row.get("name", "")

        if role == Qt.ItemDataRole.ToolTipRole:
            w, h = row.get("width") or 0, row.get("height") or 0
            return f"{row.get('name', '')} ({w} × {h} px)"

        if role == Qt.ItemDataRole.UserRole:
            pix = self._pixmap_cache.get(item_id)
            if pix is not None:
                self._pixmap_cache.move_to_end(item_id)
            else:
                self._request_thumbnail(row)

            return {
                "id": item_id,
                "name": row.get("name", ""),
                "path": row.get("path", ""),
                "size": row.get("size", 0),
                "width": row.get("width", 0),
                "height": row.get("height", 0),
                "quality": row.get("quality", "ideal"),
                "pixmap": pix,
                "is_selected": item_id in self.selection_model.selected_ids,
                "is_active": item_id == self.selection_model.active_id,
            }

        return None

    def _request_thumbnail(self, row: dict) -> None:
        item_id = row["id"]
        if item_id in self._pending_loads or item_id in self._failed_ids:
            return

        thumb_path = row.get("thumbnail_path")
        orig_path = row.get("path")
        load_path = thumb_path if (thumb_path and Path(thumb_path).exists()) else orig_path
        if not load_path or not Path(load_path).exists():
            self._failed_ids.add(item_id)
            return

        self._pending_loads.add(item_id)
        task = _ThumbnailLoadTask(item_id, load_path, QSize(360, 280))
        task.signals.loaded.connect(self._on_thumb_loaded)
        task.signals.failed.connect(self._on_thumb_failed)
        self._pool.start(task)

    @Slot(str, QImage)
    def _on_thumb_loaded(self, item_id: str, qimg: QImage) -> None:
        self._pending_loads.discard(item_id)
        if qimg.isNull():
            return
        pix = QPixmap.fromImage(qimg)
        self._pixmap_cache[item_id] = pix
        self._pixmap_cache.move_to_end(item_id)
        while len(self._pixmap_cache) > MAX_PIXMAP_CACHE:
            self._pixmap_cache.popitem(last=False)

        idx = self.index_of_id(item_id)
        if idx.isValid():
            self.dataChanged.emit(idx, idx, [Qt.ItemDataRole.UserRole])

    @Slot(str, str)
    def _on_thumb_failed(self, item_id: str, message: str) -> None:
        self._pending_loads.discard(item_id)
        self._failed_ids.add(item_id)
        logger.warning("Thumbnail async load failed for %s: %s", item_id, message)
        self.load_error.emit(item_id, message)
