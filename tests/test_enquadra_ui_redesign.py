import os
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem

from config import settings
from core.catalog.catalog_manager import CatalogManager
from core.image_engine.cache_manager import CacheManager
from core.image_engine.gpu_accelerator import GpuAccelerator
from core.image_engine.render_pipeline import RenderPipeline
from core.session.session_manager import SessionManager
from core.ui.font_manager import FontManager
from core.ui.icon_manager import IconManager
from core.ui.theme_manager import ThemeManager
from models.image_item import ImageItem
from ui.components.logo import EnquadraLogo
from ui.dialogs.export_dialog import ExportDialog
from ui.main_window import MainWindow
from ui.models.gallery_model import PAGE_SIZE


def _ensure_qapp() -> QApplication:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    FontManager.initialize()
    ThemeManager.setup_theme(app)
    return app


def test_fonts_lucide_icons_and_vector_logo():
    _ensure_qapp()
    assert "DM Sans" in FontManager.ui_family()
    assert "Manrope" in FontManager.display_family()

    required_icons = [
        "grid", "sliders-horizontal", "layout-template", "download", "folder",
        "plus", "help-circle", "settings", "info", "search", "list", "sparkles",
        "arrow-right", "check", "x", "image", "pencil", "more-horizontal",
        "clock", "alert-triangle", "chevron-right", "chevron-down",
    ]
    for name in required_icons:
        ico = IconManager.icon(name, color="#18251F", size=18)
        assert not ico.isNull(), f"Ícone Lucide ausente ou inválido: {name}"

    logo = EnquadraLogo()
    pix = logo.grab()
    assert not pix.isNull() and pix.width() > 60 and pix.height() == 32


def test_main_window_three_columns_navigation_and_inspector_toggle(tmp_path, monkeypatch):
    _ensure_qapp()
    appdata = tmp_path / "appdata"
    monkeypatch.setattr(settings, "APP_DATA_DIR", str(appdata))

    sm = SessionManager(appdata)
    cm = CacheManager(appdata / "cache")
    rp = RenderPipeline(None, GpuAccelerator())
    win = MainWindow(sm, cm, rp)
    try:
        assert win.nav_sidebar.width() == 222
        assert win.center_container.minimumWidth() >= 640
        assert win.print_inspector.minimumWidth() == 268
        assert win.pages_stack.currentIndex() == 0

        # Alterna páginas principais
        win.nav_sidebar.set_active_nav("edit")
        assert win.pages_stack.currentIndex() == 1
        win.nav_sidebar.set_active_nav("layout")
        assert win.pages_stack.currentIndex() == 2
        assert win.layout_editor_window is not None
        win.nav_sidebar.set_active_nav("exports")
        assert win.pages_stack.currentIndex() == 3
        win.nav_sidebar.set_active_nav("gallery")
        assert win.pages_stack.currentIndex() == 0

        # Ocultar e reexibir painel direito
        win.print_inspector.btn_close.click()
        assert win.print_inspector.isHidden() is True
        assert win.top_bar.btn_inspector.isHidden() is False
        win.top_bar.btn_inspector.click()
        assert win.print_inspector.isHidden() is False
        assert win.top_bar.btn_inspector.isHidden() is True
    finally:
        win.close()
        sm.close_session()


