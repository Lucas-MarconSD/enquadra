"""
Photo Batch Pro
================

Batch Controller: Manages batch processing workers and queue state.
"""
import logging
import threading
from typing import List

from PySide6.QtCore import QObject, Signal

from .batch_worker import BatchWorker
from .job_settings import JobSettings
from .task_queue import TaskQueue
from models.image_item import ImageStatus
from services.queue_manager import QueueManager

logger = logging.getLogger(__name__)


class BatchController(QObject):
    """
    Orchestrates the batch processing of images.

    This class creates and manages a pool of BatchWorker threads,
    feeds them tasks, and reports overall progress. It listens to
    worker signals to update the state of each ImageItem via the
    QueueManager.
    """
    batch_started = Signal()
    batch_finished = Signal()
    batch_progress = Signal(int, int)  # items_processed, total_items

    def __init__(self, queue_manager: QueueManager, num_workers: int = 4, parent: QObject | None = None):
        super().__init__(parent)
        self.queue_manager = queue_manager
        self.num_workers = num_workers

        self._workers: List[BatchWorker] = []
        self._task_queue: TaskQueue | None = None
        self._job_settings: JobSettings | None = None
        self._is_running = False
        self._is_paused = False
        self._items_to_process = 0
        self._items_processed = 0
        self._lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        """Returns True if a batch is currently running."""
        with self._lock:
            return self._is_running

    @property
    def is_paused(self) -> bool:
        """Returns True if the batch is paused."""
        with self._lock:
            return self._is_paused

    def start_batch(self, settings: JobSettings):
        """
        Starts a new batch processing job.
        It creates a task queue from the selected items in the QueueManager
        and starts the worker threads.
        """
        if self._is_running:
            logger.warning("Batch is already running.")
            return

        items_to_process = self.queue_manager.get_selected_items()
        if not items_to_process:
            logger.info("No items selected for batch processing.")
            self.batch_finished.emit()
            return

        logger.info(f"Starting batch processing for {len(items_to_process)} items with {self.num_workers} workers.")

        with self._lock:
            self._is_running = True
            self._is_paused = False
            self._items_processed = 0
            self._items_to_process = len(items_to_process)
            self._job_settings = settings
            self._workers = []

        for item in items_to_process:
            self.queue_manager.set_processing_state(item.id, ImageStatus.PENDING)

        self._task_queue = TaskQueue(items_to_process)

        self.batch_started.emit()
        self.batch_progress.emit(0, self._items_to_process)

        for i in range(self.num_workers):
            worker = BatchWorker(self._task_queue, self._job_settings, self)
            worker.signals.item_started.connect(self._on_item_started)
            worker.signals.item_completed.connect(self._on_item_completed)
            worker.signals.item_failed.connect(self._on_item_failed)
            worker.signals.progress_changed.connect(self.queue_manager.update_progress)
            worker.signals.worker_finished.connect(lambda w: self._on_worker_finished(w))
            with self._lock:
                self._workers.append(worker)
            worker.start()
            logger.debug(f"Worker {i+1} started.")

    def stop_batch(self):
        """Requests all workers to stop gracefully."""
        if not self._is_running:
            return

        logger.info("Stopping batch processing...")
        with self._lock:
            for worker in self._workers:
                worker.stop()

    def pause_batch(self):
        """Pauses all running workers."""
        if not self._is_running or self._is_paused:
            return
        logger.info("Pausing batch processing.")
        with self._lock:
            self._is_paused = True
            for worker in self._workers:
                worker.pause()

    def resume_batch(self):
        """Resumes all paused workers."""
        if not self._is_running or not self._is_paused:
            return
        logger.info("Resuming batch processing.")
        with self._lock:
            self._is_paused = False
            for worker in self._workers:
                worker.resume()

    def _on_item_started(self, item_id: str):
        self.queue_manager.set_processing_state(item_id, ImageStatus.PROCESSING)

    def _on_item_completed(self, item_id: str):
        self.queue_manager.mark_completed(item_id)
        self._update_overall_progress()

    def _on_item_failed(self, item_id: str, error_message: str):
        self.queue_manager.mark_failed(item_id, error_message)
        self._update_overall_progress()

    def _update_overall_progress(self):
        with self._lock:
            self._items_processed += 1
            self.batch_progress.emit(self._items_processed, self._items_to_process)

    def _on_worker_finished(self, worker: BatchWorker):
        """Handles worker finished signal. Removes worker and checks if batch is complete."""
        with self._lock:
            if worker in self._workers:
                self._workers.remove(worker)
                logger.debug(f"A worker has finished. {len(self._workers)} remaining.")

            if not self._workers and self._is_running:
                self._cleanup_batch()

    def _cleanup_batch(self):
        """Called when all workers have finished."""
        logger.info("All batch workers have finished.")
        self._is_running = False
        self._is_paused = False
        self._job_settings = None
        self._task_queue = None
        self.batch_finished.emit()

    def shutdown(self, timeout_ms: int = 30000) -> bool:
        """
        Gracefully shuts down the batch controller and waits for all workers to finish.
        
        Args:
            timeout_ms: Maximum time in milliseconds to wait for workers to finish.
        
        Returns:
            True if all workers finished successfully, False if timeout occurred.
        """
        import time
        from PySide6.QtCore import QElapsedTimer
        
        logger.info("BatchController shutting down...")
        
        # If batch is running, stop it
        if self._is_running:
            self.stop_batch()
            logger.info("Batch processing stopped. Waiting for workers to finish...")
        
        # Wait for all workers to finish with timeout
        elapsed_timer = QElapsedTimer()
        elapsed_timer.start()
        timeout_seconds = timeout_ms / 1000.0
        
        while True:
            with self._lock:
                if not self._workers:
                    logger.info("All workers have finished.")
                    self._is_running = False
                    self._is_paused = False
                    self._task_queue = None
                    return True
                
                remaining_workers = len(self._workers)
            
            # Check timeout
            if elapsed_timer.elapsed() > timeout_ms:
                logger.warning(f"Timeout waiting for {remaining_workers} workers to finish. Force closing.")
                return False
            
            # Sleep briefly to avoid busy-waiting
            time.sleep(0.1)