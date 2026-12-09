"""
UI: Gallery View Virtualizada (QListView + QAbstractListModel + QStyledItemDelegate).

Otimizada para milhares de fotografias sem criar QWidgets individuais por foto,
mantendo carregamento assíncrono, Grade (4/3 colunas) e Lista (70 px), atalhos
de teclado, seleção múltipla e menu contextual.
"""
import math
from pathlib import Path

from PySide6.QtCore import QModelIndex, QPoint, QSize, Qt, Signal, Slot
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListView,
    QMenu,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from core.catalog.catalog_manager import CatalogManager
from core.ui.icon_manager import IconManager
from ui.components.buttons import SecondaryButton
from ui.components.empty_state import EmptyState
from ui.components.photo_card import PhotoCardDelegate
from ui.models.gallery_model import GalleryModel, PAGE_SIZE
from ui.models.selection_model import PhotoSelectionModel
from ui.theme.colors import Colors


class _ResponsiveListView(QListView):
    """QListView com cálculo responsivo de colunas, hover no lápis e atalhos."""

    edit_requested = Signal(str)
    preview_requested = Signal(str)
    delete_requested = Signal(list)
    context_reframe = Signal(list)

    def __init__(
        self,
        model: GalleryModel,
        selection: PhotoSelectionModel,
        delegate: PhotoCardDelegate,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.gallery_model = model
        self.selection_model = selection
        self.card_delegate = delegate

        self.setObjectName("GalleryListView")
        self.setModel(model)
        self.setItemDelegate(delegate)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setSpacing(12)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QListView.SelectionMode.NoSelection)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        self.customContextMenuRequested.connect(self._open_context_menu)
        self.doubleClicked.connect(self._on_double_click)

    def update_grid_metrics(self) -> None:
        vp_w = max(320, self.viewport().width())
        if self.card_delegate.view_mode() == "list":
            self.setSpacing(6)
            row_w = max(400, vp_w - 16)
            self.card_delegate.set_card_size(row_w, 72)
            self.setGridSize(QSize(row_w, 76))
            return

        # 4 colunas em telas Full HD / grandes (>= 880 px no viewport); 3 em menores; 2 em muito estreitas
        cols = 4 if vp_w >= 860 else (3 if vp_w >= 560 else 2)
        h_gap = 12
        v_gap = 17
        avail_w = vp_w - (cols + 1) * h_gap - 6
        card_w = max(155, math.floor(avail_w / cols))
        thumb_h = int(round((card_w - 8) / 1.28))
        card_h = thumb_h + 48

        self.setSpacing(0)
        self.card_delegate.set_card_size(card_w, card_h)
        self.setGridSize(QSize(card_w + h_gap, card_h + v_gap))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.update_grid_metrics()

    def mouseMoveEvent(self, event) -> None:
        idx = self.indexAt(event.position().toPoint())
        hovered_id = None
        if idx.isValid():
            data = self.gallery_model.row_data(idx.row())
            hovered_id = data.get("id") if data else None
        if hovered_id != self.card_delegate._hovered_id:
            self.card_delegate.set_hovered_id(hovered_id)
            self.viewport().update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self.card_delegate.set_hovered_id(None)
        self.viewport().update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            idx = self.indexAt(pos)
            if idx.isValid():
                self.setCurrentIndex(idx)
                row = self.gallery_model.row_data(idx.row())
                if row:
                    item_id = row["id"]
                    item_rect = self.visualRect(idx)
                    mode = self.card_delegate.view_mode()
                    if PhotoCardDelegate.pencil_rect(item_rect, mode).contains(pos):
                        self.selection_model.set_active(item_id)
                        self.edit_requested.emit(item_id)
                        return

                    cb_hit = PhotoCardDelegate.checkbox_rect(item_rect, mode).contains(pos)
                    mods = event.modifiers()
                    shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
                    ctrl = bool(
                        mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier)
                    )
                    self.selection_model.handle_click(
                        item_id,
                        self.gallery_model.ordered_filtered_ids(),
                        checkbox_hit=cb_hit,
                        shift=shift,
                        ctrl=ctrl,
                    )
                    return
        super().mousePressEvent(event)

    def _on_double_click(self, idx: QModelIndex) -> None:
        if not idx.isValid():
            return
        row = self.gallery_model.row_data(idx.row())
        if row:
            self.selection_model.set_active(row["id"])
            self.edit_requested.emit(row["id"])

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            target = self.selection_model.active_id
            if target:
                self.edit_requested.emit(target)
                return
        if key == Qt.Key.Key_Space:
            target = self.selection_model.active_id
            if target:
                self.preview_requested.emit(target)
                return
        if key == Qt.Key.Key_Delete:
            targets = list(self.selection_model.selected_ids)
            if not targets and self.selection_model.active_id:
                targets = [self.selection_model.active_id]
            if targets:
                self.delete_requested.emit(targets)
                return

        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            super().keyPressEvent(event)
            idx = self.currentIndex()
            if idx.isValid():
                row = self.gallery_model.row_data(idx.row())
                if row:
                    self.selection_model.set_active(row["id"])
                    self.selection_model.anchor_id = row["id"]
            return

        super().keyPressEvent(event)

    def _open_context_menu(self, pos: QPoint) -> None:
        idx = self.indexAt(pos)
        if not idx.isValid():
            return
        row = self.gallery_model.row_data(idx.row())
        if not row:
            return
        item_id = row["id"]
        self.selection_model.set_active(item_id)

        targets = list(self.selection_model.selected_ids) or [item_id]
        menu = QMenu(self)

        act_edit = QAction(IconManager.icon("pencil", Colors.TEXT_PRIMARY, 15), "Editar enquadramento", self)
        act_edit.triggered.connect(lambda: self.edit_requested.emit(item_id))

        act_preview = QAction(IconManager.icon("maximize-2", Colors.TEXT_PRIMARY, 15), "Prévia ampliada (Espaço)", self)
        act_preview.triggered.connect(lambda: self.preview_requested.emit(item_id))

        act_reframe = QAction(
            IconManager.icon("sparkles", Colors.PRIMARY, 15),
            f"Recalcular enquadramento inteligente ({len(targets)})",
            self,
        )
        act_reframe.triggered.connect(lambda: self.context_reframe.emit(targets))

        act_toggle = QAction(
            IconManager.icon("check", Colors.CONFIRM_GREEN, 15),
            "Remover da seleção" if item_id in self.selection_model.selected_ids else "Selecionar fotografia",
            self,
        )
        act_toggle.triggered.connect(
            lambda: self.selection_model.handle_click(
                item_id, self.gallery_model.ordered_filtered_ids(), checkbox_hit=True
            )
        )

        act_remove = QAction(
            IconManager.icon("trash-2", Colors.QUALITY_CRITICAL_TEXT, 15),
            "Remover do catálogo (mantém original no disco)",
            self,
        )
        act_remove.triggered.connect(lambda: self.delete_requested.emit(targets))

        menu.addAction(act_edit)
        menu.addAction(act_preview)
        menu.addSeparator()
        menu.addAction(act_reframe)
        menu.addAction(act_toggle)
        menu.addSeparator()
        menu.addAction(act_remove)
        menu.exec(self.viewport().mapToGlobal(pos))


