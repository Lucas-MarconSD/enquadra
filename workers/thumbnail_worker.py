"""
Photo Batch Pro
================

Worker de Miniaturas: Um QRunnable para gerar miniaturas em um thread em segundo plano.
"""
import logging
import time

from PySide6.QtCore import QObject, Signal, QRunnable, QSize
from PySide6.QtGui import QImage, Qt

logger = logging.getLogger(__name__)

class ThumbnailWorkerSignals(QObject):
    """Define os sinais disponíveis de um ThumbnailWorker em execução."""
    finished = Signal(str, str, QSize, QImage, QSize, float)  # item_id, path, final_size, image, original_size, duration
    error = Signal(str, str)                   # item_id, error_message

class ThumbnailWorker(QRunnable):
    """
    Um worker QRunnable que carrega uma imagem de um caminho e cria uma miniatura.
    """
    def __init__(self, item_id: str, path: str, size: QSize):
        super().__init__()
        self.item_id = item_id
        self.path = path
        self.size = size
        self.signals = ThumbnailWorkerSignals()

    def run(self):
        """
        Carrega a imagem, cria uma miniatura redimensionada e emite um sinal.
        Isso é executado em um thread em segundo plano a partir do QThreadPool.
        """
        start_time = time.perf_counter()
        try:
            image = QImage(self.path)
            if image.isNull():
                self.signals.error.emit(self.item_id, "Failed to load image.")
                return

            original_size = image.size()

            scaled_image = image.scaled(
                self.size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            
            final_size = scaled_image.size()
            duration = time.perf_counter() - start_time
            self.signals.finished.emit(self.item_id, self.path, final_size, scaled_image, original_size, duration)
        except Exception as e:
            logger.error(f"Error generating thumbnail for {self.path}: {e}")
            self.signals.error.emit(self.item_id, str(e))
