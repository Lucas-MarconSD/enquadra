"""
Export Worker
=============

A QRunnable/QThread that processes and exports a batch of selected images,
preserving intelligent/manual framing, physical cm/DPI dimensions and color profiles.
"""
import logging
import os
import time
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QObject, Signal, Slot

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.cache_manager import CacheManager
from core.image_engine.image_processor import ImageProcessor
from core.image_engine.vision.composition_analyzer import CompositionAnalyzer, VISION_VERSION
from core.image_engine.vision.face_detector import FaceDetector
from core.image_engine.vision.subject_detector import SubjectDetector
from core.image_quality.print_formats import target_pixels_for_print
from core.layout_engine.layout_manager import LayoutManager
from core.layout_engine.page_composer import PageComposer
from core.layout_engine.page_layout import PageLayout, PlacedPhoto
from core.layout_engine.placement import PlacementCalculator
from core.models.image_state import CropState, ImageState
from utils.path_safety import is_within, safe_filename, unique_path

logger = logging.getLogger(__name__)


class ExportWorkerSignals(QObject):
    """Signals for the export worker."""

    progress = Signal(int, int, str)  # current, total, time_remaining
    current_file = Signal(str)        # filename currently being exported
    item_processed = Signal(str, bool)  # item_id, success
    finished = Signal(int, int)  # success_count, error_count


