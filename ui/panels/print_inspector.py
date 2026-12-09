"""Painel lateral direito de propriedades e preparação para impressão."""
import logging

from PySide6.QtCore import (
    QObject,
    QRectF,
    QRunnable,
    QSettings,
    QSize,
    Qt,
    QThreadPool,
    Signal,
    Slot,
)
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config import constants
from core.catalog.catalog_manager import CatalogManager
from core.image_engine.render_pipeline import RenderPipeline
from core.image_quality.print_formats import parse_print_format, resolve_orientation_dims
from core.image_quality.quality_analyzer import QualityAnalyzer
from core.models.image_state import ImageState
from core.ui.icon_manager import IconManager
from ui.components.accordion import AccordionSection
from ui.components.buttons import PrimaryButton, SecondaryButton
from ui.components.icon_button import IconButton
from ui.components.quality_badge import QualityAnalysisCard
from ui.panels.edit_inspector import EditInspector
from ui.theme.colors import Colors
from ui.theme.typography import Typography

logger = logging.getLogger(__name__)


class _InspectorRenderSignals(QObject):
    finished = Signal(str, QImage)


class _InspectorRenderTask(QRunnable):
    def __init__(self, pipeline: RenderPipeline, image_id: str, include_crop: bool):
        super().__init__()
        self.pipeline = pipeline
        self.image_id = image_id
        self.include_crop = include_crop
        self.signals = _InspectorRenderSignals()

    @Slot()
    def run(self) -> None:
        try:
            qimg = self.pipeline.render_preview(
                self.image_id, include_crop=self.include_crop, max_size=QSize(480, 480)
            )
            if qimg and not qimg.isNull():
                self.signals.finished.emit(self.image_id, qimg)
        except Exception as exc:
            logger.debug("Inspector preview render failed for %s: %s", self.image_id, exc)