class GalleryView(QWidget):
    """
    Contêiner completo da galeria virtualizada com estados vazios, paginação
    progressiva ('Exibindo X de Y fotos · Carregar mais 40') e drag & drop.
    """

    item_clicked = Signal(str)
    edit_requested = Signal(str)
    preview_requested = Signal(str)
    selection_changed = Signal(int)
    stats_changed = Signal()
    files_dropped = Signal(list)
    open_folder_requested = Signal()
    filters_reset = Signal()
    remove_from_catalog_requested = Signal(list)
    reframe_requested = Signal(list)
    load_error = Signal(str, str)

    def __init__(self, catalog_manager: CatalogManager | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.catalog_manager = catalog_manager
        self.selection_model = PhotoSelectionModel(self)
        self.model = GalleryModel(self.selection_model, catalog_manager, self)
        self.delegate = PhotoCardDelegate(self)

        self.current_crop_ratio: float | None = 15.0 / 21.0
        self.current_dpi: int = 300
        self.current_crop_format_str: str = "15x21 cm"

        self.setAcceptDrops(True)
        self._setup_ui()
        self._connect_signals()
        self._sync_states()

    @property
    def selected_ids(self) -> set[str]:
        return self.selection_model.selected_ids

    @selected_ids.setter
    def selected_ids(self, value: set[str]) -> None:
        self.selection_model.selected_ids = set(value)
        self.selection_model.selection_changed.emit(len(self.selection_model.selected_ids))

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.list_view = _ResponsiveListView(
            self.model, self.selection_model, self.delegate, parent=self
        )
        layout.addWidget(self.list_view, 1)

        self.empty_state = EmptyState(parent=self)
        self.empty_state.setVisible(False)
        layout.addWidget(self.empty_state, 1)

        # Rodapé de paginação progressiva (Seção 13)
        self.pagination_footer = QWidget()
        self.pagination_footer.setObjectName("PaginationFooter")
        p_layout = QHBoxLayout(self.pagination_footer)
        p_layout.setContentsMargins(4, 2, 4, 6)
        p_layout.setSpacing(12)

        self.lbl_pagination = QLabel("Exibindo 0 de 0 fotos")
        self.lbl_pagination.setObjectName("PaginationText")

        self.progress_pagination = QProgressBar()
        self.progress_pagination.setObjectName("PaginationProgress")
        self.progress_pagination.setTextVisible(False)
        self.progress_pagination.setFixedWidth(140)

        self.btn_load_more = SecondaryButton(f"Carregar mais {PAGE_SIZE}", height=32)
        self.btn_load_more.clicked.connect(lambda: self.model.load_more(PAGE_SIZE))

        p_layout.addWidget(self.lbl_pagination)
        p_layout.addWidget(self.progress_pagination)
        p_layout.addStretch(1)
        p_layout.addWidget(self.btn_load_more)

        layout.addWidget(self.pagination_footer)

    def _connect_signals(self) -> None:
        self.selection_model.active_changed.connect(
            lambda item_id: self.item_clicked.emit(item_id or "")
        )
        self.selection_model.selection_changed.connect(self.selection_changed)

        self.model.stats_updated.connect(self._sync_states)
        self.model.stats_updated.connect(self.stats_changed)
        self.model.load_error.connect(self.load_error)

        self.list_view.edit_requested.connect(self.edit_requested)
        self.list_view.preview_requested.connect(self.preview_requested)
        self.list_view.delete_requested.connect(self.remove_from_catalog_requested)
        self.list_view.context_reframe.connect(self.reframe_requested)

        self.empty_state.action_triggered.connect(self._on_empty_action)

    def _on_empty_action(self) -> None:
        if self.catalog_manager and self.model.total_catalog_count() > 0:
            self.model.reset_filters()
            self.filters_reset.emit()
            self.stats_changed.emit()
        else:
            self.open_folder_requested.emit()

    def _sync_states(self) -> None:
        shown = self.model.shown_count()
        filtered_total = self.model.total_filtered_count()
        catalog_total = self.model.total_catalog_count()

        has_items = filtered_total > 0
        self.list_view.setVisible(has_items)
        self.empty_state.setVisible(not has_items)
        self.pagination_footer.setVisible(has_items)

        if not has_items:
            if not self.catalog_manager:
                self.empty_state.configure(
                    "folder",
                    "Nenhuma sessão aberta",
                    "Escolha uma pasta com suas fotografias ou arraste os arquivos para começar.",
                    "Abrir pasta",
                )
            elif catalog_total == 0:
                self.empty_state.configure(
                    "image",
                    "Pasta sem fotografias compatíveis",
                    "Adicione imagens JPG, PNG, TIFF, WEBP ou RAW suportadas à sessão.",
                    "Abrir outra pasta",
                )
            else:
                self.empty_state.configure(
                    "search",
                    "Nenhuma fotografia encontrada",
                    "Nenhuma imagem corresponde à busca ou filtro de qualidade atual.",
                    "Limpar filtros",
                )
            return

        self.lbl_pagination.setText(f"Exibindo {shown} de {filtered_total} fotos")
        self.progress_pagination.setRange(0, max(1, filtered_total))
        self.progress_pagination.setValue(shown)

        remaining = self.model.remaining_count()
        if remaining > 0:
            next_batch = min(PAGE_SIZE, remaining)
            self.btn_load_more.setText(f"Carregar mais {next_batch}")
            self.btn_load_more.setVisible(True)
        else:
            self.btn_load_more.setVisible(False)

    def reload_catalog(self) -> None:
        self.selection_model.deselect_all()
        self.selection_model.set_active(None)
        self.model.set_catalog_manager(self.catalog_manager)
        self.list_view.update_grid_metrics()

    @Slot()
    def reload_items(self) -> None:
        self.model.reload_from_db()

    @Slot()
    def select_all(self) -> None:
        self.selection_model.select_all(self.model.ordered_filtered_ids())

    @Slot()
    def deselect_all(self) -> None:
        self.selection_model.deselect_all()

    def set_search_query(self, query: str) -> None:
        self.model.set_search_query(query)

    def set_quality_filter(self, filter_key: str) -> None:
        self.model.set_quality_filter(filter_key)

    def set_view_mode(self, mode: str) -> None:
        self.delegate.set_view_mode(mode)
        self.list_view.update_grid_metrics()
        self.list_view.viewport().update()

    @Slot(str, int, str)
    def set_print_settings(self, format_str: str, dpi: int, orientation: str = "Auto") -> None:
        self.current_dpi = int(dpi)
        self.current_crop_format_str = format_str or "15x21 cm"
        self.model.set_print_settings(format_str, dpi, orientation)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            paths = [
                str(Path(u.toLocalFile()))
                for u in event.mimeData().urls()
                if u.isLocalFile() and u.toLocalFile()
            ]
            if paths:
                self.files_dropped.emit(paths)
            event.acceptProposedAction()
