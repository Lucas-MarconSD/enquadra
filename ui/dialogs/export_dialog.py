"""Modal central de configuração de exportação com backdrop translúcido (#112E25 @ 48%)."""
import logging
import os
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSettings, QStandardPaths, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from config import constants
from core.layout_engine.layout_manager import LayoutManager
from core.ui.icon_manager import IconManager
from core.ui.theme_manager import refresh_widget_style
from ui.components.buttons import PrimaryButton, SecondaryButton, TextActionButton
from ui.components.icon_button import IconButton
from ui.theme.colors import Colors
from ui.theme.typography import Typography

logger = logging.getLogger(__name__)


def default_export_dir() -> str:
    desktop = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation)
    base = Path(desktop) if desktop else Path.home()
    return str(base / "Enquadra")


def compact_path_label(path_str: str) -> str:
    desktop = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation)
    try:
        p = Path(path_str)
        if desktop and p.parent == Path(desktop):
            return f"Área de Trabalho / {p.name}"
    except OSError as exc:
        logger.debug("Compact path check failed for %s: %s", path_str, exc)
    return path_str


class _SelectableOptionCard(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("ExportOptionCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setProperty("selected", "false")
        self._on_click = None

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        refresh_widget_style(self)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._on_click:
            self._on_click()
        super().mousePressEvent(event)


class ExportDialog(QDialog):
    """
    Modal central sobre backdrop verde-escuro (~48% opacidade):
    - Card branco (~404 px), raio 16 px, sombra suave, padding 27 px.
    - Escolha entre 'Imagens individuais' (JPEG/PNG/TIFF + qualidade) e
      'Página diagramada' (abrir Editor de Layout ou usar molde salvo).
    """

    def __init__(
        self,
        selected_count: int,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._selected_count = max(0, int(selected_count))
        self._settings = QSettings(constants.ORGANIZATION_NAME, constants.APP_NAME)
        self._mode = "individual"  # "individual" | "layout"
        self._output_dir = str(self._settings.value("enquadra/export_dir", default_export_dir()))

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)

        if parent is not None:
            self.setGeometry(parent.geometry())
        else:
            self.resize(900, 680)

        self._setup_ui()
        self._select_mode("individual")

    def _setup_ui(self) -> None:
        backdrop = QVBoxLayout(self)
        backdrop.setContentsMargins(24, 24, 24, 24)
        backdrop.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.card = QFrame(self)
        self.card.setObjectName("ModalCard")
        self.card.setFixedWidth(404)

        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 12)
        shadow.setColor(QColor(17, 46, 37, 72))
        self.card.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(27, 24, 27, 27)
        layout.setSpacing(14)

        # Topo: Ícone Download + botão fechar X
        top_row = QHBoxLayout()
        icon_tile = QLabel()
        icon_tile.setObjectName("ModalIconTile")
        icon_tile.setFixedSize(42, 42)
        icon_tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_tile.setPixmap(IconManager.render_svg_pixmap("download", color=Colors.PRIMARY, size=20))

        btn_close = IconButton(
            "x",
            tooltip="Fechar modal (Esc)",
            icon_size=16,
            button_size=32,
            color=Colors.TEXT_SECONDARY,
            hover_color=Colors.TEXT_PRIMARY,
        )
        btn_close.clicked.connect(self.reject)

        top_row.addWidget(icon_tile)
        top_row.addStretch(1)
        top_row.addWidget(btn_close, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top_row)

        # Eyebrow + Título + Descrição
        eyebrow = QLabel("ÚLTIMA ETAPA")
        eyebrow.setObjectName("EyebrowLabel")

        lbl_title = QLabel("Pronto para exportar")
        lbl_title.setFont(Typography.panel_title(20))
        lbl_title.setStyleSheet(f"color: {Colors.TEXT_PRIMARY}; background: transparent;")

        count_txt = (
            f"{self._selected_count} fotografia{'s' if self._selected_count != 1 else ''} serão preparadas "
            "sem alterar os arquivos originais."
            if self._selected_count > 0
            else "Selecione fotografias na galeria para iniciar a exportação."
        )
        self.lbl_desc = QLabel(count_txt)
        self.lbl_desc.setFont(Typography.body(12))
        self.lbl_desc.setWordWrap(True)
        self.lbl_desc.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")

        title_block = QVBoxLayout()
        title_block.setSpacing(4)
        title_block.addWidget(eyebrow)
        title_block.addWidget(lbl_title)
        title_block.addWidget(self.lbl_desc)
        layout.addLayout(title_block)

        # Opção 1: Imagens individuais
        self.opt_individual = _SelectableOptionCard(self.card)
        self.opt_individual._on_click = lambda: self._select_mode("individual")
        opt1_l = QVBoxLayout(self.opt_individual)
        opt1_l.setContentsMargins(14, 12, 14, 12)
        opt1_l.setSpacing(8)

        opt1_hdr = QHBoxLayout()
        self.ind_icon = QLabel()
        self.ind_icon.setFixedSize(18, 18)
        self.ind_icon.setPixmap(IconManager.render_svg_pixmap("image", color=Colors.PRIMARY, size=16))
        lbl_opt1 = QLabel("Imagens individuais")
        lbl_opt1.setFont(Typography.button(13))
        self.ind_check = QLabel()
        self.ind_check.setFixedSize(18, 18)
        opt1_hdr.addWidget(self.ind_icon)
        opt1_hdr.addWidget(lbl_opt1, 1)
        opt1_hdr.addWidget(self.ind_check)
        opt1_l.addLayout(opt1_hdr)

        self.ind_details = QWidget()
        ind_row = QHBoxLayout(self.ind_details)
        ind_row.setContentsMargins(0, 0, 0, 0)
        ind_row.setSpacing(8)

        self.cmb_format = QComboBox()
        self.cmb_format.addItems(["JPEG", "PNG", "TIFF 8-bit", "TIFF 16-bit"])
        self.cmb_quality = QComboBox()
        self.cmb_quality.addItem("Qualidade máxima (95%)", 95)
        self.cmb_quality.addItem("Alta qualidade (90%)", 90)
        self.cmb_quality.addItem("Equilibrada (85%)", 85)
        ind_row.addWidget(self.cmb_format, 1)
        ind_row.addWidget(self.cmb_quality, 1)
        opt1_l.addWidget(self.ind_details)

        lbl_ind_note = QLabel("Mantém nomes originais; conflitos são numerados automaticamente.")
        lbl_ind_note.setFont(Typography.meta(10))
        lbl_ind_note.setWordWrap(True)
        lbl_ind_note.setStyleSheet(f"color: {Colors.TEXT_MUTED}; background: transparent;")
        opt1_l.addWidget(lbl_ind_note)
        layout.addWidget(self.opt_individual)

        # Opção 2: Página diagramada
        self.opt_layout = _SelectableOptionCard(self.card)
        self.opt_layout._on_click = lambda: self._select_mode("layout")
        opt2_l = QVBoxLayout(self.opt_layout)
        opt2_l.setContentsMargins(14, 12, 14, 12)
        opt2_l.setSpacing(8)

        opt2_hdr = QHBoxLayout()
        lay_icon = QLabel()
        lay_icon.setFixedSize(18, 18)
        lay_icon.setPixmap(IconManager.render_svg_pixmap("layout-template", color=Colors.PRIMARY, size=16))
        lbl_opt2 = QLabel("Página diagramada")
        lbl_opt2.setFont(Typography.button(13))
        self.lay_check = QLabel()
        self.lay_check.setFixedSize(18, 18)
        opt2_hdr.addWidget(lay_icon)
        opt2_hdr.addWidget(lbl_opt2, 1)
        opt2_hdr.addWidget(self.lay_check)
        opt2_l.addLayout(opt2_hdr)

        lbl_lay_sub = QLabel("Acessa o editor de layout ou exporta usando um molde salvo.")
        lbl_lay_sub.setFont(Typography.meta(11))
        lbl_lay_sub.setWordWrap(True)
        lbl_lay_sub.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")
        opt2_l.addWidget(lbl_lay_sub)

        self.cmb_preset = QComboBox()
        self.cmb_preset.addItem("Abrir Editor de Layout...", "__open_editor__")
        try:
            for preset in LayoutManager().get_all_presets():
                self.cmb_preset.addItem(f"Molde: {preset.name}", preset.id)
        except Exception as exc:
            logger.debug("Could not load layout presets in ExportDialog: %s", exc)
        opt2_l.addWidget(self.cmb_preset)
        layout.addWidget(self.opt_layout)

        # Destino
        dest_col = QVBoxLayout()
        dest_col.setSpacing(4)
        lbl_dest = QLabel("Pasta de destino")
        lbl_dest.setObjectName("FieldLabel")

        dest_box = QFrame()
        dest_box.setObjectName("DestinationBox")
        d_row = QHBoxLayout(dest_box)
        d_row.setContentsMargins(12, 8, 8, 8)
        d_row.setSpacing(8)

        self.lbl_dest = QLabel(compact_path_label(self._output_dir))
        self.lbl_dest.setFont(Typography.body(12))
        self.lbl_dest.setTextFormat(Qt.TextFormat.PlainText)
        self.lbl_dest.setToolTip(self._output_dir)

        self.btn_change_dir = TextActionButton("Alterar")
        self.btn_change_dir.clicked.connect(self._choose_directory)

        d_row.addWidget(self.lbl_dest, 1)
        d_row.addWidget(self.btn_change_dir)
        dest_col.addWidget(lbl_dest)
        dest_col.addWidget(dest_box)
        layout.addLayout(dest_col)

        # Botão principal
        self.btn_start = PrimaryButton("Iniciar exportação", trailing_icon="arrow-right", height=42)
        self.btn_start.setEnabled(self._selected_count > 0 or self._mode == "layout")
        self.btn_start.clicked.connect(self._on_confirm)
        layout.addWidget(self.btn_start)

        backdrop.addWidget(self.card)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        eff = QGraphicsOpacityEffect(self.card)
        self.card.setGraphicsEffect(eff)
        self._anim = QPropertyAnimation(eff, b"opacity", self)
        self._anim.setDuration(150)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._restore_shadow)
        self._anim.start()

    def _restore_shadow(self) -> None:
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 12)
        shadow.setColor(QColor(17, 46, 37, 72))
        self.card.setGraphicsEffect(shadow)

    def paintEvent(self, event) -> None:
        from PySide6.QtGui import QPainter

        painter = QPainter(self)
        # Backdrop verde muito escuro ~48% opacidade
        painter.fillRect(self.rect(), QColor(17, 46, 37, 122))

    def mousePressEvent(self, event) -> None:
        if not self.card.geometry().contains(event.position().toPoint()):
            self.reject()
            return
        super().mousePressEvent(event)

    def _select_mode(self, mode: str) -> None:
        self._mode = mode
        is_ind = mode == "individual"
        self.opt_individual.set_selected(is_ind)
        self.opt_layout.set_selected(not is_ind)
        self.cmb_preset.setEnabled(not is_ind)
        self.cmb_format.setEnabled(is_ind)
        self.cmb_quality.setEnabled(is_ind)

        chk = IconManager.render_svg_pixmap("check", color=Colors.CONFIRM_GREEN, size=16)
        self.ind_check.setPixmap(chk if is_ind else IconManager.render_svg_pixmap("check", color="transparent", size=16))
        self.lay_check.setPixmap(chk if not is_ind else IconManager.render_svg_pixmap("check", color="transparent", size=16))

        if not is_ind and self.cmb_preset.currentData() == "__open_editor__":
            self.btn_start.setText("Abrir Diagramação")
            self.btn_start.setEnabled(True)
        else:
            self.btn_start.setText("Iniciar exportação")
            self.btn_start.setEnabled(self._selected_count > 0)

    def _choose_directory(self) -> None:
        start = self._output_dir if os.path.exists(self._output_dir) else str(Path.home())
        chosen = QFileDialog.getExistingDirectory(self, "Selecionar pasta de destino", start)
        if chosen:
            self._output_dir = chosen
            self._settings.setValue("enquadra/export_dir", chosen)
            self.lbl_dest.setText(compact_path_label(chosen))
            self.lbl_dest.setToolTip(chosen)

    def _on_confirm(self) -> None:
        self._settings.setValue("enquadra/export_dir", self._output_dir)
        self.accept()

    def result_config(self) -> dict:
        preset_data = self.cmb_preset.currentData()
        return {
            "mode": self._mode,
            "open_layout_editor": self._mode == "layout" and preset_data == "__open_editor__",
            "layout_preset_id": None if preset_data == "__open_editor__" else preset_data,
            "output_format": self.cmb_format.currentText(),
            "quality": int(self.cmb_quality.currentData() or 95),
            "output_dir": self._output_dir,
        }
