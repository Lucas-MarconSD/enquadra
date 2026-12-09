"""
Enquadra · Photo Batch Pro
==========================

Janela Principal (3 Colunas):
1. Navegação lateral esquerda fixa (#112E25, 222 px)
2. Área central expansível (#FBFCFB): TopBar (67 px) + Galeria / Editar / Diagramar / Exportações
3. Painel lateral direito de Impressão (#FFFFFF, 284 px, redimensionável e ocultável)
"""
from datetime import datetime
import logging
import os
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QThread, Slot
from PySide6.QtGui import QCloseEvent, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from config import constants, settings
from core.catalog.catalog_manager import CatalogManager
from core.image_engine.cache_manager import CacheManager
from core.image_engine.render_pipeline import RenderPipeline
from core.image_quality.print_formats import parse_print_format
from core.layout_engine.layout_manager import LayoutManager
from core.models.image_state import ImageState
from core.session.session_manager import SessionManager
from ui.components.toast import ToastManager
from ui.components.top_bar import TopBar
from ui.dialogs.export_dialog import ExportDialog
from ui.dialogs.progress_dialog import ExportProgressDialog
from ui.dialogs.session_dialog import PreferencesDialog, SessionDialog, ShortcutsDialog
from ui.panels.edit_workspace import EditWorkspace
from ui.panels.export_panel import ExportsPanel
from ui.panels.gallery_panel import GalleryPanel
from ui.panels.print_inspector import PrintInspector
from ui.panels.sidebar import NavigationSidebar
from ui.preview_dialog import PreviewDialog
from workers.export_worker import ExportWorker
from workers.folder_scanner_worker import FolderScannerWorker
from workers.preview_worker import PreviewWorker
from workers.vision_worker import VisionWorker

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Janela principal do Enquadra orquestrando navegação, galeria virtualizada e workers."""

    def __init__(
        self,
        session_manager: SessionManager,
        cache_manager: CacheManager,
        render_pipeline: RenderPipeline,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.session_manager = session_manager
        self.catalog_manager: CatalogManager | None = None
        self.cache_manager = cache_manager
        self.render_pipeline = render_pipeline
        self._qsettings = QSettings(constants.ORGANIZATION_NAME, constants.APP_NAME)

        # Threads e workers ativos
        self.scan_thread: QThread | None = None
        self.folder_scanner: FolderScannerWorker | None = None
        self.preview_thread: QThread | None = None
        self.preview_worker: PreviewWorker | None = None
        self.vision_thread: QThread | None = None
        self.vision_worker: VisionWorker | None = None
        self.batch_vision_thread: QThread | None = None
        self.batch_vision_worker: VisionWorker | None = None
        self.export_thread: QThread | None = None
        self.export_worker: ExportWorker | None = None
        self._active_progress_dialog: ExportProgressDialog | None = None
        self.layout_editor_window = None

        self._export_total = 0
        self._export_success = 0
        self._export_errors = 0
        self._current_export_meta: dict = {}

        self._initialize_window()
        self._setup_ui()
        self._connect_signals()
        self._setup_shortcuts()
        self._restore_window_state()

        self.session_manager.active_session_changed.connect(self._on_active_session_changed)
        self._on_print_settings_changed(
            self.print_inspector.current_format_str(),
            self.print_inspector.current_dpi(),
            self.print_inspector.current_orientation(),
        )
        logger.info("MainWindow (Enquadra UI) initialized.")

    def _initialize_window(self) -> None:
        self.setWindowTitle(f"Enquadra · {constants.APP_NAME} v{constants.APP_VERSION}")
        self.setMinimumSize(1080, 720)
        self.resize(1380, 860)

    def _setup_ui(self) -> None:
        shell = QWidget(self)
        shell.setObjectName("MainShell")
        shell_layout = QHBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        # Coluna 1: Navegação lateral esquerda fixa (#112E25)
        self.nav_sidebar = NavigationSidebar(self.session_manager, self.cache_manager, parent=shell)
        shell_layout.addWidget(self.nav_sidebar)

        # Coluna 2 + 3 em QSplitter para permitir redimensionar/ocultar o inspetor direito
        self.workspace_splitter = QSplitter(Qt.Orientation.Horizontal, shell)
        self.workspace_splitter.setChildrenCollapsible(False)

        # Área Central (#FBFCFB)
        self.center_container = QWidget(self.workspace_splitter)
        self.center_container.setObjectName("CentralWorkspace")
        self.center_container.setMinimumWidth(640)
        center_layout = QVBoxLayout(self.center_container)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)

        self.top_bar = TopBar(self.center_container)
        center_layout.addWidget(self.top_bar)

        self.pages_stack = QStackedWidget(self.center_container)
        self.gallery_panel = GalleryPanel(self.catalog_manager, parent=self.pages_stack)
        self.edit_workspace = EditWorkspace(self.render_pipeline, parent=self.pages_stack)
        self.layout_page_host = QWidget(self.pages_stack)
        self.layout_page_layout = QVBoxLayout(self.layout_page_host)
        self.layout_page_layout.setContentsMargins(0, 0, 0, 0)
        self.exports_panel = ExportsPanel(parent=self.pages_stack)

        self.pages_stack.addWidget(self.gallery_panel)    # index 0: gallery
        self.pages_stack.addWidget(self.edit_workspace)   # index 1: edit
        self.pages_stack.addWidget(self.layout_page_host) # index 2: layout
        self.pages_stack.addWidget(self.exports_panel)    # index 3: exports

        center_layout.addWidget(self.pages_stack, 1)

        # Coluna 3: Painel lateral direito de Impressão (#FFFFFF)
        self.print_inspector = PrintInspector(
            catalog_manager=self.catalog_manager,
            render_pipeline=self.render_pipeline,
            parent=self.workspace_splitter,
        )
        # Alias de compatibilidade para LayoutEditorWindow e chamadas legadas
        self.sidebar = self.print_inspector

        self.workspace_splitter.addWidget(self.center_container)
        self.workspace_splitter.addWidget(self.print_inspector)
        self.workspace_splitter.setStretchFactor(0, 1)
        self.workspace_splitter.setStretchFactor(1, 0)
        self.workspace_splitter.setSizes([860, 284])

        shell_layout.addWidget(self.workspace_splitter, 1)
        self.setCentralWidget(shell)

        self.toast_manager = ToastManager(self.center_container)

    def _connect_signals(self) -> None:
        # Navegação esquerda
        self.nav_sidebar.nav_changed.connect(self._on_nav_changed)
        self.nav_sidebar.new_session_clicked.connect(self.open_folder_dialog)
        self.nav_sidebar.session_selected.connect(self.open_session_from_path)
        self.nav_sidebar.session_remove_clicked.connect(self._on_remove_session)
        self.nav_sidebar.help_clicked.connect(self._open_shortcuts_dialog)
        self.nav_sidebar.preferences_clicked.connect(self._open_preferences_dialog)

        # Barra superior
        self.top_bar.sessions_clicked.connect(self._open_sessions_dialog)
        self.top_bar.info_clicked.connect(self._show_session_info_toast)
        self.top_bar.toggle_inspector_clicked.connect(lambda: self.set_inspector_visible(True))
        self.top_bar.open_folder_clicked.connect(self.open_folder_dialog)
        self.top_bar.export_clicked.connect(self.open_export_dialog)

        # Galeria e Edição
        self.gallery_panel.item_selected.connect(self._on_active_image_changed)
        self.gallery_panel.edit_requested.connect(self._open_edit_for_image)
        self.gallery_panel.preview_requested.connect(self._open_fullscreen_preview)
        self.gallery_panel.files_dropped.connect(self.handle_dropped_paths)
        self.gallery_panel.open_folder_requested.connect(self.open_folder_dialog)
        self.gallery_panel.reframe_requested.connect(self._start_batch_reframe)
        self.gallery_panel.remove_from_catalog_requested.connect(self._confirm_remove_from_catalog)
        self.gallery_panel.gallery_view.load_error.connect(self._on_gallery_load_error)

        self.edit_workspace.back_to_gallery_requested.connect(
            lambda: self.nav_sidebar.set_active_nav("gallery")
        )
        self.edit_workspace.reframe_requested.connect(self._reframe_single_item)
        self.edit_workspace.preview_fullscreen_requested.connect(self._open_fullscreen_preview)

        # Inspetor direito
        self.print_inspector.close_requested.connect(lambda: self.set_inspector_visible(False))
        self.print_inspector.print_settings_changed.connect(self._on_print_settings_changed)
        self.print_inspector.adjustments_changed.connect(self._on_inspector_adjustments_changed)
        self.print_inspector.reframe_batch_requested.connect(self._start_batch_reframe)
        self.print_inspector.continue_to_export_clicked.connect(self.open_export_dialog)
        self.print_inspector.show_crop_overlay_changed.connect(self._on_show_crop_overlay_changed)
        self.print_inspector.reset_triggered.connect(
            lambda _id: self.toast_manager.show("Ajustes redefinidos", "Imagem retornou ao estado original.", kind="info")
        )

        # Aba Exportações
        self.exports_panel.start_export_clicked.connect(self.open_export_dialog)

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self.open_folder_dialog)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self._focus_search)
        QShortcut(QKeySequence("Ctrl+A"), self, activated=self._shortcut_select_all)
        QShortcut(QKeySequence("Ctrl+Shift+A"), self, activated=self.gallery_panel.gallery_view.deselect_all)
        QShortcut(QKeySequence("Ctrl+E"), self, activated=self.open_export_dialog)
        QShortcut(QKeySequence("Esc"), self, activated=self._shortcut_escape)
        QShortcut(QKeySequence("G"), self, activated=lambda: self._switch_nav_if_no_input("gallery"))
        QShortcut(QKeySequence("E"), self, activated=lambda: self._switch_nav_if_no_input("edit"))
        QShortcut(QKeySequence("L"), self, activated=lambda: self._switch_nav_if_no_input("layout"))

    def _typing_in_input(self) -> bool:
        fw = QApplication.focusWidget()
        return isinstance(fw, (QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox))

    def _switch_nav_if_no_input(self, key: str) -> None:
        if not self._typing_in_input():
            self.nav_sidebar.set_active_nav(key)

    def _focus_search(self) -> None:
        if self.pages_stack.currentIndex() != 0:
            self.nav_sidebar.set_active_nav("gallery")
        self.gallery_panel.search_field.focus_input()

    def _shortcut_select_all(self) -> None:
        if not self._typing_in_input() and self.pages_stack.currentIndex() == 0:
            self.gallery_panel.gallery_view.select_all()

    def _shortcut_escape(self) -> None:
        if self.gallery_panel.search_field.input.hasFocus():
            self.gallery_panel.search_field.clear_search()
            self.gallery_panel.gallery_view.list_view.setFocus()
            return
        if self.pages_stack.currentIndex() == 1:
            self.nav_sidebar.set_active_nav("gallery")

    def _restore_window_state(self) -> None:
        geo = self._qsettings.value("enquadra/window_geometry")
        if geo:
            self.restoreGeometry(geo)
        inspector_visible = str(
            self._qsettings.value("enquadra/inspector_visible", "true")
        ).lower() == "true"
        self.set_inspector_visible(inspector_visible)

        view_mode = str(self._qsettings.value("enquadra/gallery_view_mode", "grid"))
        self.gallery_panel.set_view_mode(view_mode)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "toast_manager"):
            self.toast_manager.reposition()

    # --- Navegação & Inspetor ------------------------------------------------

    @Slot(str)
    def _on_nav_changed(self, key: str) -> None:
        index_map = {"gallery": 0, "edit": 1, "layout": 2, "exports": 3}
        target_idx = index_map.get(key, 0)
        if key == "layout":
            self._ensure_embedded_layout_editor()
            self._push_selected_photos_to_layout_editor()
        self.pages_stack.setCurrentIndex(target_idx)

        if key == "edit":
            active = self.gallery_panel.gallery_view.selection_model.active_id
            if not active and self.catalog_manager:
                ids = self.gallery_panel.gallery_view.model.ordered_filtered_ids()
                active = ids[0] if ids else None
            if active:
                self.edit_workspace.set_selected_image(active)
                self.print_inspector.set_selected_image(active)
            self.print_inspector.expand_adjustments(True)

    def set_inspector_visible(self, visible: bool) -> None:
        self.print_inspector.setVisible(visible)
        self.top_bar.set_inspector_visible(visible)
        self._qsettings.setValue("enquadra/inspector_visible", "true" if visible else "false")

    def _ensure_embedded_layout_editor(self) -> None:
        if self.layout_editor_window is not None:
            return
        from ui.layout_editor.layout_editor_window import LayoutEditorWindow

        editor = LayoutEditorWindow(LayoutManager(), self.render_pipeline, self)
        editor.setWindowFlags(Qt.WindowType.Widget)
        self.layout_editor_window = editor
        self.layout_page_layout.addWidget(editor)

    def _push_selected_photos_to_layout_editor(self) -> None:
        if not self.layout_editor_window or not self.catalog_manager:
            return
        selected = list(self.gallery_panel.gallery_view.selected_ids)
        if not selected:
            active = self.gallery_panel.gallery_view.selection_model.active_id
            selected = [active] if active else []
        if not selected:
            return
        existing_ids = {
            p.get("image_id") for p in getattr(self.layout_editor_window, "pending_photos", [])
        }
        items_data = self.catalog_manager.get_images_by_ids(selected)
        for item in items_data:
            if item["id"] in existing_ids:
                continue
            path = item.get("thumbnail_path") or item.get("path")
            if path and os.path.exists(path):
                self.layout_editor_window.add_photo_to_canvas(
                    QPixmap(path),
                    path,
                    item.get("width", 0),
                    item.get("height", 0),
                    item["id"],
                )

    @Slot()
    def open_layout_editor(self) -> None:
        """Abre a área Diagramar dentro do workspace principal."""
        self.nav_sidebar.set_active_nav("layout")

    # --- Sessões e Catálogo --------------------------------------------------

    @Slot(object, object)
    def _on_active_session_changed(self, session, catalog_manager: CatalogManager | None) -> None:
        self.catalog_manager = catalog_manager
        self.render_pipeline.catalog_manager = catalog_manager

        self.gallery_panel.set_catalog_manager(catalog_manager)
        self.print_inspector.set_catalog_manager(catalog_manager)
        self.edit_workspace.set_selected_image(None)

        if catalog_manager is not None:
            catalog_manager.catalog_changed.connect(self._sync_session_counters)

        self.top_bar.set_session_name(session.name if session else None)
        self._sync_session_counters()
        self.nav_sidebar.refresh_cache_stats()

        if session:
            self.setWindowTitle(f"Enquadra · {session.name}")
        else:
            self.setWindowTitle(f"Enquadra · {constants.APP_NAME} v{constants.APP_VERSION}")

    def _sync_session_counters(self) -> None:
        total = self.catalog_manager.get_image_count() if self.catalog_manager else 0
        self.nav_sidebar.update_session_info(self.session_manager.active_session, total)
        self.gallery_panel.refresh_summary()

    def open_folder_dialog(self) -> None:
        folder_path = QFileDialog.getExistingDirectory(self, "Selecionar Pasta de Fotografias")
        if folder_path:
            self.open_session_from_path(folder_path)

    @Slot(str)
    def open_session_from_path(self, folder_path: str) -> None:
        if not folder_path or not os.path.exists(folder_path):
            self.toast_manager.show("Pasta indisponível", f"Não foi possível localizar: {folder_path}", kind="warning")
            return
        logger.info("Opening session from path: %s", folder_path)
        self._stop_background_workers()
        self.gallery_panel.set_analyzing(True)
        self.session_manager.open_folder(folder_path)
        if not self.catalog_manager:
            self.gallery_panel.set_analyzing(False)
            return

        self.scan_thread = QThread()
        self.folder_scanner = FolderScannerWorker(folder_path, self.catalog_manager)
        self.folder_scanner.moveToThread(self.scan_thread)
        self.scan_thread.started.connect(self.folder_scanner.run)
        self.folder_scanner.scan_summary.connect(self._on_scan_summary)
        self.folder_scanner.finished.connect(self.on_scan_finished)
        self.folder_scanner.finished.connect(self.scan_thread.quit)
        self.folder_scanner.finished.connect(self.folder_scanner.deleteLater)
        self.scan_thread.finished.connect(self.scan_thread.deleteLater)
        self.scan_thread.start()

    @Slot(int, int, int)
    def _on_scan_summary(self, added: int, skipped: int, invalid: int) -> None:
        total = self.catalog_manager.get_image_count() if self.catalog_manager else added + skipped
        self._sync_session_counters()
        if invalid > 0:
            self.toast_manager.show(
                "Pasta importada com avisos",
                f"{total} fotografia(s) válidas. {invalid} arquivo(s) incompatível(is) ou ilegível(is) ignorado(s).",
                kind="warning",
            )
        elif added > 0:
            self.toast_manager.show(
                "Fotografias importadas",
                f"{added} nova(s) imagem(ns) adicionada(s) ao catálogo sem alterar os originais.",
                kind="success",
            )

    def on_scan_finished(self) -> None:
        if not self.catalog_manager:
            self.gallery_panel.set_analyzing(False)
            return

        self.preview_thread = QThread()
        self.preview_worker = PreviewWorker(self.catalog_manager, self.cache_manager)
        self.preview_worker.moveToThread(self.preview_thread)
        self.preview_thread.started.connect(self.preview_worker.run)
        self.preview_worker.finished.connect(self.on_preview_finished)
        self.preview_worker.finished.connect(self.preview_thread.quit)
        self.preview_worker.finished.connect(self.preview_worker.deleteLater)
        self.preview_thread.finished.connect(self.preview_thread.deleteLater)
        self.preview_thread.start()

    def on_preview_finished(self) -> None:
        self.gallery_panel.gallery_view.reload_items()
        self.nav_sidebar.refresh_cache_stats()

        auto_vision = (
            str(self._qsettings.value("enquadra/auto_vision", "true")).lower() == "true"
        )
        if not auto_vision or not self.catalog_manager:
            self.gallery_panel.set_analyzing(False)
            return

        ratio, orientation, fmt_key = self._current_print_ratio_and_key()
        self.vision_thread = QThread()
        self.vision_worker = VisionWorker(
            self.catalog_manager,
            self.cache_manager,
            target_ratio=ratio,
            orientation=orientation,
            format_key=fmt_key,
        )
        self.vision_worker.moveToThread(self.vision_thread)
        self.vision_thread.started.connect(self.vision_worker.run)
        self.vision_worker.item_analyzed.connect(self._on_item_vision_updated)
        self.vision_worker.finished.connect(self.on_vision_finished)
        self.vision_worker.finished.connect(self.vision_thread.quit)
        self.vision_worker.finished.connect(self.vision_worker.deleteLater)
        self.vision_thread.finished.connect(self.vision_thread.deleteLater)
        self.vision_thread.start()

    @Slot(str)
    def _on_item_vision_updated(self, image_id: str) -> None:
        if self.catalog_manager:
            self.catalog_manager.items_updated.emit([image_id])
        if self.edit_workspace.preview_panel.current_image_id == image_id:
            self.edit_workspace.preview_panel._sync_crop_overlay()

    def on_vision_finished(self) -> None:
        self.gallery_panel.set_analyzing(False)
        self.gallery_panel.refresh_summary()

    @Slot(list)
    def handle_dropped_paths(self, paths: list[str]) -> None:
        dirs = [p for p in paths if os.path.isdir(p)]
        files = [p for p in paths if os.path.isfile(p)]

        if dirs and not files and len(dirs) == 1:
            self.open_session_from_path(dirs[0])
            return

        if dirs:
            for d in dirs:
                if not self.catalog_manager:
                    self.open_session_from_path(d)
                else:
                    for root_dir, _, dir_files in os.walk(d):
                        files.extend(os.path.join(root_dir, name) for name in dir_files)

        if files:
            self._ingest_file_paths(files)

    def _ingest_file_paths(self, file_paths: list[str]) -> None:
        from core.image_engine.plugin_manager import PluginManager
        from models.image_item import ImageItem

        if not self.catalog_manager:
            self.session_manager.open_folder(str(Path(file_paths[0]).parent))
            if not self.catalog_manager:
                self.toast_manager.show("Erro ao abrir sessão", "Não foi possível criar sessão para estes arquivos.", kind="error")
                return

        pm = PluginManager()
        batch = []
        invalid = 0
        for path_str in file_paths:
            try:
                norm_path = os.path.normpath(path_str)
                p_obj = Path(norm_path)
                dec = pm.get_decoder_for_extension(p_obj.suffix.lower())
                if dec is None:
                    invalid += 1
                    continue
                img_size = dec.load_size(norm_path)
                if img_size is None:
                    invalid += 1
                    continue
                st = os.stat(norm_path)
                batch.append(
                    ImageItem(
                        name=p_obj.name,
                        path=norm_path,
                        extension=p_obj.suffix.lower(),
                        size=st.st_size,
                        dimensions=(img_size.width(), img_size.height()),
                        created_date=datetime.fromtimestamp(st.st_ctime),
                    )
                )
            except Exception:
                invalid += 1

        if batch:
            self.catalog_manager.add_images(batch)
            self.on_scan_finished()
            msg = f"{len(batch)} fotografia(s) adicionadas."
            if invalid:
                msg += f" {invalid} inválida(s) ignorada(s)."
            self.toast_manager.show("Importação concluída", msg, kind="success")
        elif invalid:
            self.toast_manager.show(
                "Arquivos incompatíveis",
                f"Nenhuma imagem válida encontrada ({invalid} arquivo(s) não suportado(s)).",
                kind="warning",
            )

    @Slot(list)
    def _confirm_remove_from_catalog(self, item_ids: list[str]) -> None:
        if not self.catalog_manager or not item_ids:
            return
        reply = QMessageBox.question(
            self,
            "Remover do catálogo",
            f"Remover {len(item_ids)} fotografia(s) desta sessão?\n\n"
            "As imagens originais no seu computador NÃO serão apagadas.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            removed = self.catalog_manager.remove_images(item_ids)
            if removed:
                self.gallery_panel.gallery_view.selection_model.deselect_all()
                self.toast_manager.show(
                    "Removida do catálogo",
                    f"{removed} registro(s) removido(s) da sessão (originais intactos).",
                    kind="info",
                )

    @Slot(str, str)
    def _on_gallery_load_error(self, _item_id: str, message: str) -> None:
        self.toast_manager.show("Erro ao carregar imagem", message, kind="warning")

    # --- Seleção, Impressão e Edição -----------------------------------------

    @Slot(str)
    def _on_active_image_changed(self, image_id: str) -> None:
        target = image_id or None
        self.print_inspector.set_selected_image(target)
        if self.pages_stack.currentIndex() == 1:
            self.edit_workspace.set_selected_image(target)

    @Slot(str)
    def _open_edit_for_image(self, image_id: str) -> None:
        self.gallery_panel.gallery_view.selection_model.set_active(image_id)
        self.print_inspector.set_selected_image(image_id)
        self.edit_workspace.set_selected_image(image_id)
        self.nav_sidebar.set_active_nav("edit")

    @Slot(str)
    def _open_fullscreen_preview(self, image_id: str) -> None:
        if not self.catalog_manager:
            return
        rows = self.gallery_panel.gallery_view.model._filtered_items
        paths = [r["path"] for r in rows if r.get("path") and os.path.exists(r["path"])]
        if not paths:
            return
        cur_idx = 0
        for idx, r in enumerate(rows):
            if r["id"] == image_id and r.get("path") in paths:
                cur_idx = paths.index(r["path"])
                break
        dlg = PreviewDialog(paths, cur_idx, parent=self)
        dlg.exec()

    @Slot(str, int, str)
    def _on_print_settings_changed(self, format_str: str, dpi: int, orientation: str) -> None:
        self.gallery_panel.set_print_settings(format_str, dpi, orientation)
        self.edit_workspace.set_print_settings(format_str, dpi, orientation)

    @Slot(str)
    def _on_inspector_adjustments_changed(self, image_id: str) -> None:
        if self.edit_workspace.preview_panel.current_image_id == image_id:
            self.edit_workspace.set_selected_image(image_id)

    @Slot(bool)
    def _on_show_crop_overlay_changed(self, show: bool) -> None:
        self.edit_workspace.preview_panel.view.crop_overlay.setVisible(show)

    def _current_print_ratio_and_key(self) -> tuple[float | None, str, str]:
        fmt_str = self.print_inspector.current_format_str()
        orientation = self.print_inspector.current_orientation()
        dims = parse_print_format(fmt_str)
        ratio = (dims[0] / dims[1]) if (dims and dims[1] != 0) else None
        return ratio, orientation, f"{fmt_str}|{orientation}"

    @Slot(str)
    def _reframe_single_item(self, image_id: str) -> None:
        if not self.catalog_manager or not image_id:
            return
        ratio, orientation, fmt_key = self._current_print_ratio_and_key()
        if not ratio:
            return
        data = self.catalog_manager.get_image_data_by_id(image_id)
        if not data:
            return
        state = ImageState.from_json(data.get("metadata_json"))
        if state.crop_source == "manual":
            state.crop_source = "auto"
            state.crop = None
            self.catalog_manager._repository.update_field(image_id, "metadata_json", state.to_json())

        worker = VisionWorker(self.catalog_manager, self.cache_manager)
        try:
            worker.analyze_item_sync(
                image_id, target_ratio=ratio, orientation=orientation, format_key=fmt_key
            )
        finally:
            worker.face_detector.close()

        self.catalog_manager.items_updated.emit([image_id])
        self.edit_workspace.set_selected_image(image_id)
        self.print_inspector.set_selected_image(image_id)
        self.toast_manager.show("Enquadramento atualizado", "Recorte inteligente recalculado.", kind="success")

    def _start_batch_reframe(self, target_override: list[str] | None = None) -> None:
        if not self.catalog_manager:
            self.toast_manager.show("Nenhuma sessão aberta", "Abra uma pasta primeiro.", kind="warning")
            return
        if target_override:
            target_ids = list(target_override)
        else:
            sel = list(self.gallery_panel.gallery_view.selected_ids)
            target_ids = sel if sel else None

        ratio, orientation, fmt_key = self._current_print_ratio_and_key()
        if not ratio:
            return

        total = len(target_ids) if target_ids else self.catalog_manager.get_image_count()
        if total == 0:
            return

        self.gallery_panel.set_analyzing(True)
        self.toast_manager.show("Enquadramento inteligente", f"Analisando {total} fotografia(s) em segundo plano...", kind="info")

        self.batch_vision_thread = QThread()
        self.batch_vision_worker = VisionWorker(
            self.catalog_manager,
            self.cache_manager,
            target_ratio=ratio,
            orientation=orientation,
            format_key=fmt_key,
            target_ids=target_ids,
        )
        self.batch_vision_worker.moveToThread(self.batch_vision_thread)
        self.batch_vision_thread.started.connect(self.batch_vision_worker.run)
        self.batch_vision_worker.item_analyzed.connect(self._on_item_vision_updated)
        self.batch_vision_worker.finished.connect(self._on_reframe_finished)
        self.batch_vision_worker.finished.connect(self.batch_vision_thread.quit)
        self.batch_vision_worker.finished.connect(self.batch_vision_worker.deleteLater)
        self.batch_vision_thread.finished.connect(self.batch_vision_thread.deleteLater)
        self.batch_vision_thread.start()

    def _on_reframe_finished(self) -> None:
        self.gallery_panel.set_analyzing(False)
        self.gallery_panel.gallery_view.reload_items()
        cur_id = self.print_inspector.current_image_id
        if cur_id:
            self.print_inspector.set_selected_image(cur_id)
            if self.pages_stack.currentIndex() == 1:
                self.edit_workspace.set_selected_image(cur_id)
        self.toast_manager.show("Enquadramento concluído", "Recortes inteligentes prontos para revisão.", kind="success")

    # --- Exportação (Modal -> ExportWorker -> ProgressDialog) -----------------

    def open_export_dialog(self) -> None:
        if not self.catalog_manager or self.catalog_manager.get_image_count() == 0:
            self.toast_manager.show("Nenhuma fotografia para exportar", "Abra uma pasta com fotografias primeiro.", kind="warning")
            return

        selected_ids = list(self.gallery_panel.gallery_view.selected_ids)
        if not selected_ids:
            # Se nenhuma checkbox marcada, oferece exportar foto ativa ou todo o lote visível
            filtered_ids = self.gallery_panel.gallery_view.model.ordered_filtered_ids()
            active = self.gallery_panel.gallery_view.selection_model.active_id
            selected_ids = [active] if active else filtered_ids

        dlg = ExportDialog(len(selected_ids), parent=self)
        if dlg.exec() != ExportDialog.DialogCode.Accepted:
            return

        cfg = dlg.result_config()
        if cfg["open_layout_editor"]:
            self.nav_sidebar.set_active_nav("layout")
            return

        if not selected_ids:
            self.toast_manager.show("Seleção vazia", "Selecione ao menos uma fotografia.", kind="warning")
            return

        self._run_export_worker(selected_ids, cfg)

    def _run_export_worker(self, selected_ids: list[str], cfg: dict) -> None:
        out_dir = cfg["output_dir"]
        out_format = cfg["output_format"]
        quality = cfg["quality"]
        layout_preset_id = cfg["layout_preset_id"]

        print_fmt = self.print_inspector.current_format_str()
        dpi = self.print_inspector.current_dpi()
        orientation = self.print_inspector.current_orientation()
        fit_mode = self.print_inspector.current_fit_mode()
        dims = parse_print_format(print_fmt)
        width_cm, height_cm = dims if dims else (None, None)
        target_ratio = (width_cm / height_cm) if (width_cm and height_cm) else None

        project_name = (
            self.session_manager.active_session.name
            if self.session_manager.active_session
            else "Enquadra"
        )

        self._export_total = len(selected_ids)
        self._export_success = 0
        self._export_errors = 0
        self._current_export_meta = {
            "mode_label": "Página diagramada" if layout_preset_id else f"Imagens individuais ({out_format})",
            "output_dir": out_dir,
            "details": f"{print_fmt} · {dpi} DPI",
        }

        progress_dlg = ExportProgressDialog(self._export_total, out_dir, parent=self)
        self._active_progress_dialog = progress_dlg

        self.export_thread = QThread()
        self.export_worker = ExportWorker(
            catalog_manager=self.catalog_manager,
            selected_ids=selected_ids,
            output_dir=out_dir,
            output_format=out_format,
            quality=quality,
            target_ratio=target_ratio,
            name_pattern="",
            layout_preset_id=layout_preset_id,
            project_name=project_name,
            width_cm=width_cm,
            height_cm=height_cm,
            dpi=dpi,
            orientation=orientation,
            embed_icc=True,
            cache_manager=self.cache_manager,
            format_key=f"{print_fmt}|{orientation}",
            fit_mode=fit_mode,
        )
        self.export_worker.moveToThread(self.export_thread)

        progress_dlg.cancel_requested.connect(self.export_worker.cancel)
        self.export_thread.started.connect(self.export_worker.run)
        self.export_worker.signals.current_file.connect(progress_dlg.set_current_file)
        self.export_worker.signals.progress.connect(progress_dlg.update_progress)
        self.export_worker.signals.finished.connect(self._on_export_finished)

        self.export_worker.signals.finished.connect(self.export_thread.quit)
        self.export_worker.signals.finished.connect(self.export_worker.deleteLater)
        self.export_thread.finished.connect(self.export_thread.deleteLater)

        self.export_thread.start()
        progress_dlg.exec()
        self._active_progress_dialog = None

    @Slot(int, int)
    def _on_export_finished(self, success: int, errors: int) -> None:
        self._export_success = success
        self._export_errors = errors
        if self._active_progress_dialog is not None:
            self._active_progress_dialog.mark_finished(success, errors)

        meta = self._current_export_meta
        self.exports_panel.add_export_record(
            timestamp=datetime.now().strftime("%H:%M"),
            mode_label=meta.get("mode_label", "Exportação"),
            success_count=success,
            error_count=errors,
            output_dir=meta.get("output_dir", ""),
            details=meta.get("details", ""),
        )
        self.nav_sidebar.set_exports_count(self.exports_panel.count())
        self.gallery_panel.gallery_view.reload_items()

        if errors > 0:
            self.toast_manager.show(
                "Exportação finalizada com avisos",
                f"{success} exportada(s) e {errors} erro(s). Originais intactos.",
                kind="warning",
            )
        else:
            self.toast_manager.show(
                "Exportação concluída",
                f"{success} fotografia(s) exportada(s) para {meta.get('output_dir', '')}.",
                kind="success",
            )

    # --- Diálogos auxiliares -------------------------------------------------

    def _open_sessions_dialog(self) -> None:
        dlg = SessionDialog(self.session_manager, parent=self)
        dlg.session_chosen.connect(self.open_session_from_path)
        dlg.open_folder_requested.connect(self.open_folder_dialog)
        dlg.exec()

    def _on_remove_session(self, session_id: str) -> None:
        self.session_manager.remove_session(session_id)
        self.toast_manager.show("Sessão removida do histórico", "A pasta original no disco não foi alterada.", kind="info")

    def _open_shortcuts_dialog(self) -> None:
        ShortcutsDialog(parent=self).exec()

    def _open_preferences_dialog(self) -> None:
        dlg = PreferencesDialog(parent=self)
        if dlg.exec() == PreferencesDialog.DialogCode.Accepted:
            dpi = int(self._qsettings.value("enquadra/dpi", 300))
            self.print_inspector.spin_dpi.setValue(dpi)
            self.toast_manager.show("Preferências salvas", f"DPI padrão configurado em {dpi} DPI.", kind="success")

    def _show_session_info_toast(self) -> None:
        sess = self.session_manager.active_session
        total = self.catalog_manager.get_image_count() if self.catalog_manager else 0
        if sess:
            self.toast_manager.show(
                sess.name,
                f"{total} fotografia(s) · Originais preservados em {sess.root_path}",
                kind="info",
                duration_ms=5200,
            )
        else:
            self.toast_manager.show(
                "Enquadra",
                "Ajustes e recortes são 100% não destrutivos; seus arquivos originais nunca são alterados.",
                kind="info",
                duration_ms=5000,
            )

    # --- Encerramento seguro -------------------------------------------------

    def _stop_background_workers(self) -> None:
        for worker_attr, stop_method in (
            ("batch_vision_worker", "stop"),
            ("vision_worker", "stop"),
        ):
            w = getattr(self, worker_attr, None)
            if w is not None and hasattr(w, stop_method):
                try:
                    getattr(w, stop_method)()
                except RuntimeError as exc:
                    logger.debug("Worker %s already deleted: %s", worker_attr, exc)

        for thread_attr in ("scan_thread", "preview_thread", "vision_thread", "batch_vision_thread"):
            th = getattr(self, thread_attr, None)
            if th is not None:
                try:
                    if th.isRunning():
                        th.quit()
                        th.wait(1500)
                except RuntimeError as exc:
                    logger.debug("Thread %s already deleted: %s", thread_attr, exc)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._qsettings.setValue("enquadra/window_geometry", self.saveGeometry())
        view_mode = self.gallery_panel.gallery_view.delegate.view_mode()
        self._qsettings.setValue("enquadra/gallery_view_mode", view_mode)

        for worker_attr, stop_method in (
            ("export_worker", "cancel"),
            ("batch_vision_worker", "stop"),
            ("vision_worker", "stop"),
        ):
            w = getattr(self, worker_attr, None)
            if w is not None and hasattr(w, stop_method):
                try:
                    getattr(w, stop_method)()
                except RuntimeError as exc:
                    logger.debug("Worker %s already deleted on close: %s", worker_attr, exc)

        for thread_attr in ("scan_thread", "preview_thread", "vision_thread", "batch_vision_thread", "export_thread"):
            th = getattr(self, thread_attr, None)
            if th is not None:
                try:
                    if th.isRunning():
                        th.quit()
                        th.wait(2000)
                except RuntimeError as exc:
                    logger.debug("Thread %s already deleted on close: %s", thread_attr, exc)

        logger.info("MainWindow shutting down cleanly.")
        event.accept()
