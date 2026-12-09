"""Navegação lateral esquerda fixa (#112E25) do Enquadra."""
from datetime import datetime
import os
import shutil

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QMenu,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.image_engine.cache_manager import CacheManager
from core.session.photo_session import PhotoSession
from core.session.session_manager import SessionManager
from core.ui.icon_manager import IconManager
from ui.components.buttons import SessionCard, SidebarItem
from ui.components.logo import EnquadraLogo
from ui.theme.colors import Colors


def _format_storage_size(size_bytes: int) -> str:
    if size_bytes >= 1024 ** 3:
        return f"{size_bytes / (1024 ** 3):.1f} GB".replace(".", ",")
    if size_bytes >= 1024 ** 2:
        return f"{size_bytes / (1024 ** 2):.0f} MB"
    if size_bytes >= 1024:
        return f"{size_bytes / 1024:.0f} KB"
    return f"{size_bytes} B"


def _human_day(ts: float | None) -> str:
    if not ts:
        return "recente"
    dt = datetime.fromtimestamp(ts)
    today = datetime.now().date()
    diff = (today - dt.date()).days
    if diff == 0:
        return "hoje"
    if diff == 1:
        return "ontem"
    return dt.strftime("%d/%m")


class NavigationSidebar(QFrame):
    """
    Coluna esquerda fixa (222 px, mínimo 200 px) com logotipo, navegação principal,
    card da sessão atual, nova sessão e informações reais de cache no rodapé.
    """

    nav_changed = Signal(str)          # gallery | edit | layout | exports
    new_session_clicked = Signal()
    session_selected = Signal(str)     # root_path
    help_clicked = Signal()
    preferences_clicked = Signal()
    session_remove_clicked = Signal(str)  # session_id

    def __init__(
        self,
        session_manager: SessionManager,
        cache_manager: CacheManager | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("SidebarPanel")
        self.setMinimumWidth(200)
        self.setMaximumWidth(226)
        self.setFixedWidth(222)

        self.session_manager = session_manager
        self.cache_manager = cache_manager
        self._nav_items: dict[str, SidebarItem] = {}
        self._current_nav = "gallery"

        self._setup_ui()
        self.refresh_cache_stats()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 26, 14, 18)
        root.setSpacing(0)

        # A. Logo no topo (margens ~26 px)
        logo_wrap = QWidget()
        logo_layout = QVBoxLayout(logo_wrap)
        logo_layout.setContentsMargins(12, 0, 12, 0)
        self.logo = EnquadraLogo(text_color="#FFFFFF", show_text=True)
        logo_layout.addWidget(self.logo)
        root.addWidget(logo_wrap)
        root.addSpacing(28)

        # B. Navegação principal
        nav_specs = [
            ("gallery", "Galeria", "grid", False),
            ("edit", "Editar", "sliders-horizontal", False),
            ("layout", "Diagramar", "layout-template", False),
            ("exports", "Exportações", "download", True),
        ]
        for idx, (key, label, icon_name, has_counter) in enumerate(nav_specs):
            item = SidebarItem(key, label, icon_name, show_counter=has_counter, parent=self)
            item.clicked.connect(lambda _c=False, k=key: self.set_active_nav(k))
            self._nav_items[key] = item
            root.addWidget(item)
            if idx < len(nav_specs) - 1:
                root.addSpacing(5)

        self._nav_items["gallery"].set_active(True)

        # C. Sessão atual (~30 px abaixo)
        root.addSpacing(30)
        eyebrow = QLabel("SESSÃO ATUAL")
        eyebrow.setObjectName("SidebarEyebrow")
        eyebrow.setContentsMargins(10, 0, 10, 6)
        root.addWidget(eyebrow)

        self.session_card = SessionCard(self)
        self.session_card.clicked.connect(self._show_session_menu_under_card)
        self.session_card.menu_requested.connect(self._open_session_menu)
        root.addWidget(self.session_card)
        root.addSpacing(6)

        self.btn_new_session = QPushButton("Nova sessão")
        self.btn_new_session.setObjectName("SidebarTextButton")
        self.btn_new_session.setIcon(IconManager.icon("plus", color=Colors.LIME, size=14))
        self.btn_new_session.setIconSize(QSize(14, 14))
        self.btn_new_session.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_new_session.setToolTip("Abrir pasta e iniciar nova sessão (Ctrl+O)")
        self.btn_new_session.clicked.connect(self.new_session_clicked)
        root.addWidget(self.btn_new_session)

        root.addStretch(1)

        # D. Rodapé fixado na parte inferior
        self.btn_help = QPushButton("Ajuda e atalhos")
        self.btn_help.setObjectName("SidebarFooterButton")
        self.btn_help.setIcon(IconManager.icon("help-circle", color=Colors.NAV_TEXT, size=15))
        self.btn_help.setIconSize(QSize(15, 15))
        self.btn_help.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_help.clicked.connect(self.help_clicked)

        self.btn_prefs = QPushButton("Preferências")
        self.btn_prefs.setObjectName("SidebarFooterButton")
        self.btn_prefs.setIcon(IconManager.icon("settings", color=Colors.NAV_TEXT, size=15))
        self.btn_prefs.setIconSize(QSize(15, 15))
        self.btn_prefs.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prefs.clicked.connect(self.preferences_clicked)

        root.addWidget(self.btn_help)
        root.addSpacing(2)
        root.addWidget(self.btn_prefs)
        root.addSpacing(10)

        sep = QFrame()
        sep.setObjectName("SidebarSeparator")
        sep.setFrameShape(QFrame.Shape.HLine)
        root.addWidget(sep)
        root.addSpacing(10)

        cache_wrap = QWidget()
        c_layout = QVBoxLayout(cache_wrap)
        c_layout.setContentsMargins(8, 0, 8, 0)
        c_layout.setSpacing(4)

        self.lbl_cache_title = QLabel("Cache local — 0 MB")
        self.lbl_cache_title.setObjectName("CacheTitle")
        self.lbl_cache_free = QLabel("Calculando espaço...")
        self.lbl_cache_free.setObjectName("CacheSubtitle")

        self.cache_bar = QProgressBar()
        self.cache_bar.setObjectName("CacheProgressBar")
        self.cache_bar.setTextVisible(False)
        self.cache_bar.setRange(0, 100)
        self.cache_bar.setValue(0)

        c_layout.addWidget(self.lbl_cache_title)
        c_layout.addWidget(self.cache_bar)
        c_layout.addWidget(self.lbl_cache_free)
        root.addWidget(cache_wrap)

    def set_active_nav(self, key: str, emit: bool = True) -> None:
        if key not in self._nav_items:
            return
        self._current_nav = key
        for k, item in self._nav_items.items():
            item.set_active(k == key)
        if emit:
            self.nav_changed.emit(key)

    def set_exports_count(self, count: int) -> None:
        if "exports" in self._nav_items:
            self._nav_items["exports"].set_count(count)

    def update_session_info(self, session: PhotoSession | None, photo_count: int) -> None:
        if not session:
            self.session_card.set_session(None, "Abra uma pasta")
            return
        meta = f"{photo_count} fotos · {_human_day(session.last_accessed)}"
        self.session_card.set_session(session.name, meta)

    def refresh_cache_stats(self) -> None:
        cache_bytes = 0
        target_dir = self.cache_manager.base_dir if self.cache_manager else self.session_manager.app_data_path
        try:
            if target_dir.exists():
                for root_dir, _, files in os.walk(target_dir):
                    for fn in files:
                        try:
                            cache_bytes += (os.stat(os.path.join(root_dir, fn))).st_size
                        except OSError:
                            pass
        except OSError:
            cache_bytes = 0

        free_bytes = 0
        total_bytes = 1
        try:
            usage = shutil.disk_usage(str(target_dir))
            free_bytes = usage.free
            total_bytes = max(1, usage.total)
        except OSError:
            pass

        self.lbl_cache_title.setText(f"Cache local — {_format_storage_size(cache_bytes)}")
        self.lbl_cache_free.setText(f"{_format_storage_size(free_bytes)} disponíveis")
        used_ratio = int(min(100, max(3, ((total_bytes - free_bytes) / total_bytes) * 100))) if free_bytes else 5
        self.cache_bar.setValue(used_ratio)

    def _show_session_menu_under_card(self) -> None:
        self._open_session_menu(self.session_card.btn_more)

    def _open_session_menu(self, anchor: QWidget) -> None:
        menu = QMenu(self)
        act_open = QAction(IconManager.icon("folder-open", Colors.TEXT_PRIMARY, 14), "Abrir nova pasta...", self)
        act_open.triggered.connect(self.new_session_clicked)
        menu.addAction(act_open)

        recents = self.session_manager.get_recent_sessions()
        if recents:
            recent_menu = menu.addMenu(IconManager.icon("clock", Colors.TEXT_PRIMARY, 14), "Sessões recentes")
            for sess in recents[:10]:
                act = QAction(f"{sess.name}  ({sess.root_path})", self)
                act.triggered.connect(lambda _c=False, p=sess.root_path: self.session_selected.emit(p))
                recent_menu.addAction(act)

        if self.session_manager.active_session:
            menu.addSeparator()
            sid = self.session_manager.active_session.session_id
            act_remove = QAction(
                IconManager.icon("trash-2", Colors.QUALITY_CRITICAL_TEXT, 14),
                "Remover sessão do histórico",
                self,
            )
            act_remove.triggered.connect(lambda: self.session_remove_clicked.emit(sid))
            menu.addAction(act_remove)

        pos = anchor.mapToGlobal(anchor.rect().bottomLeft())
        menu.exec(pos)
