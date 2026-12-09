"""
This module defines the worker responsible for loading image data from disk.
"""
from PySide6.QtCore import QObject, Signal, QRunnable
from PySide6.QtGui import QImage

class ImageLoaderSignals(QObject):
    """
    Defines the signals available from a running ImageLoaderWorker.
    
    Signals:
        finished: Emitted when the image has been successfully loaded.
        error: Emitted when an error occurs during loading.
    """
    finished = Signal(str, QImage)  # file_path, image_data
    error = Signal(str, str)        # file_path, error_message

class ImageLoaderWorker(QRunnable):
    """
    A QRunnable worker that loads an image from a given file path off the main thread.
    """
    def __init__(self, file_path: str):
        super().__init__()
        self.file_path = file_path
        self.signals = ImageLoaderSignals()

    def run(self):
        """
        Executes the long-running task. Loads the image and emits completion signals.
        """
        try:
            image = QImage(self.file_path)
            
            if image.isNull():
                self.signals.error.emit(
                    self.file_path, "Failed to load image: file may be corrupt or in an unsupported format."
                )
                return

            self.signals.finished.emit(self.file_path, image)
            
        except Exception as e:
            self.signals.error.emit(self.file_path, f"An unexpected error occurred: {e}")