def test_virtualized_gallery_filters_search_selection_and_non_destructive_delete(tmp_path, monkeypatch):
    _ensure_qapp()
    appdata = tmp_path / "appdata"
    monkeypatch.setattr(settings, "APP_DATA_DIR", str(appdata))
    photos_dir = tmp_path / "casamento"
    photos_dir.mkdir()

    sm = SessionManager(appdata)
    cm = CacheManager(appdata / "cache")
    rp = RenderPipeline(None, GpuAccelerator())
    win = MainWindow(sm, cm, rp)
    try:
        # Estado vazio inicial
        assert win.gallery_panel.gallery_view.empty_state.isHidden() is False

        sm.open_folder(str(photos_dir))
        cat = sm.active_catalog
        assert cat is not None

        # Cria imagem pequena real em disco apenas para os primeiros itens;
        # demais registros testam virtualização com 60 fotos (> PAGE_SIZE=40)
        sample_path = photos_dir / "noiva_ideal.jpg"
        Image.new("RGB", (200, 150), (80, 140, 110)).save(sample_path)

        items = []
        # 50 fotos ideais para 15x21 @ 300 DPI (>= 1772x2480)
        for i in range(50):
            p = sample_path if i == 0 else photos_dir / f"noiva_{i:03d}.jpg"
            items.append(
                ImageItem(
                    name=p.name,
                    path=str(p),
                    extension=".jpg",
                    size=12_800_000,
                    dimensions=(2600, 3600),
                )
            )
        # 6 fotos Atenção (~85% de 1772x2480 -> ~1550x2200)
        for i in range(6):
            p = photos_dir / f"atencao_{i:02d}.jpg"
            items.append(
                ImageItem(
                    name=p.name,
                    path=str(p),
                    extension=".jpg",
                    size=4_200_000,
                    dimensions=(1550, 2200),
                )
            )
        # 4 fotos Críticas (baixa resolução 600x800)
        for i in range(4):
            p = photos_dir / f"critica_{i:02d}.jpg"
            items.append(
                ImageItem(
                    name=p.name,
                    path=str(p),
                    extension=".jpg",
                    size=350_000,
                    dimensions=(600, 800),
                )
            )
        cat.add_images(items)

        gp = win.gallery_panel
        gv = gp.gallery_view
        assert gp.lbl_total_badge.text() == "60"
        assert gv.model.rowCount() == PAGE_SIZE
        assert gv.btn_load_more.isHidden() is False
        assert "40 de 60" in gv.lbl_pagination.text()

        # Carregar mais 40 -> exibe todas as 60
        gv.model.load_more(PAGE_SIZE)
        assert gv.model.rowCount() == 60
        assert gv.btn_load_more.isHidden() is True

        # Filtro de Atenção (6) e Críticas (4)
        gp.filter_tabs.set_active_filter("attention")
        assert gv.model.rowCount() == 6
        gp.filter_tabs.set_active_filter("critical")
        assert gv.model.rowCount() == 4
        gp.filter_tabs.set_active_filter("ideal")
        assert gv.model.total_filtered_count() == 50
        assert gv.model.rowCount() == PAGE_SIZE
        gp.filter_tabs.set_active_filter("all")
        assert gv.model.total_filtered_count() == 60

        # Busca SQL segura
        gv.set_search_query("noiva_ideal")
        assert gv.model.total_filtered_count() == 1

        # Limpar busca -> testa Shift+Click, Ctrl+Click, Selecionar todas
        gv.set_search_query("")
        ordered = gv.model.ordered_filtered_ids()
        assert len(ordered) == 60
        gv.selection_model.handle_click(ordered[0], ordered, checkbox_hit=True)
        gv.selection_model.handle_click(ordered[4], ordered, shift=True, ctrl=True)
        assert len(gv.selected_ids) == 5
        assert gp.lbl_selected_badge.text() == "5 selecionadas"

        # Imagem ativa atualiza cartão de análise de qualidade no inspetor direito
        assert win.print_inspector.quality_card.property("quality") in ("ideal", "attention", "critical")
        assert win.print_inspector.quality_card.metrics_widget.isHidden() is False

        # Troca formato físico e DPI -> card de qualidade recalcula dinamicamente
        first_id = items[0].id
        gv.selection_model.set_active(first_id)
        assert win.print_inspector.quality_card.property("quality") == "ideal"
        win.print_inspector.cmb_paper.setCurrentText("A3+")
        win.print_inspector.spin_dpi.setValue(300)
        assert win.print_inspector.quality_card.property("quality") == "critical"

        # Modo lista & modo grade renderizam sem exceção via PhotoCardDelegate
        for mode in ("grid", "list"):
            gp.set_view_mode(mode)
            assert gv.delegate.view_mode() == mode
            gv.list_view.resize(700, 320)
            gv.list_view.update_grid_metrics()
            opt = QStyleOptionViewItem()
            opt.rect = gv.list_view.visualRect(gv.model.index(0, 0))
            assert opt.rect.height() > 0
            surface = QPixmap(max(300, opt.rect.width() + 20), max(240, opt.rect.height() + 20))
            surface.fill(Qt.GlobalColor.white)
            painter = QPainter(surface)
            try:
                gv.delegate.paint(painter, opt, gv.model.index(0, 0))
            finally:
                painter.end()

        # Remover do catálogo NUNCA remove arquivo original do disco
        cat.remove_images([first_id])
        assert sample_path.exists()
        assert cat.get_image_count() == 59
    finally:
        win.close()
        sm.close_session()


