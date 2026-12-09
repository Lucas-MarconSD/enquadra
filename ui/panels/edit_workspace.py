"""Espaço central de Edição não destrutiva (enquadramento manual + resultado final)."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from core.image_engine.render_pipeline import RenderPipeline
from ui.components.buttons import SecondaryButton
from ui.theme.colors import Colors
from ui.theme.typography import Typography
from ui.widgets.preview_panel import PreviewPanel


class EditWorkspace(QWidget):
    """Envolve PreviewPanel no shell claro e minimalista do Enquadra."""

    back_to_gallery_requested = Signal()
    reframe_requested = Signal(str)
    preview_fullscreen_requested = Signal(str)

    def __init__(self, render_pipeline: RenderPipeline, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("CentralWorkspace")
        self._setup_ui(render_pipeline)

    def _setup_ui(self, render_pipeline: RenderPipeline) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Cabeçalho discreto da aba Editar
        sub_bar = QFrame()
        sub_bar.setStyleSheet(
            f"background-color: {Colors.BG_PANEL}; border-bottom: 1px solid {Colors.BORDER_SOFT};"
        )
        sub_bar.setFixedHeight(52)
        sb_layout = QHBoxLayout(sub_bar)
        sb_layout.setContentsMargins(24, 0, 24, 0)
        sb_layout.setSpacing(12)

        self.btn_back = SecondaryButton("Voltar à galeria", height=32)
        self.btn_back.clicked.connect(self.back_to_gallery_requested)

        self.lbl_title = QLabel("Edição e Enquadramento")
        self.lbl_title.setFont(Typography.panel_title(15))
        self.lbl_title.setStyleSheet(f"color: {Colors.TEXT_PRIMARY}; background: transparent;")

        self.lbl_hint = QLabel("Arraste ou redimensione a moldura sem alterar o original.")
        self.lbl_hint.setFont(Typography.meta(11))
        self.lbl_hint.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")

        sb_layout.addWidget(self.btn_back)
        sb_layout.addWidget(self.lbl_title)
        sb_layout.addWidget(self.lbl_hint, 1)
        layout.addWidget(sub_bar)

        self.preview_panel = PreviewPanel(render_pipeline, parent=self)
        self.preview_panel.controls_bar.setObjectName("EditControlsBar")
        self.preview_panel.reframe_requested.connect(self.reframe_requested)
        self.preview_panel.preview_requested.connect(self.preview_fullscreen_requested)
        layout.addWidget(self.preview_panel, 1)

    def set_selected_image(self, image_id: str | None) -> None:
        self.preview_panel.set_selected_image(image_id)

    def set_print_settings(self, format_str: str, dpi: int, orientation: str) -> None:
        self.preview_panel.set_print_settings(format_str, dpi, orientation)
