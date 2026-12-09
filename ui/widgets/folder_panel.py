"""
Photo Batch Pro
================

Folder Panel: Displays a tree view of opened folders and collections.
"""
from PySide6.QtWidgets import QWidget, QVBoxLayout, QTreeWidget, QTreeWidgetItem, QMenu, QInputDialog, QMessageBox, QHBoxLayout, QLabel, QToolButton
from PySide6.QtCore import Qt, Signal, QSettings, QEvent
from PySide6.QtGui import QIcon

from core.session.session_manager import SessionManager
from utils.icon_manager import get_icon
from config import constants

from PySide6.QtWidgets import QHeaderView

class FolderPanel(QWidget):
    """
    A widget for displaying a tree of folders and open sessions.
    """

    session_selected = Signal(str)

    def __init__(
        self,
        session_manager: SessionManager,
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("FolderPanel")
        self.session_manager = session_manager

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Title Label to match the requested design (Coluna 1)
        self.title_label = QLabel("Pastas e Sessões")
        self.title_label.setObjectName("FolderPanelTitle")
        layout.addWidget(self.title_label)

        self.settings = QSettings(constants.ORGANIZATION_NAME, constants.APP_NAME)
        
        self.tree_widget = QTreeWidget()
        self.tree_widget.setColumnCount(2)
        self.tree_widget.setHeaderHidden(True)
        self.tree_widget.setIndentation(12)
        self.tree_widget.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.tree_widget.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree_widget.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.tree_widget.setColumnWidth(1, 24)
        self.tree_widget.setMouseTracking(True)
        
        self.tree_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.tree_widget.itemChanged.connect(self._on_item_changed)
        
        self.tree_widget.setDragEnabled(True)
        self.tree_widget.setAcceptDrops(True)
        self.tree_widget.setDropIndicatorShown(True)
        self.tree_widget.setDragDropMode(QTreeWidget.DragDropMode.InternalMove)
        
        self.tree_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree_widget.customContextMenuRequested.connect(self._on_context_menu)
        
        layout.addWidget(self.tree_widget)

        self._setup_default_sections()
        
        self.session_manager.recent_sessions_changed.connect(self._on_sessions_changed)
        self.tree_widget.entered.connect(self._on_item_entered)
        self.last_hovered_item = None

    def _on_item_entered(self, index):
        item = self.tree_widget.itemFromIndex(index)
        if self.last_hovered_item and self.last_hovered_item != item:
            self._set_remove_btn_visible(self.last_hovered_item, False)
            
        if item and item != self.recent_item:
            self._set_remove_btn_visible(item, True)
            self.last_hovered_item = item
            
    def _set_remove_btn_visible(self, item, visible):
        widget = self.tree_widget.itemWidget(item, 1)
        if widget:
            widget.setVisible(visible)
            
    def leaveEvent(self, event):
        if self.last_hovered_item:
            self._set_remove_btn_visible(self.last_hovered_item, False)
            self.last_hovered_item = None
        super().leaveEvent(event)

    def _on_sessions_changed(self, sessions):
        self.refresh_sessions()

    def _on_context_menu(self, pos):
        item = self.tree_widget.itemAt(pos)
        menu = QMenu(self)
        
        new_folder_action = menu.addAction("Nova Pasta")
        
        remove_action = None
        rename_action = None
        
        if item and item != self.recent_item:
            rename_action = menu.addAction("Renomear")
            remove_action = menu.addAction("Excluir")
            
        action = menu.exec(self.tree_widget.viewport().mapToGlobal(pos))
        
        if action == new_folder_action:
            self._create_new_folder(item if item else self.recent_item)
        elif action == rename_action and item:
            self.tree_widget.editItem(item)
        elif action == remove_action and item:
            self._remove_item(item)
            
    def _create_new_folder(self, parent_item):
        child = QTreeWidgetItem(["Nova Pasta"])
        child.setFlags(child.flags() | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsDropEnabled)
        child.setData(0, Qt.ItemDataRole.UserRole, "folder")
        
        if parent_item.data(0, Qt.ItemDataRole.UserRole) != "folder" and parent_item != self.recent_item:
            parent_item = parent_item.parent() or self.recent_item
            
        parent_item.addChild(child)
        self._apply_custom_widget(child, "fa5s.folder")
        parent_item.setExpanded(True)
        self.tree_widget.editItem(child)
        self._save_tree_state()
        
    def _remove_item(self, item):
        reply = QMessageBox.question(
            self, 'Confirmar Exclusão', 
            f'Tem certeza que deseja remover "{item.text(0)}"?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, 
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            root_path = item.data(0, Qt.ItemDataRole.UserRole)
            if root_path and root_path != "folder":
                self.session_manager.remove_session(root_path)
            
            parent = item.parent()
            if parent:
                parent.removeChild(item)
            else:
                self.tree_widget.takeTopLevelItem(self.tree_widget.indexOfTopLevelItem(item))
            self._save_tree_state()

    def _setup_default_sections(self) -> None:
        """Adds the main sections like Folders, Favorites, etc."""
        self.recent_item = self._add_top_level_item("Arquivos Abertos", "fa5s.history")
        self.recent_item.setFlags(self.recent_item.flags() | Qt.ItemFlag.ItemIsDropEnabled)
        self.recent_item.setFlags(self.recent_item.flags() & ~Qt.ItemFlag.ItemIsDragEnabled)
        self._load_tree_state()
        self.refresh_sessions()
        
    def _apply_custom_widget(self, item, icon_path):
        from core.ui import IconManager, StyleManager
        # Assuming icon_path corresponds to an icon name without extension
        icon_name = icon_path.replace('.svg', '')
        item.setIcon(0, IconManager.icon(icon_name))
        
        btn = QToolButton()
        btn.setIcon(IconManager.icon("fa5s.times"))
        btn.setToolTip("Remover")
        StyleManager.apply_button(btn, variant="ghost")
        btn.setVisible(False)
        btn.clicked.connect(lambda: self._remove_item(item))
        
        self.tree_widget.setItemWidget(item, 1, btn)

    def refresh_sessions(self):
        """Adds newly opened sessions to the tree view if not present."""
        existing_paths = self._get_all_item_paths(self.recent_item)
        
        for session in self.session_manager.get_recent_sessions():
            if session.root_path not in existing_paths:
                child = QTreeWidgetItem([session.name])
                child.setFlags(child.flags() | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsDragEnabled)
                child.setData(0, Qt.ItemDataRole.UserRole, session.root_path)
                self.recent_item.addChild(child)
                self._apply_custom_widget(child, "fa5s.folder")
                existing_paths.add(session.root_path)
            
        self.recent_item.setExpanded(True)
        self._save_tree_state()

    def _get_all_item_paths(self, parent_item):
        paths = set()
        for i in range(parent_item.childCount()):
            child = parent_item.child(i)
            data = child.data(0, Qt.ItemDataRole.UserRole)
            if data != "folder":
                paths.add(data)
            paths.update(self._get_all_item_paths(child))
        return paths

    def _on_item_changed(self, item, column):
        self._save_tree_state()

    def _on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        """Handles double clicking on a session."""
        root_path = item.data(0, Qt.ItemDataRole.UserRole)
        if root_path and root_path != "folder":
            self.session_selected.emit(root_path)

    def _add_top_level_item(self, name: str, icon_name: str) -> QTreeWidgetItem:
        """Helper to add a top-level item to the tree."""
        from core.ui import IconManager
        item = QTreeWidgetItem([name])
        icon_clean = icon_name.replace('.svg', '')
        item.setIcon(0, IconManager.icon(icon_clean))
        self.tree_widget.addTopLevelItem(item)
        return item
        
    def _save_tree_state(self):
        state = self._serialize_item(self.recent_item)
        self.settings.setValue("folder_panel_hierarchy", state)
        
    def _serialize_item(self, item):
        children = []
        for i in range(item.childCount()):
            child = item.child(i)
            child_data = {
                "name": child.text(0),
                "type": "folder" if child.data(0, Qt.ItemDataRole.UserRole) == "folder" else "session",
                "path": child.data(0, Qt.ItemDataRole.UserRole),
                "children": self._serialize_item(child)
            }
            children.append(child_data)
        return children
        
    def _load_tree_state(self):
        state = self.settings.value("folder_panel_hierarchy", [])
        if isinstance(state, list):
            self.recent_item.takeChildren()
            self._deserialize_item(self.recent_item, state)
            
    def _deserialize_item(self, parent_item, children_data):
        for data in children_data:
            child = QTreeWidgetItem([data["name"]])
            child.setFlags(child.flags() | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsDragEnabled)
            
            is_folder = data["type"] == "folder"
            child.setData(0, Qt.ItemDataRole.UserRole, data["path"])
            if is_folder:
                child.setFlags(child.flags() | Qt.ItemFlag.ItemIsDropEnabled)
                
            parent_item.addChild(child)
            icon_name = "fa5s.folder"
            self._apply_custom_widget(child, icon_name)
            
            if "children" in data:
                self._deserialize_item(child, data["children"])