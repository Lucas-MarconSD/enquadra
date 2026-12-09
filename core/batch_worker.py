"""
Photo Batch Pro
================

Batch Worker: The QThread that executes processing tasks.
"""
import logging
import time
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal, QMutex, QWaitCondition

from .job_settings import JobSettings
from .pillow_image_exporter import PillowImageExporter
from .pillow_image_loader import PillowImageLoader
from .pipeline_result import PipelineResult
from .task_queue import TaskQueue
from models.image_item import ImageItem
from processors.pipeline import ProcessingPipeline

logger = logging.getLogger(__name__)


class BatchWorkerSignals(QObject):
    """Defines the signals available from a running BatchWorker."""
    progress_changed = Signal(str, int)      # image_id, percent
    item_started = Signal(str)               # image_id
    item_completed = Signal(str)             # image_id
    item_failed = Signal(str, str)           # image_id, error_message
    worker_finished = Signal(object)         # worker instance
    worker_error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)


class BatchWorker(QThread):
    """
    A QThread worker that processes images from a TaskQueue one by one.
    """
    def __init__(self, task_queue: TaskQueue, settings: JobSettings, parent: QObject | None = None):
        super().__init__(parent)
        self.task_queue = task_queue
        self.settings = settings
        self.signals = BatchWorkerSignals(parent=self)

        self._mutex = QMutex()
        self._wait_condition = QWaitCondition()
        self._is_paused = False
        self._is_stopped = False

    def run(self):
        """The main execution loop of the worker thread."""
        logger.info("BatchWorker thread started.")
        try:
            # Instantiate core components
            loader = PillowImageLoader()
            exporter = PillowImageExporter()
            pipeline = ProcessingPipeline(self.settings.processing)

            while not self._is_stopped:
                self._check_pause_and_stop()

                item = self.task_queue.next_task()
                if not item:
                    logger.debug("No more tasks in queue. Worker finishing.")
                    break  # No more tasks

                try:
                    self.signals.item_started.emit(item.id)
                    logger.info(f"Processing item: {item.name}")

                    # 1. Load Image
                    self.signals.progress_changed.emit(item.id, 10)
                    source_path = Path(item.path)
                    if not source_path.exists():
                        raise FileNotFoundError(f"Source file not found: {item.path}")
                    
                    self._check_pause_and_stop(item.id)
                    initial_image = loader.load(str(source_path))
                    self.signals.progress_changed.emit(item.id, 30)
                    
                    # 2. Process Image
                    self._check_pause_and_stop(item.id)
                    final_image = pipeline.execute(initial_image)
                    self.signals.progress_changed.emit(item.id, 70)
                    
                    # 3. Export Image
                    self._check_pause_and_stop(item.id)
                    result = PipelineResult(source_path=str(source_path), final_image=final_image)
                    exporter.export(result, self.settings.export)
                    self.signals.progress_changed.emit(item.id, 100)

                    self.signals.item_completed.emit(item.id)
                    logger.debug(f"Successfully completed: {item.name}")

                except InterruptedError:
                    self.signals.item_failed.emit(item.id, "Cancelled by user.")
                    logger.info(f"Item cancelled: {item.name}")
                    break
                except Exception as e:
                    logger.error(f"Failed to process {item.name}: {e}", exc_info=True)
                    self.signals.item_failed.emit(item.id, str(e))
        
        except Exception as e:
            logger.critical(f"An unexpected error occurred in BatchWorker: {e}", exc_info=True)
            self.signals.worker_error.emit(str(e))
        finally:
            logger.info("BatchWorker thread finished.")
            self.signals.worker_finished.emit(self)

    def _check_pause_and_stop(self, item_id: str | None = None):
        """Checks for pause/stop signals and waits or interrupts accordingly."""
        with self._mutex:
            while self._is_paused and not self._is_stopped:
                logger.debug("Worker paused. Waiting to resume.")
                self._wait_condition.wait(self._mutex)
            
            if self._is_stopped:
                logger.debug(f"Stop signal received during processing of item {item_id}.")
                raise InterruptedError("Batch processing was stopped.")

    def stop(self):
        """Stops the worker thread gracefully."""
        with self._mutex:
            self._is_stopped = True
            self._is_paused = False
            self._wait_condition.wakeAll()
    
    def pause(self):
        """Pauses the worker thread."""
        with self._mutex:
            self._is_paused = True

    def resume(self):
        """Resumes the worker thread if it's paused."""
        with self._mutex:
            if self._is_paused:
                self._is_paused = False
                self._wait_condition.wakeAll()