class ExportWorker(QObject):
    """
    Worker that runs in the background to smart-frame, resize and export images.
    """

    def __init__(
        self,
        catalog_manager: CatalogManager,
        selected_ids: list[str],
        output_dir: str,
        output_format: str,
        quality: int,
        target_ratio: float | None,
        name_pattern: str,
        layout_preset_id: str | None = None,
        project_name: str | None = None,
        width_cm: float | None = None,
        height_cm: float | None = None,
        dpi: int = 300,
        orientation: str = "Auto",
        embed_icc: bool = True,
        cache_manager: CacheManager | None = None,
        format_key: str = "",
        fit_mode: str = "smart",
    ):
        super().__init__()
        self.catalog_manager = catalog_manager
        self.selected_ids = selected_ids
        self.output_dir = output_dir
        self.output_format = output_format.lower()  # e.g. 'jpeg', 'png', 'tiff 8-bit'
        self.quality = max(1, min(100, int(quality)))
        self.target_ratio = target_ratio
        self.name_pattern = name_pattern
        self.layout_preset_id = layout_preset_id
        self.project_name = project_name or "PhotoBatch"
        self.width_cm = width_cm
        self.height_cm = height_cm
        self.dpi = max(36, min(1200, int(dpi)))
        self.orientation = orientation or "Auto"
        self.embed_icc = embed_icc
        self.cache_manager = cache_manager
        self.fit_mode = fit_mode or "smart"
        self.format_key = format_key or (
            f"{width_cm:g}x{height_cm:g} cm|{self.orientation}" if (width_cm and height_cm) else ""
        )

        self.signals = ExportWorkerSignals()
        from core.image_engine.plugin_manager import PluginManager

        self.plugin_manager = PluginManager()
        self.processor = ImageProcessor()
        self._face_detector: FaceDetector | None = None
        self._subject_detector: SubjectDetector | None = None
        self._composition_analyzer = CompositionAnalyzer()

        self.is_cancelled = False

    def cancel(self):
        """Signals the worker to stop processing."""
        self.is_cancelled = True

    def _get_vision_detectors(self) -> tuple[FaceDetector, SubjectDetector]:
        if self._face_detector is None:
            self._face_detector = FaceDetector()
        if self._subject_detector is None:
            self._subject_detector = SubjectDetector()
        return self._face_detector, self._subject_detector

    @Slot()
    def run(self):
        logger.info(f"Starting ExportWorker for {len(self.selected_ids)} items.")

        try:
            os.makedirs(self.output_dir, exist_ok=True)
        except Exception as e:
            logger.error(f"Failed to create output directory {self.output_dir}: {e}")
            self.signals.finished.emit(0, len(self.selected_ids))
            return

        pil_format = "JPEG"
        if "png" in self.output_format:
            pil_format = "PNG"
        elif "tiff" in self.output_format:
            pil_format = "TIFF"

        try:
            if self.layout_preset_id:
                self._run_layout_mode(pil_format)
            else:
                self._run_individual_mode(pil_format)
        finally:
            if self._face_detector is not None:
                self._face_detector.close()
                self._face_detector = None

    def _build_individual_filename(self, input_path: str, index: int, pil_format: str) -> str:
        original_name = Path(input_path).stem
        fallback_name = original_name or f"sem_titulo_{index + 1:03d}"
        pattern = (self.name_pattern or "").strip()
        if not pattern:
            out_name = fallback_name
        else:
            out_name = pattern.replace("{nome_original}", original_name)
            if "{nome_original}" not in pattern:
                out_name = f"{out_name}_{index + 1:03d}"

        out_name = safe_filename(out_name, fallback=fallback_name)
        ext = ".jpg" if pil_format == "JPEG" else f".{pil_format.lower()}"
        if not out_name.lower().endswith(ext):
            out_name += ext
        return out_name

    def _run_individual_mode(self, pil_format: str):
        success_count = 0
        error_count = 0
        total = len(self.selected_ids)
        start_time = time.time()

        for i, item_id in enumerate(self.selected_ids):
            if self.is_cancelled:
                logger.info("ExportWorker cancelled.")
                break

            try:
                processed_image, input_path, icc_bytes = self._process_single_image(
                    item_id, resize_to_print=True
                )
                out_name = self._build_individual_filename(input_path, i, pil_format)
                out_path = self._resolve_output_path(out_name, source_path=input_path)

                processed_image = self._prepare_for_format(processed_image, pil_format)
                save_kwargs: dict = {"dpi": (self.dpi, self.dpi)}
                if pil_format == "JPEG":
                    save_kwargs["quality"] = self.quality
                    save_kwargs["optimize"] = True
                    if self.quality >= 90:
                        save_kwargs["subsampling"] = 0
                elif pil_format == "PNG":
                    save_kwargs["optimize"] = True

                if self.embed_icc and icc_bytes:
                    save_kwargs["icc_profile"] = icc_bytes

                processed_image.save(out_path, format=pil_format, **save_kwargs)

                success_count += 1
                self.signals.item_processed.emit(item_id, True)
            except Exception as e:
                logger.error(f"Error exporting {item_id}: {e}", exc_info=True)
                error_count += 1
                self.signals.item_processed.emit(item_id, False)

            finally:
                self._update_progress(i, total, start_time)

        logger.info(f"ExportWorker finished. Success: {success_count}, Errors: {error_count}")
        self.signals.finished.emit(success_count, error_count)

    def _run_layout_mode(self, pil_format: str):
        layout_manager = LayoutManager()
        preset = layout_manager.get_preset_by_id(self.layout_preset_id)
        if not preset:
            logger.error(f"Preset {self.layout_preset_id} not found.")
            self.signals.finished.emit(0, len(self.selected_ids))
            return

        success_count = 0
        error_count = 0
        total = len(self.selected_ids)
        start_time = time.time()

        placements = PlacementCalculator.calculate_placements(preset)
        photos_per_page = len(placements) if placements else preset.photo.photos_per_page

        page_number = 1
        current_page = PageLayout(
            page_number=page_number,
            preset_id=preset.id,
            dpi=preset.page.dpi,
            width_px=preset.page.width_px(),
            height_px=preset.page.height_px(),
        )

        for i, item_id in enumerate(self.selected_ids):
            if self.is_cancelled:
                break

            try:
                placement_idx = len(current_page.placed_photos)
                if placement_idx < len(placements):
                    p = placements[placement_idx]
                    photo_w = p.width_px(preset.page.dpi)
                    photo_h = p.height_px(preset.page.dpi)
                    slot_ratio = (p.width_cm / p.height_cm) if p.height_cm > 0 else self.target_ratio
                    slot_fmt_key = f"{p.width_cm:g}x{p.height_cm:g} cm|Auto"
                else:
                    photo_w = preset.photo.width_px(preset.page.dpi)
                    photo_h = preset.photo.height_px(preset.page.dpi)
                    slot_ratio = (
                        preset.photo.width_cm / preset.photo.height_cm
                        if preset.photo.height_cm > 0
                        else self.target_ratio
                    )
                    slot_fmt_key = f"{preset.photo.width_cm:g}x{preset.photo.height_cm:g} cm|Auto"

                processed_image, input_path, _ = self._process_single_image(
                    item_id,
                    resize_to_print=False,
                    ratio_override=slot_ratio,
                    orientation_override="Auto",
                    format_key_override=slot_fmt_key,
                )

                placed_photo = PlacedPhoto(
                    image=processed_image,
                    original_path=input_path,
                    original_name=Path(input_path).name,
                    item_id=item_id,
                    index=i,
                    x_px=0,
                    y_px=0,
                    width_px=photo_w,
                    height_px=photo_h,
                )
                current_page.add_photo(placed_photo)

                if current_page.is_full(photos_per_page):
                    self._compose_and_save_page(current_page, preset, pil_format, placements)
                    page_number += 1
                    current_page = PageLayout(
                        page_number=page_number,
                        preset_id=preset.id,
                        dpi=preset.page.dpi,
                        width_px=preset.page.width_px(),
                        height_px=preset.page.height_px(),
                    )

                success_count += 1
                self.signals.item_processed.emit(item_id, True)
            except Exception as e:
                logger.error(f"Error exporting {item_id}: {e}", exc_info=True)
                error_count += 1
                self.signals.item_processed.emit(item_id, False)

            finally:
                self._update_progress(i, total, start_time)

        if len(current_page.placed_photos) > 0 and not self.is_cancelled:
            try:
                self._compose_and_save_page(current_page, preset, pil_format, placements)
            except Exception as e:
                logger.error(f"Error saving final page: {e}", exc_info=True)

        logger.info(f"ExportWorker finished. Success: {success_count}, Errors: {error_count}")
        self.signals.finished.emit(success_count, error_count)

    def _compose_and_save_page(self, page: PageLayout, preset, pil_format: str, placements=None):
        if placements is None:
            placements = PlacementCalculator.calculate_placements(preset)

        for idx, photo in enumerate(page.placed_photos):
            if idx < len(placements):
                p = placements[idx]
                photo.x_px = p.x_px(preset.page.dpi)
                photo.y_px = p.y_px(preset.page.dpi)
                photo.width_px = p.width_px(preset.page.dpi)
                photo.height_px = p.height_px(preset.page.dpi)

        composed = PageComposer.compose(page)

        safe_project = safe_filename(self.project_name, fallback="PhotoBatch")
        out_name = f"{safe_project}_Pagina_{page.page_number:02d}"
        ext = ".jpg" if pil_format == "JPEG" else f".{pil_format.lower()}"
        out_name += ext

        out_path = self._resolve_output_path(out_name)
        composed = self._prepare_for_format(composed, pil_format)
        save_kwargs = {}
        if pil_format == "JPEG":
            save_kwargs["quality"] = self.quality
            if self.quality >= 90:
                save_kwargs["subsampling"] = 0

        save_kwargs["dpi"] = (preset.page.dpi, preset.page.dpi)
        composed.save(out_path, format=pil_format, **save_kwargs)

    def _resolve_output_path(self, out_name: str, source_path: str | None = None) -> Path:
        """
        Monta o caminho final dentro da pasta de destino, garantindo que ele
        não escape dela e que nenhum arquivo existente (inclusive o original) seja sobrescrito.
        """
        base_dir = Path(self.output_dir)
        candidate = base_dir / out_name
        if not is_within(base_dir, candidate):
            raise ValueError(f"Nome de arquivo de saída inválido: {out_name!r}")
        resolved = unique_path(candidate)
        if source_path and resolved.resolve() == Path(source_path).resolve():
            raise ValueError("Caminho de saída não pode sobrescrever o arquivo original.")
        return resolved

    @staticmethod
    def _prepare_for_format(image: Image.Image, pil_format: str) -> Image.Image:
        """JPEG não suporta transparência: achata sobre fundo branco."""
        if pil_format == "JPEG" and image.mode in ("RGBA", "LA", "P"):
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.getchannel("A"))
            return background
        if image.mode not in ("RGB", "RGBA", "L") and pil_format == "JPEG":
            return image.convert("RGB")
        return image

    def _ensure_smart_crop(
        self,
        item_id: str,
        image: Image.Image,
        state: ImageState,
        ratio_override: float | None = None,
        orientation_override: str | None = None,
        format_key_override: str | None = None,
    ) -> ImageState:
        """
        Garante um recorte inteligente para `ratio_override` / `self.target_ratio`,
        preservando sempre qualquer ajuste manual do operador (crop_source == 'manual').
        """
        eff_ratio = ratio_override if ratio_override is not None else self.target_ratio
        eff_orientation = orientation_override or self.orientation
        eff_key = format_key_override if format_key_override is not None else self.format_key

        if not eff_ratio:
            return state

        if state.crop_source == "manual" and state.crop is not None:
            return state

        if state.crop is not None and (not eff_key or state.crop_format_key == eff_key):
            return state

        w, h = image.size
        state_changed = False

        if not state.vision or state.vision.get("version") != VISION_VERSION:
            import cv2
            import numpy as np

            small = image.copy()
            small.thumbnail((640, 640), Image.Resampling.BILINEAR)
            rgb = np.array(small.convert("RGB"))
            bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
            face_det, subj_det = self._get_vision_detectors()
            faces = face_det.detect(bgr)
            subject = subj_det.detect(bgr)
            state.vision = self._composition_analyzer.analyze(faces, subject)
            state_changed = True

        crop_px = self._composition_analyzer.get_recommended_crop(
            state.vision, w, h, eff_ratio, orientation=eff_orientation
        )
        state.crop = CropState(
            x=crop_px["x"] / w,
            y=crop_px["y"] / h,
            width=crop_px["width"] / w,
            height=crop_px["height"] / h,
        )
        state.crop_source = "auto"
        if eff_key:
            state.crop_format_key = eff_key
        state_changed = True

        if state_changed:
            self.catalog_manager._repository.update_field(
                item_id, "metadata_json", state.to_json()
            )
        return state

    def _process_single_image(
        self,
        item_id: str,
        resize_to_print: bool = True,
        ratio_override: float | None = None,
        orientation_override: str | None = None,
        format_key_override: str | None = None,
    ):
        item_data = self.catalog_manager._repository.get_image_by_id(item_id)
        if not item_data:
            raise ValueError(f"Item {item_id} not found in catalog.")

        input_path = item_data.get("path")
        state_json = item_data.get("metadata_json")

        ext = Path(input_path).suffix.lower()
        if ext.startswith("."):
            ext = ext[1:]
        decoder = self.plugin_manager.get_decoder_for_extension(ext)
        if not decoder:
            raise ValueError(
                f"Formato não suportado: Não há plugin instalado capaz de ler a extensão '{ext}'."
            )

        img_qimage, orig_size, err = decoder.load_image(input_path)
        if not img_qimage:
            raise IOError(
                f"Falha ao decodificar a imagem {input_path} usando o plugin {decoder.name}: {err}"
            )

        icc_bytes = b""
        try:
            icc_bytes = bytes(img_qimage.colorSpace().iccProfile())
        except Exception:
            icc_bytes = b""

        from PIL.ImageQt import fromqimage

        image = fromqimage(img_qimage)
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGB")

        orig_w, orig_h = image.size
        state = ImageState.from_json(state_json) if state_json else ImageState()
        self.signals.current_file.emit(Path(input_path).name)

        fit_lower = self.fit_mode.lower()
        if "none" in fit_lower or "sem" in fit_lower:
            operations = [op for op in state.to_operations_list() if op.get("type") != "crop"]
            return self.processor.apply_operations(image, operations), input_path, icc_bytes

        if ("contain" in fit_lower or "conter" in fit_lower) and resize_to_print and self.width_cm and self.height_cm:
            operations = [op for op in state.to_operations_list() if op.get("type") != "crop"]
            adjusted = self.processor.apply_operations(image, operations)
            target_w, target_h = target_pixels_for_print(
                self.width_cm,
                self.height_cm,
                self.dpi,
                adjusted.size[0],
                adjusted.size[1],
                orientation=self.orientation,
            )
            contained = adjusted.copy()
            contained.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (target_w, target_h), (255, 255, 255))
            off_x = (target_w - contained.size[0]) // 2
            off_y = (target_h - contained.size[1]) // 2
            canvas.paste(contained, (off_x, off_y))
            return canvas, input_path, icc_bytes

        if ("center" in fit_lower or "central" in fit_lower) and state.crop_source != "manual":
            eff_ratio = ratio_override if ratio_override is not None else self.target_ratio
            if eff_ratio:
                crop_px = self._composition_analyzer.get_recommended_crop(
                    {"composition_mode": "center"}, orig_w, orig_h, eff_ratio,
                    orientation=(orientation_override or self.orientation),
                )
                state.crop = CropState(
                    x=crop_px["x"] / orig_w,
                    y=crop_px["y"] / orig_h,
                    width=crop_px["width"] / orig_w,
                    height=crop_px["height"] / orig_h,
                )
        else:
            state = self._ensure_smart_crop(
                item_id,
                image,
                state,
                ratio_override=ratio_override,
                orientation_override=orientation_override,
                format_key_override=format_key_override,
            )

        operations = state.to_operations_list()
        if resize_to_print and self.width_cm and self.height_cm:
            crop_ref_w = max(1, int(round(state.crop.width * orig_w))) if state.crop else orig_w
            crop_ref_h = max(1, int(round(state.crop.height * orig_h))) if state.crop else orig_h
            target_w, target_h = target_pixels_for_print(
                self.width_cm,
                self.height_cm,
                self.dpi,
                crop_ref_w,
                crop_ref_h,
                orientation=self.orientation,
            )
            operations.append({"type": "resize", "width": target_w, "height": target_h})

        processed_image = self.processor.apply_operations(image, operations)
        return processed_image, input_path, icc_bytes

    def _update_progress(self, current_index: int, total: int, start_time: float):
        elapsed = time.time() - start_time
        avg_time = elapsed / (current_index + 1)
        remaining = total - (current_index + 1)
        eta_seconds = int(avg_time * remaining)
        m, s = divmod(eta_seconds, 60)
        eta_str = f"{m:02d}:{s:02d}"
        self.signals.progress.emit(current_index + 1, total, eta_str)