class _PrintSheetPreview(QWidget):
    """Prévia visual em #F3F5F3 mostrando folha branca centralizada na proporção real."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(184)
        self.setMaximumHeight(200)
        self._pixmap: QPixmap | None = None
        self._sheet_ratio: float = 15.0 / 21.0
        self._fit_mode: str = "smart"

    def set_preview(self, pixmap: QPixmap | None, sheet_ratio: float, fit_mode: str) -> None:
        self._pixmap = pixmap
        self._sheet_ratio = max(0.2, min(5.0, sheet_ratio))
        self._fit_mode = fit_mode
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        box = QRectF(self.rect())
        margin = 16.0
        avail_w = max(40.0, box.width() - 2 * margin)
        avail_h = max(40.0, box.height() - 2 * margin)

        if avail_w / avail_h > self._sheet_ratio:
            sheet_h = avail_h
            sheet_w = sheet_h * self._sheet_ratio
        else:
            sheet_w = avail_w
            sheet_h = sheet_w / self._sheet_ratio

        sx = (box.width() - sheet_w) / 2.0
        sy = (box.height() - sheet_h) / 2.0
        sheet_rect = QRectF(sx, sy, sheet_w, sheet_h)

        # Sombra suave da folha
        for step, alpha in ((4.0, 12), (2.0, 22)):
            sh_path = QPainterPath()
            sh_path.addRoundedRect(sheet_rect.adjusted(-1, 1, step, step + 1), 6.0, 6.0)
            painter.fillPath(sh_path, QColor(17, 46, 37, alpha))

        # Folha branca
        sheet_path = QPainterPath()
        sheet_path.addRoundedRect(sheet_rect, 4.0, 4.0)
        painter.fillPath(sheet_path, QColor("#FFFFFF"))

        if self._pixmap and not self._pixmap.isNull():
            painter.save()
            # Conter exibe margem branca discreta; Preencher/Recorte inteligente ocupa toda a folha
            contain = "conter" in self._fit_mode.lower() or "contain" in self._fit_mode.lower()
            inner = sheet_rect.adjusted(6, 6, -6, -6) if contain else sheet_rect.adjusted(3, 3, -3, -3)
            inner_clip = QPainterPath()
            inner_clip.addRoundedRect(inner, 2.0, 2.0)
            painter.setClipPath(inner_clip)

            pw, ph = self._pixmap.width(), self._pixmap.height()
            if pw > 0 and ph > 0:
                if contain:
                    scale = min(inner.width() / pw, inner.height() / ph)
                else:
                    scale = max(inner.width() / pw, inner.height() / ph)
                dw, dh = pw * scale, ph * scale
                dx = inner.left() + (inner.width() - dw) / 2.0
                dy = inner.top() + (inner.height() - dh) / 2.0
                painter.drawPixmap(QRectF(dx, dy, dw, dh), self._pixmap, QRectF(0, 0, pw, ph))
            painter.restore()
        else:
            painter.setFont(Typography.meta(10))
            painter.setPen(QColor(Colors.TEXT_MUTED))
            painter.drawText(sheet_rect, Qt.AlignmentFlag.AlignCenter, "Prévia")


class PrintInspector(QFrame):
    """
    Painel direito (282 px, mín. 268 px, ocultável) para configuração de impressão,
    análise de qualidade, ajustes da imagem e recorte inteligente.
    """

    close_requested = Signal()
    print_settings_changed = Signal(str, int, str)   # format_str, dpi, orientation
    fit_mode_changed = Signal(str)
    adjustments_changed = Signal(str)
    reframe_batch_requested = Signal()
    continue_to_export_clicked = Signal()
    show_crop_overlay_changed = Signal(bool)
    reset_triggered = Signal(str)

    DEFAULT_FORMATS = [
        "10 × 15 cm",
        "13 × 18 cm",
        "15 × 21 cm",
        "20 × 30 cm",
        "3 × 4 cm",
        "5 × 7 cm",
        "A4",
        "A3",
        "A3+",
    ]

    def __init__(
        self,
        catalog_manager: CatalogManager | None = None,
        render_pipeline: RenderPipeline | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("PrintInspector")
        self.setMinimumWidth(268)
        self.setMaximumWidth(320)
        self.resize(284, 700)

        self.catalog_manager = catalog_manager
        self.render_pipeline = render_pipeline
        self.current_image_id: str | None = None
        self.current_state: ImageState | None = None
        self._current_pixmap: QPixmap | None = None
        self._pool = QThreadPool.globalInstance()
        self._qsettings = QSettings(constants.ORGANIZATION_NAME, constants.APP_NAME)

        self.edit_inspector = EditInspector(catalog_manager, self)
        self._setup_ui()
        self._connect_signals()
        self._restore_saved_settings()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Cabeçalho alinhado em 67 px
        header = QFrame()
        header.setObjectName("InspectorHeader")
        header.setFixedHeight(67)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(18, 0, 14, 0)
        h_layout.setSpacing(8)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(1)
        eyebrow = QLabel("PREPARAÇÃO")
        eyebrow.setObjectName("EyebrowLabel")
        lbl_title = QLabel("Impressão")
        lbl_title.setObjectName("PanelTitle")
        lbl_title.setFont(Typography.panel_title(16))
        title_col.addWidget(eyebrow)
        title_col.addWidget(lbl_title)

        self.btn_close = IconButton(
            "x",
            tooltip="Ocultar painel de impressão",
            icon_size=16,
            button_size=32,
            color=Colors.TEXT_SECONDARY,
            hover_color=Colors.TEXT_PRIMARY,
        )
        self.btn_close.clicked.connect(self.close_requested)

        h_layout.addLayout(title_col, 1)
        h_layout.addWidget(self.btn_close)
        root.addWidget(header)

        # Conteúdo com rolagem própria
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(16, 14, 16, 14)
        body_layout.setSpacing(14)

        # 1. Prévia na folha branca
        preview_box = QFrame()
        preview_box.setObjectName("PrintPreviewBox")
        pb_layout = QVBoxLayout(preview_box)
        pb_layout.setContentsMargins(8, 8, 8, 10)
        pb_layout.setSpacing(4)

        self.sheet_preview = _PrintSheetPreview(preview_box)
        self.lbl_preview_caption = QLabel("Prévia em proporção real")
        self.lbl_preview_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview_caption.setFont(Typography.meta(10))
        self.lbl_preview_caption.setStyleSheet(f"color: {Colors.TEXT_MUTED}; background: transparent;")

        pb_layout.addWidget(self.sheet_preview)
        pb_layout.addWidget(self.lbl_preview_caption)
        body_layout.addWidget(preview_box)

        # 2. Controles de impressão (Tamanho + Orientação + DPI + Ajuste)
        controls_col = QVBoxLayout()
        controls_col.setContentsMargins(0, 0, 0, 0)
        controls_col.setSpacing(8)

        lbl_size = QLabel("Tamanho da impressão")
        lbl_size.setObjectName("FieldLabel")
        controls_col.addWidget(lbl_size)

        size_row = QHBoxLayout()
        size_row.setSpacing(8)
        self.cmb_paper = QComboBox()
        custom_saved = self._qsettings.value("custom_paper_sizes", [])
        items = list(self.DEFAULT_FORMATS)
        if isinstance(custom_saved, list):
            for s in custom_saved:
                if s not in items:
                    items.append(s)
        items.append("Medida personalizada...")
        self.cmb_paper.addItems(items)
        self.cmb_paper.setCurrentText("15 × 21 cm")

        self.cmb_orientation = QComboBox()
        self.cmb_orientation.addItems(["Auto", "Retrato", "Paisagem"])
        self.cmb_orientation.setFixedWidth(96)

        size_row.addWidget(self.cmb_paper, 1)
        size_row.addWidget(self.cmb_orientation)
        controls_col.addLayout(size_row)

        # Medida personalizada inline
        self.custom_widget = QWidget()
        c_row = QHBoxLayout(self.custom_widget)
        c_row.setContentsMargins(0, 0, 0, 0)
        c_row.setSpacing(6)
        self.spin_custom_w = QDoubleSpinBox()
        self.spin_custom_w.setRange(1.0, 200.0)
        self.spin_custom_w.setValue(15.0)
        self.spin_custom_w.setSuffix(" cm")
        self.spin_custom_h = QDoubleSpinBox()
        self.spin_custom_h.setRange(1.0, 200.0)
        self.spin_custom_h.setValue(21.0)
        self.spin_custom_h.setSuffix(" cm")
        self.btn_save_custom = SecondaryButton("Salvar", height=30)
        self.btn_save_custom.clicked.connect(self._save_custom_size)
        c_row.addWidget(self.spin_custom_w, 1)
        c_row.addWidget(QLabel("×"))
        c_row.addWidget(self.spin_custom_h, 1)
        c_row.addWidget(self.btn_save_custom)
        self.custom_widget.setVisible(False)
        controls_col.addWidget(self.custom_widget)

        # Campos lado a lado: Resolução (DPI) e Ajuste
        dual_row = QHBoxLayout()
        dual_row.setSpacing(8)

        col_dpi = QVBoxLayout()
        col_dpi.setSpacing(4)
        lbl_dpi = QLabel("Resolução")
        lbl_dpi.setObjectName("FieldLabel")
        self.spin_dpi = QSpinBox()
        self.spin_dpi.setRange(72, 1200)
        self.spin_dpi.setValue(300)
        self.spin_dpi.setSuffix(" DPI")
        col_dpi.addWidget(lbl_dpi)
        col_dpi.addWidget(self.spin_dpi)

        col_fit = QVBoxLayout()
        col_fit.setSpacing(4)
        lbl_fit = QLabel("Ajuste")
        lbl_fit.setObjectName("FieldLabel")
        self.cmb_fit = QComboBox()
        self.cmb_fit.addItem("Recorte inteligente", "smart")
        self.cmb_fit.addItem("Preencher", "fill")
        self.cmb_fit.addItem("Conter", "contain")
        self.cmb_fit.addItem("Recorte central", "center")
        self.cmb_fit.addItem("Sem redimensionamento", "none")
        col_fit.addWidget(lbl_fit)
        col_fit.addWidget(self.cmb_fit)

        dual_row.addLayout(col_dpi, 1)
        dual_row.addLayout(col_fit, 1)
        controls_col.addLayout(dual_row)
        body_layout.addLayout(controls_col)

        # 3. Card de análise de qualidade
        self.quality_card = QualityAnalysisCard(self)
        body_layout.addWidget(self.quality_card)

        # 4. Acordeões
        self.acc_adjustments = AccordionSection("Ajustes da imagem", expanded=False, parent=self)
        self.acc_adjustments.set_content_widget(self.edit_inspector.adjust_widget)

        self.acc_smart_crop = AccordionSection("Recorte inteligente", expanded=False, parent=self)
        self.acc_smart_crop.set_content_widget(self.edit_inspector.smart_widget)

        body_layout.addWidget(self.acc_adjustments)
        body_layout.addWidget(self.acc_smart_crop)
        body_layout.addStretch(1)

        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        # 5. Rodapé fixo inferior (Seção 17)
        footer = QFrame()
        footer.setObjectName("InspectorFooter")
        f_layout = QVBoxLayout(footer)
        f_layout.setContentsMargins(16, 12, 16, 16)
        f_layout.setSpacing(10)

        hint_row = QHBoxLayout()
        hint_row.setContentsMargins(0, 0, 0, 0)
        hint_row.setSpacing(6)
        info_ico = QLabel()
        info_ico.setFixedSize(14, 14)
        info_ico.setPixmap(IconManager.render_svg_pixmap("info", color=Colors.TEXT_MUTED, size=13))
        hint_lbl = QLabel("As alterações não modificam o arquivo original.")
        hint_lbl.setObjectName("SafetyHint")
        hint_lbl.setWordWrap(True)
        hint_row.addWidget(info_ico, 0, Qt.AlignmentFlag.AlignTop)
        hint_row.addWidget(hint_lbl, 1)

        self.btn_continue = PrimaryButton(
            "Continuar para exportação", trailing_icon="arrow-right", height=40
        )
        self.btn_continue.clicked.connect(self.continue_to_export_clicked)

        f_layout.addLayout(hint_row)
        f_layout.addWidget(self.btn_continue)
        root.addWidget(footer)

    def _connect_signals(self) -> None:
        self.cmb_paper.currentTextChanged.connect(self._on_paper_changed)
        self.cmb_orientation.currentTextChanged.connect(self._emit_print_changed)
        self.spin_dpi.valueChanged.connect(self._emit_print_changed)
        self.spin_custom_w.valueChanged.connect(self._emit_print_changed)
        self.spin_custom_h.valueChanged.connect(self._emit_print_changed)
        self.cmb_fit.currentIndexChanged.connect(self._on_fit_changed)

        self.edit_inspector.state_changed.connect(self._on_edit_state_changed)
        self.edit_inspector.reframe_batch_requested.connect(self.reframe_batch_requested)
        self.edit_inspector.show_crop_overlay_changed.connect(self.show_crop_overlay_changed)
        self.edit_inspector.reset_triggered.connect(self.reset_triggered)

    def _restore_saved_settings(self) -> None:
        saved_fmt = self._qsettings.value("enquadra/print_format", "15 × 21 cm")
        saved_dpi = int(self._qsettings.value("enquadra/dpi", 300))
        saved_ori = self._qsettings.value("enquadra/orientation", "Auto")
        saved_fit = self._qsettings.value("enquadra/fit_mode", "smart")

        if isinstance(saved_fmt, str) and self.cmb_paper.findText(saved_fmt) >= 0:
            self.cmb_paper.setCurrentText(saved_fmt)
        self.spin_dpi.setValue(max(72, min(1200, saved_dpi)))
        if isinstance(saved_ori, str) and self.cmb_orientation.findText(saved_ori) >= 0:
            self.cmb_orientation.setCurrentText(saved_ori)
        fit_idx = self.cmb_fit.findData(saved_fit)
        if fit_idx >= 0:
            self.cmb_fit.setCurrentIndex(fit_idx)

    def set_catalog_manager(self, catalog_manager: CatalogManager | None) -> None:
        self.catalog_manager = catalog_manager
        self.edit_inspector.catalog_manager = catalog_manager
        if catalog_manager is not None:
            catalog_manager.items_updated.connect(self._on_items_updated)
        self.set_selected_image(None)

    def current_format_str(self) -> str:
        txt = self.cmb_paper.currentText()
        if "personalizada" in txt.lower():
            return f"{self.spin_custom_w.value():g} × {self.spin_custom_h.value():g} cm"
        return txt

    def current_dpi(self) -> int:
        return int(self.spin_dpi.value())

    def current_orientation(self) -> str:
        return self.cmb_orientation.currentText()

    def current_fit_mode(self) -> str:
        return str(self.cmb_fit.currentData() or "smart")

    def smart_options(self) -> dict:
        return {
            "detect_faces": self.edit_inspector.chk_detect_faces.isChecked(),
            "detect_salient": self.edit_inspector.chk_detect_salient.isChecked(),
            "protect_faces": self.edit_inspector.chk_protect_faces.isChecked(),
            "auto_center": self.edit_inspector.chk_auto_center.isChecked(),
            "show_framing": self.edit_inspector.chk_show_framing.isChecked(),
        }

    def expand_adjustments(self, expanded: bool = True) -> None:
        self.acc_adjustments.set_expanded(expanded, animate=True)

    def _on_paper_changed(self, text: str) -> None:
        is_custom = "personalizada" in text.lower()
        self.custom_widget.setVisible(is_custom)
        self._emit_print_changed()

    def _on_fit_changed(self) -> None:
        fit = self.current_fit_mode()
        self._qsettings.setValue("enquadra/fit_mode", fit)
        self.fit_mode_changed.emit(fit)
        self._refresh_sheet_preview_metrics()
        if self.current_image_id:
            self._trigger_preview_render(self.current_image_id)

    def _emit_print_changed(self, *_args) -> None:
        fmt = self.current_format_str()
        dpi = self.current_dpi()
        ori = self.current_orientation()
        self._qsettings.setValue("enquadra/print_format", self.cmb_paper.currentText())
        self._qsettings.setValue("enquadra/dpi", dpi)
        self._qsettings.setValue("enquadra/orientation", ori)
        self._refresh_quality_and_sheet()
        self.print_settings_changed.emit(fmt, dpi, ori)

    def _save_custom_size(self) -> None:
        w = self.spin_custom_w.value()
        h = self.spin_custom_h.value()
        label = f"{w:g} × {h:g} cm"
        idx = self.cmb_paper.findText(label)
        if idx >= 0:
            self.cmb_paper.setCurrentIndex(idx)
            return
        insert_at = max(0, self.cmb_paper.count() - 1)
        self.cmb_paper.insertItem(insert_at, label)
        self.cmb_paper.setCurrentIndex(insert_at)

        saved = self._qsettings.value("custom_paper_sizes", [])
        if not isinstance(saved, list):
            saved = []
        if label not in saved:
            saved.append(label)
            self._qsettings.setValue("custom_paper_sizes", saved)

    @Slot(list)
    def _on_items_updated(self, item_ids: list[str]) -> None:
        if self.current_image_id and self.current_image_id in item_ids:
            self._refresh_quality_and_sheet()

    def _on_edit_state_changed(self, image_id: str) -> None:
        if image_id == self.current_image_id:
            self._refresh_quality_and_sheet()
            self._trigger_preview_render(image_id)
        self.adjustments_changed.emit(image_id)

    @Slot(str)
    def set_selected_image(self, image_id: str | None) -> None:
        self.current_image_id = image_id or None
        self.edit_inspector.set_selected_image(self.current_image_id)
        if not self.current_image_id:
            self._current_pixmap = None
            self.quality_card.clear_state()
            self._refresh_sheet_preview_metrics()
            return

        self._refresh_quality_and_sheet()
        self._trigger_preview_render(self.current_image_id)

    def _trigger_preview_render(self, image_id: str) -> None:
        if not self.render_pipeline or not self.catalog_manager:
            return
        include_crop = self.current_fit_mode() not in ("contain", "none")
        task = _InspectorRenderTask(self.render_pipeline, image_id, include_crop=include_crop)
        task.signals.finished.connect(self._on_inspector_render_finished)
        self._pool.start(task)

    @Slot(str, QImage)
    def _on_inspector_render_finished(self, image_id: str, qimg: QImage) -> None:
        if image_id != self.current_image_id or qimg.isNull():
            return
        self._current_pixmap = QPixmap.fromImage(qimg)
        self._refresh_sheet_preview_metrics()

    def _refresh_sheet_preview_metrics(self) -> None:
        dims = parse_print_format(self.current_format_str()) or (15.0, 21.0)
        img_w, img_h = (3, 4)
        if self._current_pixmap and not self._current_pixmap.isNull():
            img_w, img_h = self._current_pixmap.width(), self._current_pixmap.height()
        elif self.current_image_id and self.catalog_manager:
            data = self.catalog_manager.get_image_data_by_id(self.current_image_id)
            if data and data.get("width") and data.get("height"):
                img_w, img_h = data["width"], data["height"]

        ew, eh = resolve_orientation_dims(dims[0], dims[1], img_w, img_h, self.current_orientation())
        sheet_ratio = (ew / eh) if eh > 0 else 0.714
        self.sheet_preview.set_preview(self._current_pixmap, sheet_ratio, self.current_fit_mode())

    def _refresh_quality_and_sheet(self) -> None:
        self._refresh_sheet_preview_metrics()
        if not self.current_image_id or not self.catalog_manager:
            return
        data = self.catalog_manager.get_image_data_by_id(self.current_image_id)
        if not data:
            return
        dims = parse_print_format(self.current_format_str())
        if not dims:
            return
        state = ImageState.from_json(data.get("metadata_json"))
        cw = state.crop.width if (state.crop and self.current_fit_mode() not in ("contain", "none")) else None
        ch = state.crop.height if (state.crop and self.current_fit_mode() not in ("contain", "none")) else None
        res, eff_w, eff_h, eff_dpi = QualityAnalyzer.analyze_effective(
            data.get("width") or 0,
            data.get("height") or 0,
            dims[0],
            dims[1],
            self.current_dpi(),
            orientation=self.current_orientation(),
            rotation_degrees=state.rotation,
            crop_width_frac=cw,
            crop_height_frac=ch,
        )
        self.quality_card.update_analysis(res, eff_w, eff_h, eff_dpi)

    def load_presets(self) -> None:
        """Compatibilidade com LayoutEditorWindow ao salvar novos moldes."""
        pass
