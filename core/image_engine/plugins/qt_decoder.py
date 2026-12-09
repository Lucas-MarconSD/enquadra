from typing import Tuple, List, Optional
from PySide6.QtGui import QImage, QImageReader
from PySide6.QtCore import QSize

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

    def load_size(self, path: str) -> Optional[QSize]:
        reader = QImageReader(path)
        if reader.canRead():
            return reader.size()
        return None

    def load_image(self, path: str, requested_size: Optional[QSize] = None) -> Tuple[Optional[QImage], Optional[QSize], str]:
        reader = QImageReader(path)
        
        if not reader.canRead():
            return None, None, f"QtDecoder não conseguiu ler a imagem: {reader.errorString()}"
            
        orig_size = reader.size()
        
        # Rejeita imagens com dimensões absurdas (decompression bomb) antes de decodificar.
        if orig_size.isValid() and orig_size.width() * orig_size.height() > MAX_IMAGE_PIXELS:
            return None, orig_size, "Imagem excede o limite de pixels permitido."
        
        if requested_size and requested_size.isValid():
            # QImageReader pode dar downscale durante o decoding (muito eficiente)
            # Apenas fazemos downscale se a imagem for maior que o solicitado.
            if orig_size.width() > requested_size.width() and orig_size.height() > requested_size.height():
                reader.setScaledSize(requested_size)
                
        img = reader.read()
        
        if img.isNull():
            return None, orig_size, f"QtDecoder falhou no decode: {reader.errorString()}"
            
        return img, orig_size, ""