def test_export_dialog_and_batch_worker_preserve_originals(tmp_path, monkeypatch):
    _ensure_qapp()
    appdata = tmp_path / "appdata"
    src_dir = tmp_path / "originals"
    out_dir = tmp_path / "exported"
    src_dir.mkdir()
    out_dir.mkdir()
    monkeypatch.setattr(settings, "APP_DATA_DIR", str(appdata))

    src_img = src_dir / "retrato_cliente.png"
    Image.new("RGB", (1800, 2400), (40, 90, 120)).save(src_img)
    orig_bytes = src_img.read_bytes()

    dlg = ExportDialog(selected_count=1)
    assert dlg.result_config()["mode"] == "individual"
    dlg.close()

    cat = CatalogManager(tmp_path / "export_test.db")
    try:
        item = ImageItem(
            name=src_img.name,
            path=str(src_img),
            extension=".png",
            size=len(orig_bytes),
            dimensions=(1800, 2400),
        )
        cat.add_images([item])

        from workers.export_worker import ExportWorker

        seen_files = []
        finished = []
        worker = ExportWorker(
            catalog_manager=cat,
            selected_ids=[item.id],
            output_dir=str(out_dir),
            output_format="JPEG",
            quality=95,
            target_ratio=15.0 / 21.0,
            name_pattern="",
            width_cm=15.0,
            height_cm=21.0,
            dpi=300,
            orientation="Auto",
            fit_mode="smart",
        )
        worker.signals.current_file.connect(seen_files.append)
        worker.signals.finished.connect(lambda ok, err: finished.append((ok, err)))
        worker.run()

        assert seen_files == ["retrato_cliente.png"]
        assert finished == [(1, 0)]
        out_file = out_dir / "retrato_cliente.jpg"
        assert out_file.exists()
        assert src_img.read_bytes() == orig_bytes
    finally:
        cat.close()


def test_slot_drag_event_and_concurrent_catalog_session_switch(tmp_path, monkeypatch):
    """Previne AttributeError em Qt.MouseButton.LeftButton e erros SQLite em concorrência/troca de sessão."""
    import concurrent.futures
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtWidgets import QGraphicsSceneMouseEvent

    from ui.layout_editor.photo_item import SlotGraphicsItem

    _ensure_qapp()
    slot = SlotGraphicsItem("s1")
    slot.pixmap = QPixmap(60, 80)

    evt = QGraphicsSceneMouseEvent()
    evt.setButtonDownScreenPos(Qt.MouseButton.LeftButton, QPoint(0, 0))
    evt.setScreenPos(QPoint(100, 100))
    evt.setButtons(Qt.MouseButton.LeftButton)
    evt.setPos(QPointF(10, 10))
    # Em modo headless sem widget associado, não deve lançar AttributeError
    slot.mouseMoveEvent(evt)

    # Acesso concorrente no ImageRepository + limpeza de edit_workspace ao trocar sessão
    appdata = tmp_path / "appdata"
    monkeypatch.setattr(settings, "APP_DATA_DIR", str(appdata))
    dir_a = tmp_path / "dir_a"
    dir_b = tmp_path / "dir_b"
    dir_a.mkdir()
    dir_b.mkdir()
    img_a = dir_a / "a.jpg"
    Image.new("RGB", (400, 300), "green").save(img_a)

    sm = SessionManager(appdata)
    cm = CacheManager(appdata / "cache")
    rp = RenderPipeline(None, GpuAccelerator())
    win = MainWindow(sm, cm, rp)
    try:
        sm.open_folder(str(dir_a))
        cat_a = sm.active_catalog
        assert cat_a is not None
        item_a = ImageItem(name="a.jpg", path=str(img_a), extension=".jpg", size=100, dimensions=(400, 300))
        cat_a.add_images([item_a])

        def read_worker(_i):
            return cat_a.get_image_data_by_id(item_a.id)

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            results = list(ex.map(read_worker, range(40)))
        assert all(r is not None and r["id"] == item_a.id for r in results)

        win.edit_workspace.preview_panel.current_image_id = item_a.id
        sm.open_folder(str(dir_b))
        assert win.edit_workspace.preview_panel.current_image_id is None
    finally:
        win.close()
        sm.close_session()

