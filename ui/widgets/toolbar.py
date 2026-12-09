"""
Photo Batch Pro
================

Toolbar: Contains main action buttons and search.
"""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QToolBar, QWidget, QSizePolicy, QLineEdit

class MainToolbar(QToolBar):
    """
    Main application toolbar with Unicode icons.
    """

    def __init__(self, parent=None):
        super().__init__("Main Toolbar", parent)
        self.setObjectName("TopToolbar")
        self.setIconSize(QSize(24, 24))
        self.setFixedHeight(46)
        self.setMovable(False)
        self._setup_actions()

    def _setup_actions(self) -> None:
        """Adds toolbar actions."""
        from core.ui import IconManager, StyleManager
        StyleManager.apply_toolbar(self)
        
        # File Actions
        self.add_files_action = QAction(IconManager.icon("fa5s.folder-plus"), "Adicionar", self)
        self.addAction(self.add_files_action)
        
        self.open_action = QAction(IconManager.icon("fa5s.folder-open"), "Abrir Pasta", self)
        self.addAction(self.open_action)

        self.addSeparator()

        # Batch Actions (using accent color where appropriate, though we rely on QSS for now)
        self.start_action = QAction(IconManager.icon("fa5s.play", color="#0A84FF"), "Iniciar Lote", self)
        self.addAction(self.start_action)
        self.widgetForAction(self.start_action).setObjectName("ToolbarBtnAccent")
        
        self.pause_action = QAction(IconManager.icon("fa5s.pause"), "Pausar", self)
        self.pause_action.setEnabled(False)
        self.addAction(self.pause_action)
        self.widgetForAction(self.pause_action).setObjectName("ToolbarBtn")

        self.stop_action = QAction(IconManager.icon("fa5s.stop"), "Parar", self)
        self.stop_action.setEnabled(False)
        self.addAction(self.stop_action)
        self.widgetForAction(self.stop_action).setObjectName("ToolbarBtn")
        
        self.restart_action = QAction(IconManager.icon("fa5s.undo"), "Reiniciar", self)
        self.addAction(self.restart_action)
        self.widgetForAction(self.restart_action).setObjectName("ToolbarBtn")
        
        self.addSeparator()

        # Selection Actions
        self.select_all_action = QAction(IconManager.icon("fa5s.check-double"), "Selecionar Tudo", self)
        self.addAction(self.select_all_action)

        self.deselect_all_action = QAction(IconManager.icon("fa5s.times"), "Desmarcar", self)
        self.addAction(self.deselect_all_action)
        
        self.addSeparator()
        
        # Spacer to push items to the right like mockup.py
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.addWidget(spacer)
        
        # Item Actions
        self.remove_action = QAction(IconManager.icon("fa5s.trash-alt"), "Remover", self)
        self.addAction(self.remove_action)
        
        self.export_action = QAction(IconManager.icon("fa5s.download"), "Exportar", self)
        self.addAction(self.export_action)

        self.layout_editor_action = QAction(IconManager.icon("fa5s.columns"), "Editor de Layout", self)
        self.addAction(self.layout_editor_action)

