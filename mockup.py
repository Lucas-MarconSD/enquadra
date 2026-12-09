import sys
import qtawesome as qta
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QPushButton, QTreeView, 
                             QTabWidget, QSplitter, QComboBox, QSlider, QListWidget,
                             QSpinBox, QLineEdit, QFormLayout, QFrame, QListWidgetItem, QScrollArea)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QFont, QIcon, QColor

# ==========================================
# 1. ESTILO QSS (O TEMA DARK PROFISSIONAL)
# ==========================================
STYLE_SHEET = """
/* RESET GLOBAL E FONTES */
QWidget {
    font-family: "Segoe UI", "Inter", "Roboto", sans-serif;
    font-size: 13px;
    color: #E0E0E0;
}

/* FUNDOS DOS PAINÉIS */
QMainWindow, #CentralArea { background-color: #18181A; }
#LeftPanel, #BottomGrid { background-color: #1E1E1E; }
#TopToolbar, #RightPanel { background-color: #252526; }

/* BORDAS E DIVISÓRIAS */
QSplitter::handle { background-color: #333333; }
#TopToolbar { border-bottom: 1px solid #333333; }
#LeftPanel { border-right: 1px solid #333333; }
#RightPanel { border-left: 1px solid #333333; }
#PreviewArea { border-bottom: 1px solid #333333; }

/* BOTÕES DA TOOLBAR */
#ToolbarBtn {
    background-color: transparent;
    border: none;
    border-radius: 4px;
    padding: 6px 10px;
    color: #CCCCCC;
}
#ToolbarBtn:hover { background-color: #3C3C3C; color: #FFFFFF; }
#ToolbarBtnAccent {
    background-color: rgba(10, 132, 255, 0.1);
    color: #0A84FF;
    border: none;
    border-radius: 4px;
    padding: 6px 10px;
    font-weight: bold;
}
#ToolbarBtnAccent:hover { background-color: rgba(10, 132, 255, 0.2); }

/* ÁRVORE DE PASTAS (LEFT PANEL) */
QTreeView {
    background-color: transparent;
    border: none;
    outline: none;
}
QTreeView::item { padding: 5px; border-radius: 4px; }
QTreeView::item:hover { background-color: #2A2A2B; }
QTreeView::item:selected { background-color: #0A84FF; color: white; }

/* ABAS (TABS - RIGHT PANEL) */
QTabWidget::pane { border: none; border-top: 1px solid #333333; }
QTabBar::tab {
    background-color: #252526;
    color: #888888;
    padding: 10px 15px;
    border-bottom: 2px solid transparent;
}
QTabBar::tab:hover { color: #CCCCCC; background-color: #2A2A2B; }
QTabBar::tab:selected {
    color: #FFFFFF;
    border-bottom: 2px solid #0A84FF;
    background-color: #2A2A2B;
}

/* FORMULÁRIOS (INPUTS E SELECTS) */
QLineEdit, QComboBox, QSpinBox {
    background-color: #18181A;
    border: 1px solid #3C3C3C;
    border-radius: 4px;
    padding: 5px;
    color: #E0E0E0;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border: 1px solid #0A84FF; }
QLabel { color: #AAAAAA; font-size: 12px; }

/* SLIDERS (AJUSTES) */
QSlider::groove:horizontal {
    border-radius: 2px;
    height: 4px;
    background: #333333;
}
QSlider::handle:horizontal {
    background: #0A84FF;
    width: 14px;
    margin: -5px 0;
    border-radius: 7px;
}

/* BOTÃO PRINCIPAL (APLICAR) */
#BtnApply {
    background-color: #0A84FF;
    color: white;
    border: none;
    border-radius: 4px;
    padding: 10px;
    font-weight: bold;
}
#BtnApply:hover { background-color: #1A94FF; }

/* GRID DE FOTOS */
QListWidget {
    background-color: transparent;
    border: none;
    outline: none;
}
QListWidget::item {
    background-color: black;
    border: 1px solid #333333;
    border-radius: 4px;
    margin: 5px;
}
QListWidget::item:selected { border: 2px solid #0A84FF; }
"""

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Photo Batch Pro")
        self.resize(1280, 800)
        self.setStyleSheet(STYLE_SHEET)

        # Container Principal
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. TOP TOOLBAR
        self.create_toolbar(main_layout)

        # SPLITTER PRINCIPAL (3 COLUNAS)
        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(main_splitter)

        # 2. LEFT PANEL
        self.create_left_panel(main_splitter)

        # 3. CENTER PANEL (Preview + Grid)
        self.create_center_panel(main_splitter)

        # 4. RIGHT PANEL (Configurações)
        self.create_right_panel(main_splitter)

        # Tamanhos Iniciais do Splitter [Esquerda, Centro, Direita]
        main_splitter.setSizes([250, 700, 320])

    def create_toolbar(self, parent_layout):
        toolbar = QFrame()
        toolbar.setObjectName("TopToolbar")
        toolbar.setFixedHeight(46)
        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(15, 0, 15, 0)

        # Helper para botões
        def add_btn(icon_name, text, is_accent=False):
            btn = QPushButton(text)
            btn.setIcon(qta.icon(icon_name, color='#0A84FF' if is_accent else '#CCCCCC'))
            btn.setObjectName("ToolbarBtnAccent" if is_accent else "ToolbarBtn")
            layout.addWidget(btn)

        add_btn('fa5s.folder-plus', "Adicionar")
        add_btn('fa5s.folder-open', "Abrir Pasta")
        
        # Divisor
        div = QFrame()
        div.setFrameShape(QFrame.Shape.VLine)
        div.setStyleSheet("color: #404040;")
        layout.addWidget(div)

        add_btn('fa5s.play', "Iniciar Lote", is_accent=True)
        add_btn('fa5s.pause', "Pausar")
        add_btn('fa5s.stop', "Parar")

        layout.addStretch()

        add_btn('fa5s.trash-alt', "Remover")
        add_btn('fa5s.download', "Exportar")

        parent_layout.addWidget(toolbar)

    def create_left_panel(self, splitter):
        left_panel = QFrame()
        left_panel.setObjectName("LeftPanel")
        layout = QVBoxLayout(left_panel)
        layout.setContentsMargins(0, 0, 0, 0)

        title = QLabel("PASTAS E SESSÕES")
        title.setStyleSheet("color: #888888; font-size: 11px; font-weight: bold; padding: 10px;")
        layout.addWidget(title)

        tree = QTreeView()
        tree.setHeaderHidden(True)
        # Omitindo o modelo de dados real aqui para focar no visual,
        # mas você usaria QFileSystemModel ou QStandardItemModel.
        layout.addWidget(tree)

        splitter.addWidget(left_panel)

    def create_center_panel(self, splitter):
        center_splitter = QSplitter(Qt.Orientation.Vertical)
        center_splitter.setObjectName("CentralArea")

        # Topo: Preview Grande
        preview_frame = QFrame()
        preview_frame.setObjectName("PreviewArea")
        preview_layout = QVBoxLayout(preview_frame)
        preview_label = QLabel("Visualização da Foto\\n(Preview Grande)")
        preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_label.setStyleSheet("color: #555555; font-size: 20px; border: 1px dashed #333;")
        preview_layout.addWidget(preview_label)
        center_splitter.addWidget(preview_frame)

        # Base: Grid de Thumbnails
        grid_frame = QFrame()
        grid_frame.setObjectName("BottomGrid")
        grid_layout = QVBoxLayout(grid_frame)
        grid_layout.setContentsMargins(10, 10, 10, 10)
        
        list_widget = QListWidget()
        list_widget.setViewMode(QListWidget.ViewMode.IconMode)
        list_widget.setIconSize(QSize(120, 80))
        list_widget.setResizeMode(QListWidget.ResizeMode.Adjust)
        list_widget.setSpacing(10)
        
        # Inserindo mockups no grid
        for i in range(1, 10):
            item = QListWidgetItem(f"IMG_00{i}.CR2")
            item.setIcon(qta.icon('fa5s.image', color='#555555'))
            list_widget.addItem(item)
            
        grid_layout.addWidget(list_widget)
        center_splitter.addWidget(grid_frame)

        # Tamanhos: 70% Preview, 30% Grid
        center_splitter.setSizes([700, 250])
        splitter.addWidget(center_splitter)

    def create_right_panel(self, splitter):
        right_panel = QFrame()
        right_panel.setObjectName("RightPanel")
        layout = QVBoxLayout(right_panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        tabs = QTabWidget()
        
        # Aba Impressão
        tab_print = QWidget()
        form_print = QFormLayout(tab_print)
        form_print.setContentsMargins(15, 20, 15, 20)
        
        cb_size = QComboBox()
        cb_size.addItems(["10x15 cm", "15x20 cm", "A4 (21x29.7)", "Personalizado"])
        form_print.addRow("Tamanho de Corte:", cb_size)
        
        cb_ori = QComboBox()
        cb_ori.addItems(["Paisagem", "Retrato"])
        form_print.addRow("Orientação:", cb_ori)
        
        spin_dpi = QSpinBox()
        spin_dpi.setRange(72, 1200)
        spin_dpi.setValue(300)
        form_print.addRow("Resolução (DPI):", spin_dpi)
        
        tabs.addTab(tab_print, qta.icon('fa5s.print', color='#888'), "Impressão")

        # Aba Ajustes (Sliders)
        tab_adjust = QWidget()
        layout_adjust = QVBoxLayout(tab_adjust)
        layout_adjust.setContentsMargins(15, 20, 15, 20)
        
        def add_slider(name, val):
            layout_adjust.addWidget(QLabel(name))
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(-100, 100)
            slider.setValue(val)
            layout_adjust.addWidget(slider)
            layout_adjust.addSpacing(10)

        add_slider("Nitidez (Sharpen)", 25)
        add_slider("Brilho", 0)
        add_slider("Contraste", 10)
        add_slider("Saturação", 5)
        layout_adjust.addStretch()

        tabs.addTab(tab_adjust, qta.icon('fa5s.sliders-h', color='#888'), "Ajustes")

        # Aba Saída
        tab_out = QWidget()
        tabs.addTab(tab_out, qta.icon('fa5s.cog', color='#888'), "Saída")

        layout.addWidget(tabs)

        # Rodapé com Botão Aplicar
        footer = QFrame()
        footer.setStyleSheet("border-top: 1px solid #333333; background-color: #252526;")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(15, 15, 15, 15)
        
        btn_apply = QPushButton("Aplicar a Todos Selecionados")
        btn_apply.setObjectName("BtnApply")
        btn_apply.setIcon(qta.icon('fa5s.check-double', color='white'))
        footer_layout.addWidget(btn_apply)
        
        layout.addWidget(footer)
        splitter.addWidget(right_panel)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
