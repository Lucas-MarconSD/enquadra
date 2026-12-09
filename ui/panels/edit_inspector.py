"""Controles não destrutivos de edição de imagem e recorte inteligente."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from core.catalog.catalog_manager import CatalogManager
from core.models.image_state import ImageState
from ui.components.buttons import SecondaryButton
from ui.theme.colors import Colors
from ui.theme.typography import Typography

SLIDER_SCALE = 100.0


class EditInspector(QWidget):
    """
    Gerencia os controles dos dois acordeões do inspetor:
    - Ajustes da imagem (brilho, contraste, saturação, rotação, espelhamento, redefinir)
    - Recorte inteligente (rostos, saliência, proteção, centralizar, reenquadrar lote)
    """

    state_changed = Signal(str)  # image_id
    reframe_batch_requested = Signal()
    show_crop_overlay_changed = Signal(bool)
    reset_triggered = Signal(str)

    def __init__(self, catalog_manager: CatalogManager | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.catalog_manager = catalog_manager
        self.current_image_id: str | None = None
        self.current_state: ImageState | None = None

        self.adjust_widget = self._build_adjust_panel()
        self.smart_widget = self._build_smart_panel()

    def _build_adjust_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.sl_brightness, self.val_brightness, row_b = self._make_slider_row("Brilho")
        self.sl_contrast, self.val_contrast, row_c = self._make_slider_row("Contraste")
        self.sl_saturation, self.val_saturation, row_s = self._make_slider_row("Saturação")

        layout.addWidget(row_b)
        layout.addWidget(row_c)
        layout.addWidget(row_s)

        # Rotação & Espelhamento
        row_tf = QHBoxLayout()
        row_tf.setSpacing(6)
        self.btn_rot_left = SecondaryButton("↺ 90°", height=32)
        self.btn_rot_left.setToolTip("Girar 90° à esquerda (não destrutivo)")
        self.btn_rot_left.clicked.connect(lambda: self._rotate_by(-90.0))

        self.btn_rot_right = SecondaryButton("↻ 90°", height=32)
        self.btn_rot_right.setToolTip("Girar 90° à direita (não destrutivo)")
        self.btn_rot_right.clicked.connect(lambda: self._rotate_by(90.0))

        self.btn_flip_h = SecondaryButton("Espelhar", icon_name="flip-horizontal", height=32)
        self.btn_flip_h.setToolTip("Espelhar horizontalmente")
        self.btn_flip_h.clicked.connect(self._toggle_flip_h)

        row_tf.addWidget(self.btn_rot_left, 1)
        row_tf.addWidget(self.btn_rot_right, 1)
        row_tf.addWidget(self.btn_flip_h, 1)
        layout.addLayout(row_tf)

        self.btn_reset_adjust = SecondaryButton("Redefinir ajustes", icon_name="refresh-cw", height=32)
        self.btn_reset_adjust.clicked.connect(self._reset_adjustments)
        layout.addWidget(self.btn_reset_adjust)

        self.sl_brightness.valueChanged.connect(self._on_tone_changed)
        self.sl_contrast.valueChanged.connect(self._on_tone_changed)
        self.sl_saturation.valueChanged.connect(self._on_tone_changed)

        panel.setEnabled(False)
        return panel

    def _build_smart_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)

        self.chk_detect_faces = QCheckBox("Detectar rostos")
        self.chk_detect_faces.setChecked(True)
        self.chk_detect_salient = QCheckBox("Detectar área saliente")
        self.chk_detect_salient.setChecked(True)
        self.chk_protect_faces = QCheckBox("Proteger rostos e cabeça")
        self.chk_protect_faces.setChecked(True)
        self.chk_auto_center = QCheckBox("Centralizar automaticamente")
        self.chk_auto_center.setChecked(False)
        self.chk_show_framing = QCheckBox("Mostrar enquadramento sugerido")
        self.chk_show_framing.setChecked(True)
        self.chk_show_framing.toggled.connect(self.show_crop_overlay_changed)

        for chk in (
            self.chk_detect_faces,
            self.chk_detect_salient,
            self.chk_protect_faces,
            self.chk_auto_center,
            self.chk_show_framing,
        ):
            layout.addWidget(chk)

        self.btn_reframe_batch = SecondaryButton(
            "Reenquadrar selecionadas", icon_name="sparkles", height=34
        )
        self.btn_reframe_batch.clicked.connect(self.reframe_batch_requested)
        layout.addSpacing(4)
        layout.addWidget(self.btn_reframe_batch)
        return panel

    @staticmethod
    def _make_slider_row(title: str) -> tuple[QSlider, QLabel, QWidget]:
        wrap = QWidget()
        col = QVBoxLayout(wrap)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(3)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel(title)
        lbl.setFont(Typography.meta(11))
        lbl.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; background: transparent;")
        val = QLabel("0")
        val.setFont(Typography.meta(11))
        val.setStyleSheet(f"color: {Colors.TEXT_PRIMARY}; font-weight: 600; background: transparent;")
        top.addWidget(lbl)
        top.addStretch(1)
        top.addWidget(val)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(-100, 100)
        slider.setValue(0)
        col.addLayout(top)
        col.addWidget(slider)
        return slider, val, wrap

    def set_selected_image(self, image_id: str | None) -> None:
        self.current_image_id = image_id or None
        if not self.current_image_id or not self.catalog_manager:
            self.current_state = None
            self.adjust_widget.setEnabled(False)
            return

        data = self.catalog_manager.get_image_data_by_id(self.current_image_id)
        if not data:
            self.current_state = None
            self.adjust_widget.setEnabled(False)
            return

        self.current_state = ImageState.from_json(data.get("metadata_json"))
        self.adjust_widget.setEnabled(True)
        self._sync_controls_from_state()

    def _sync_controls_from_state(self) -> None:
        if not self.current_state:
            return
        for sl in (self.sl_brightness, self.sl_contrast, self.sl_saturation):
            sl.blockSignals(True)
        b = int(round(self.current_state.tone.brightness * SLIDER_SCALE))
        c = int(round(self.current_state.tone.contrast * SLIDER_SCALE))
        s = int(round(self.current_state.tone.saturation * SLIDER_SCALE))
        self.sl_brightness.setValue(b)
        self.sl_contrast.setValue(c)
        self.sl_saturation.setValue(s)
        self.val_brightness.setText(str(b))
        self.val_contrast.setText(str(c))
        self.val_saturation.setText(str(s))
        for sl in (self.sl_brightness, self.sl_contrast, self.sl_saturation):
            sl.blockSignals(False)

    def _persist_and_notify(self) -> None:
        if not self.current_image_id or not self.current_state or not self.catalog_manager:
            return
        self.catalog_manager._repository.update_field(
            self.current_image_id, "metadata_json", self.current_state.to_json()
        )
        self.catalog_manager.items_updated.emit([self.current_image_id])
        self.state_changed.emit(self.current_image_id)

    def _on_tone_changed(self) -> None:
        if not self.current_state:
            return
        b = self.sl_brightness.value()
        c = self.sl_contrast.value()
        s = self.sl_saturation.value()
        self.val_brightness.setText(str(b))
        self.val_contrast.setText(str(c))
        self.val_saturation.setText(str(s))
        self.current_state.tone.brightness = b / SLIDER_SCALE
        self.current_state.tone.contrast = c / SLIDER_SCALE
        self.current_state.tone.saturation = s / SLIDER_SCALE
        self._persist_and_notify()

    def _rotate_by(self, delta_deg: float) -> None:
        if not self.current_state:
            return
        self.current_state.rotation = (self.current_state.rotation + delta_deg) % 360.0
        self._persist_and_notify()

    def _toggle_flip_h(self) -> None:
        if not self.current_state:
            return
        self.current_state.flip_horizontal = not self.current_state.flip_horizontal
        self._persist_and_notify()

    def _reset_adjustments(self) -> None:
        if not self.current_state or not self.current_image_id:
            return
        self.current_state.tone.brightness = 0.0
        self.current_state.tone.contrast = 0.0
        self.current_state.tone.saturation = 0.0
        self.current_state.rotation = 0.0
        self.current_state.flip_horizontal = False
        self.current_state.flip_vertical = False
        self._sync_controls_from_state()
        self._persist_and_notify()
        self.reset_triggered.emit(self.current_image_id)
