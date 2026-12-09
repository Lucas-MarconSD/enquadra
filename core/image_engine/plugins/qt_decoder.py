from typing import Tuple, List, Optional
from PySide6.QtGui import QImage, QImageIOHandler, QImageReader
from PySide6.QtCore import QSize, Qt

from core.image_engine.image_decoder import ImageDecoder

# Limite de segurança: ~ 400 megapixels (um RAW de 100 MP cabe com folga).
MAX_IMAGE_PIXELS = 400_000_000

class QtImageDecoder(ImageDecoder):
    """
    Decodificador nativo baseado em QImageReader (PySide6).
    Equivalente ao PQCImagePluginQt do PhotoQt.
    Suporta formatos comuns (JPEG, PNG, BMP, etc.).
    """

    @property
    def name(self) -> str:
        return "QtDecoder"

    @property
    def supported_extensions(self) -> List[str]:
        # Em um cenário real, poderíamos ler QImageReader.supportedImageFormats()
        return ["jpg", "jpeg", "png", "bmp", "gif", "webp"]

    @property
    def supported_mimetypes(self) -> List[str]:
        return ["image/jpeg", "image/png", "image/bmp", "image/gif", "image/webp"]

    @property
    def is_thread_safe(self) -> bool:
        # QImageReader é seguro para uso em background threads desde que 
        # as instâncias não sejam compartilhadas entre threads.
        return True

    @staticmethod
    def _swaps_axes(transformation) -> bool:
        """True quando a orientação EXIF gira 90° ou 270° (troca largura e altura)."""
        return bool(transformation & QImageIOHandler.Transformation.TransformationRotate90)

    def load_size(self, path: str) -> Optional[QSize]:
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        if reader.canRead():
            size = reader.size()
            if size.isValid() and size.width() > 0 and size.height() > 0:
                return size.transposed() if self._swaps_axes(reader.transformation()) else size
        return None

    def load_image(self, path: str, requested_size: Optional[QSize] = None) -> Tuple[Optional[QImage], Optional[QSize], str]:
        reader = QImageReader(path)
        # Respeita a tag EXIF Orientation automaticamente ao ler dimensões e pixels.
        reader.setAutoTransform(True)
        
        if not reader.canRead():
            return None, None, f"QtDecoder não conseguiu ler a imagem: {reader.errorString()}"
            
        raw_size = reader.size()
        swaps = self._swaps_axes(reader.transformation())
        orig_size = raw_size.transposed() if (raw_size.isValid() and swaps) else raw_size
        
        # Rejeita imagens com dimensões absurdas (decompression bomb) antes de decodificar.
        if orig_size.isValid() and orig_size.width() * orig_size.height() > MAX_IMAGE_PIXELS:
            return None, orig_size, "Imagem excede o limite de pixels permitido."
        
        if requested_size and requested_size.isValid() and orig_size.isValid():
            # QImageReader aplica setScaledSize nas coordenadas brutas antes do autoTransform.
            if orig_size.width() > requested_size.width() or orig_size.height() > requested_size.height():
                target_visual = orig_size.scaled(requested_size, Qt.AspectRatioMode.KeepAspectRatio)
                reader.setScaledSize(target_visual.transposed() if swaps else target_visual)
                
        img = reader.read()
        
        if img.isNull():
            return None, orig_size, f"QtDecoder falhou no decode: {reader.errorString()}"
            
        return img, orig_size, ""
