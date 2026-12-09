"""Modelo de estado de seleção múltipla e item ativo da galeria."""
from PySide6.QtCore import QObject, Signal


class PhotoSelectionModel(QObject):
    """Gerencia seleção múltipla (checkbox, Ctrl, Shift), âncora e fotografia ativa."""

    selection_changed = Signal(int)
    active_changed = Signal(object)  # item_id (str | None)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.selected_ids: set[str] = set()
        self.active_id: str | None = None
        self.anchor_id: str | None = None

    def set_active(self, item_id: str | None) -> None:
        if self.active_id != item_id:
            self.active_id = item_id
            self.active_changed.emit(item_id)

    def handle_click(
        self,
        item_id: str,
        ordered_ids: list[str],
        *,
        checkbox_hit: bool = False,
        shift: bool = False,
        ctrl: bool = False,
    ) -> None:
        if not item_id:
            return

        changed = False
        if checkbox_hit or (ctrl and not shift):
            if item_id in self.selected_ids:
                self.selected_ids.discard(item_id)
            else:
                self.selected_ids.add(item_id)
            self.anchor_id = item_id
            changed = True
        elif shift and self.anchor_id and self.anchor_id in ordered_ids and item_id in ordered_ids:
            i0 = ordered_ids.index(self.anchor_id)
            i1 = ordered_ids.index(item_id)
            lo, hi = min(i0, i1), max(i0, i1)
            range_ids = set(ordered_ids[lo : hi + 1])
            if ctrl:
                self.selected_ids.update(range_ids)
            else:
                self.selected_ids = range_ids
            changed = True
        else:
            self.anchor_id = item_id

        prev_active = self.active_id
        self.active_id = item_id
        if prev_active != self.active_id:
            self.active_changed.emit(self.active_id)
        if changed:
            self.selection_changed.emit(len(self.selected_ids))

    def select_all(self, item_ids: list[str]) -> None:
        self.selected_ids = set(item_ids)
        if item_ids and not self.anchor_id:
            self.anchor_id = item_ids[0]
        if item_ids and self.active_id not in self.selected_ids:
            self.active_id = item_ids[0]
            self.active_changed.emit(self.active_id)
        self.selection_changed.emit(len(self.selected_ids))

    def deselect_all(self) -> None:
        if not self.selected_ids:
            return
        self.selected_ids.clear()
        self.selection_changed.emit(0)

    def prune_missing(self, valid_ids: set[str]) -> None:
        before = len(self.selected_ids)
        self.selected_ids.intersection_update(valid_ids)
        if self.active_id and self.active_id not in valid_ids:
            self.active_id = None
            self.active_changed.emit(None)
        if len(self.selected_ids) != before:
            self.selection_changed.emit(len(self.selected_ids))
