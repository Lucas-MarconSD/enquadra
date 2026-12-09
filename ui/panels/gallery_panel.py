"""Área central da Galeria: cabeçalho, busca, filtros, faixa de qualidade e grade virtualizada."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from core.catalog.catalog_manager import CatalogManager
from ui.components.buttons import TextActionButton
from ui.components.filter_tabs import FilterTabs
from ui.components.icon_button import IconButton
from ui.components.quality_banner import QualityBanner
from ui.components.search_field import SearchField
from ui.gallery_view import GalleryView
from ui.theme.colors import Colors
from ui.theme.typography import Typography


class GalleryPanel(QWidget):
    """Página principal de Galeria dentro da área central."""

    item_selected = Signal(str)
    edit_requested = Signal(str)
    preview_requested = Signal(str)
    files_dropped = Signal(list)
    open_folder_requested = Signal()
    reframe_requested = Signal(list)
    remove_from_catalog_requested = Signal(list)

    def __init__(self, catalog_manager: CatalogManager | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("GalleryPage")
        self._format_str = "15x21 cm"
        self._dpi = 300
        self._is_analyzing = False

        self._setup_ui(catalog_manager)
        self._connect_signals()
        self.refresh_summary()

    def _setup_ui(self, catalog_manager: CatalogManager | None) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 12)
        root.setSpacing(16)

        # 1. Cabeçalho da Galeria (Seção 9)
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(12)

        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(5)

        title_line = QHBoxLayout()
        title_line.setContentsMargins(0, 0, 0, 0)
        title_line.setSpacing(10)

        self.lbl_title = QLabel("Suas fotografias")
        self.lbl_title.setObjectName("HeroTitle")
        self.lbl_title.setFont(Typography.hero_title(25))

        self.lbl_total_badge = QLabel("0")
        self.lbl_total_badge.setObjectName("CountBadge")
        self.lbl_total_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title_line.addWidget(self.lbl_title)
        title_line.addWidget(self.lbl_total_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        title_line.addStretch(1)

        self.lbl_subtitle = QLabel("Selecione, revise e prepare as imagens para impressão.")
        self.lbl_subtitle.setObjectName("GallerySubtitle")
        self.lbl_subtitle.setFont(Typography.body(12))

        left_col.addLayout(title_line)
        left_col.addWidget(self.lbl_subtitle)

        right_col = QHBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(8)

        self.lbl_selected_badge = QLabel("0 selecionadas")
        self.lbl_selected_badge.setObjectName("SelectedBadge")
        self.lbl_selected_badge.setVisible(False)

        self.btn_clear_selection = TextActionButton("Limpar seleção")
        self.btn_clear_selection.setVisible(False)

        right_col.addWidget(self.lbl_selected_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        right_col.addWidget(self.btn_clear_selection, 0, Qt.AlignmentFlag.AlignVCenter)

        header_row.addLayout(left_col, 1)
        header_row.addLayout(right_col)
        root.addLayout(header_row)

        # 2. Barra de Ferramentas da Galeria (Seção 10)
        toolbar_row = QHBoxLayout()
        toolbar_row.setContentsMargins(0, 0, 0, 0)
        toolbar_row.setSpacing(12)

        self.search_field = SearchField(self)
        self.filter_tabs = FilterTabs(self)

        view_group = QFrame()
        view_group.setObjectName("ViewSwitchGroup")
        vg_layout = QHBoxLayout(view_group)
        vg_layout.setContentsMargins(2, 2, 2, 2)
        vg_layout.setSpacing(2)

        self.btn_grid_view = IconButton(
            "grid",
            tooltip="Visualização em grade",
            icon_size=16,
            button_size=32,
            color=Colors.TEXT_SECONDARY,
            active_color=Colors.PRIMARY,
            checkable=True,
        )
        self.btn_grid_view.setObjectName("ViewModeButton")
        self.btn_grid_view.set_active(True)

        self.btn_list_view = IconButton(
            "list",
            tooltip="Visualização em lista",
            icon_size=16,
            button_size=32,
            color=Colors.TEXT_SECONDARY,
            active_color=Colors.PRIMARY,
            checkable=True,
        )
        self.btn_list_view.setObjectName("ViewModeButton")

        vg_layout.addWidget(self.btn_grid_view)
        vg_layout.addWidget(self.btn_list_view)

        toolbar_row.addWidget(self.search_field)
        toolbar_row.addSpacing(4)
        toolbar_row.addWidget(self.filter_tabs, 1)
        toolbar_row.addWidget(view_group)
        root.addLayout(toolbar_row)

        # 3. Faixa informativa de qualidade (Seção 11)
        self.quality_banner = QualityBanner(self)
        root.addWidget(self.quality_banner)

        # 4. Galeria virtualizada (Seção 12 + 13)
        self.gallery_view = GalleryView(catalog_manager, parent=self)
        root.addWidget(self.gallery_view, 1)

    def _connect_signals(self) -> None:
        self.search_field.search_changed.connect(self.gallery_view.set_search_query)
        self.filter_tabs.filter_changed.connect(self.gallery_view.set_quality_filter)
        self.btn_clear_selection.clicked.connect(self.gallery_view.deselect_all)

        self.btn_grid_view.clicked.connect(lambda: self.set_view_mode("grid"))
        self.btn_list_view.clicked.connect(lambda: self.set_view_mode("list"))

        self.quality_banner.review_clicked.connect(self._on_banner_review_clicked)

        self.gallery_view.item_clicked.connect(self.item_selected)
        self.gallery_view.edit_requested.connect(self.edit_requested)
        self.gallery_view.preview_requested.connect(self.preview_requested)
        self.gallery_view.files_dropped.connect(self.files_dropped)
        self.gallery_view.open_folder_requested.connect(self.open_folder_requested)
        self.gallery_view.reframe_requested.connect(self.reframe_requested)
        self.gallery_view.remove_from_catalog_requested.connect(self.remove_from_catalog_requested)
        self.gallery_view.selection_changed.connect(self._on_selection_count_changed)
        self.gallery_view.stats_changed.connect(self.refresh_summary)
        self.gallery_view.filters_reset.connect(self._on_filters_reset)

    def set_view_mode(self, mode: str) -> None:
        is_list = mode == "list"
        self.btn_grid_view.set_active(not is_list)
        self.btn_list_view.set_active(is_list)
        self.gallery_view.set_view_mode("list" if is_list else "grid")

    def set_catalog_manager(self, catalog_manager: CatalogManager | None) -> None:
        self.gallery_view.catalog_manager = catalog_manager
        self.gallery_view.reload_catalog()
        self.refresh_summary()

    def set_print_settings(self, format_str: str, dpi: int, orientation: str) -> None:
        self._format_str = format_str
        self._dpi = int(dpi)
        self.gallery_view.set_print_settings(format_str, dpi, orientation)
        self.refresh_summary()

    def set_analyzing(self, active: bool) -> None:
        self._is_analyzing = active
        self.refresh_summary()

    def _on_filters_reset(self) -> None:
        self.search_field.input.blockSignals(True)
        self.search_field.input.clear()
        self.search_field.btn_clear.setVisible(False)
        self.search_field.shortcut_lbl.setVisible(True)
        self.search_field.input.blockSignals(False)
        self.filter_tabs.set_active_filter("all", emit=False)

    def _on_selection_count_changed(self, count: int) -> None:
        if count == 0:
            self.lbl_selected_badge.setVisible(False)
            self.btn_clear_selection.setVisible(False)
        else:
            label = "1 selecionada" if count == 1 else f"{count} selecionadas"
            self.lbl_selected_badge.setText(label)
            self.lbl_selected_badge.setVisible(True)
            self.btn_clear_selection.setVisible(True)

    def _on_banner_review_clicked(self) -> None:
        total, _ideal, attention, critical = self.gallery_view.model.counts()
        if attention > 0:
            self.filter_tabs.set_active_filter("attention")
        elif critical > 0:
            self.filter_tabs.set_active_filter("critical")
        elif total > 0:
            targets = list(self.gallery_view.selected_ids) or self.gallery_view.model.ordered_filtered_ids()
            self.reframe_requested.emit(targets)

    def refresh_summary(self) -> None:
        total_catalog = self.gallery_view.model.total_catalog_count()
        total_search, ideal, attention, critical = self.gallery_view.model.counts()
        self.lbl_total_badge.setText(str(total_catalog))
        self.filter_tabs.update_counts(total_search, ideal, attention, critical)
        self.quality_banner.update_summary(
            total=total_search,
            ideal=ideal,
            attention=attention,
            critical=critical,
            format_str=self._format_str,
            dpi=self._dpi,
            is_analyzing=self._is_analyzing,
        )
