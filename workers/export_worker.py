"""
Export Worker
=============

A QRunnable/QThread that processes and exports a batch of selected images.
"""
import logging
import os
import time
from pathlib import Path
from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from core.catalog.catalog_manager import CatalogManager
from core.image_engine.image_decoder import ImageDecoder
from core.image_engine.image_processor import ImageProcessor
from core.models.image_state import ImageState, CropState
from core.layout_engine.layout_manager import LayoutManager
from core.layout_engine.page_layout import PageLayout, PlacedPhoto
from core.layout_engine.placement import PlacementCalculator
from core.layout_engine.page_composer import PageComposer
from utils.path_safety import is_within, safe_filename, unique_path
from PIL import Image


logger = logging.getLogger(__name__)

class ExportWorkerSignals(QObject):
    """Signals for the export worker."""
    progress = Signal(int, int, str) # current, total, time_remaining
    item_processed = Signal(str, bool) # item_id, success
    finished = Signal(int, int) # success_count, error_count

class ExportWorker(QObject):
    """
    Worker that runs in the background to export images.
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
        project_name: str | None = None
    ):
        super().__init__()
        self.catalog_manager = catalog_manager
        self.selected_ids = selected_ids
        self.output_dir = output_dir
        self.output_format = output_format.lower() # e.g. 'jpeg', 'png', 'tiff 8-bit'
        self.quality = max(1, min(100, int(quality)))
        self.target_ratio = target_ratio
        self.name_pattern = name_pattern
        self.layout_preset_id = layout_preset_id
        self.project_name = project_name or "PhotoBatch"
        
        self.signals = ExportWorkerSignals()
        from core.image_engine.plugin_manager import PluginManager
        self.plugin_manager = PluginManager()
        self.processor = ImageProcessor()
        
        self.is_cancelled = False

    def cancel(self):
        """Signals the worker to stop processing."""
        self.is_cancelled = True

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
            
        if self.layout_preset_id:
            self._run_layout_mode(pil_format)
        else:
            self._run_individual_mode(pil_format)
            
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
                processed_image, input_path = self._process_single_image(item_id)
                
                original_name = Path(input_path).stem
                fallback_name = f"sem_titulo_{i+1:03d}"
                if not self.name_pattern.strip():
                    out_name = fallback_name
                else:
                    out_name = self.name_pattern.replace("{nome_original}", original_name)
                    if "{nome_original}" not in self.name_pattern:
                        # Sem placeholder, todos os itens teriam o mesmo nome e
                        # um sobrescreveria o outro: acrescenta um contador.
                        out_name = f"{out_name}_{i+1:03d}"
                # Sanitiza: remove separadores, '..', caminhos absolutos e nomes reservados.
                out_name = safe_filename(out_name, fallback=fallback_name)
                ext = ".jpg" if pil_format == "JPEG" else f".{pil_format.lower()}"
                if not out_name.lower().endswith(ext):
                    out_name += ext
                    
                out_path = self._resolve_output_path(out_name, source_path=input_path)
                
                processed_image = self._prepare_for_format(processed_image, pil_format)
                save_kwargs = {}
                if pil_format == "JPEG":
                    save_kwargs['quality'] = self.quality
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
            height_px=preset.page.height_px()
        )
        
        for i, item_id in enumerate(self.selected_ids):
            if self.is_cancelled:
                break
                
            try:
                processed_image, input_path = self._process_single_image(item_id)
                
                # Determine size based on the specific placement slot
                placement_idx = len(current_page.placed_photos)
                if placement_idx < len(placements):
                    p = placements[placement_idx]
                    photo_w = p.width_px(preset.page.dpi)
                    photo_h = p.height_px(preset.page.dpi)
                else:
                    photo_w = preset.photo.width_px(preset.page.dpi)
                    photo_h = preset.photo.height_px(preset.page.dpi)
                
                placed_photo = PlacedPhoto(
                    image=processed_image,
                    original_path=input_path,
                    original_name=Path(input_path).name,
                    item_id=item_id,
                    index=i,
                    x_px=0, y_px=0, width_px=photo_w, height_px=photo_h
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
                        height_px=preset.page.height_px()
                    )
                
                success_count += 1
                self.signals.item_processed.emit(item_id, True)
            except Exception as e:
                logger.error(f"Error exporting {item_id}: {e}", exc_info=True)
                error_count += 1
                self.signals.item_processed.emit(item_id, False)
                
            finally:
                self._update_progress(i, total, start_time)
                
        # Save remaining incomplete page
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
            save_kwargs['quality'] = self.quality
            
        # Ensure dpi is passed to save if supported
        save_kwargs['dpi'] = (preset.page.dpi, preset.page.dpi)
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

    def _process_single_image(self, item_id: str):
        item_data = self.catalog_manager._repository.get_image_by_id(item_id)
        if not item_data:
            raise ValueError(f"Item {item_id} not found in catalog.")
            
        input_path = item_data.get('path')
        state_json = item_data.get('metadata_json')
        
        ext = Path(input_path).suffix.lower()
        if ext.startswith('.'):
            ext = ext[1:]
        decoder = self.plugin_manager.get_decoder_for_extension(ext)
        if not decoder:
            raise ValueError(f"Formato não suportado: Não há plugin instalado capaz de ler a extensão '{ext}'.")
            
        img_qimage, orig_size, err = decoder.load_image(input_path)
        if not img_qimage:
            raise IOError(f"Falha ao decodificar a imagem {input_path} usando o plugin {decoder.name}: {err}")
            
        from PIL.ImageQt import fromqimage
        image = fromqimage(img_qimage)
        if image.mode != "RGB" and image.mode != "RGBA":
            image = image.convert("RGB")
            
        state = ImageState.from_json(state_json) if state_json else ImageState()
        
        if self.target_ratio:
            w, h = image.size
            current_ratio = w / h
            effective_ratio = self.target_ratio
            if (current_ratio >= 1.0 and effective_ratio < 1.0) or (current_ratio < 1.0 and effective_ratio >= 1.0):
                effective_ratio = 1.0 / effective_ratio
            
            crop_w, crop_h = 1.0, 1.0
            if current_ratio > effective_ratio:
                crop_w = (h * effective_ratio) / w
            else:
                crop_h = (w / effective_ratio) / h
                
            crop_x = (1.0 - crop_w) / 2
            crop_y = (1.0 - crop_h) / 2
            state.crop = CropState(x=crop_x, y=crop_y, width=crop_w, height=crop_h)
        
        operations = state.to_operations_list()
        processed_image = self.processor.apply_operations(image, operations)
        return processed_image, input_path

    def _update_progress(self, current_index: int, total: int, start_time: float):
        elapsed = time.time() - start_time
        avg_time = elapsed / (current_index + 1)
        remaining = total - (current_index + 1)
        eta_seconds = int(avg_time * remaining)
        m, s = divmod(eta_seconds, 60)
        eta_str = f"{m:02d}:{s:02d}"
        self.signals.progress.emit(current_index + 1, total, eta_str)
