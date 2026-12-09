"""
Core Catalog: Image Repository
==============================

Handles all direct database interactions for the image catalog.
"""
import logging
import sqlite3
import threading
from typing import List, Dict, Any, Optional

from models.image_item import ImageItem # We can reuse the model for structure

logger = logging.getLogger(__name__)

class ImageRepository:
    """
    Provides a data access layer for the 'images' table in the SQLite database.
    """

    def __init__(self, connection: sqlite3.Connection):
        self.conn = connection
        self._lock = threading.RLock()
        self._closed = False

    def mark_closed(self) -> None:
        with self._lock:
            self._closed = True

    def add_or_update_image(self, item: ImageItem):
        """
        Inserts a new image record into the database or updates it if it exists.
        The decision is based on the 'path' field, which is unique.
        """
        sql = """
        INSERT INTO images (
            id, path, name, extension, size, width, height, created_date, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(path) DO UPDATE SET
            name=excluded.name,
            size=excluded.size,
            width=excluded.width,
            height=excluded.height,
            created_date=excluded.created_date,
            status=excluded.status;
        """
        with self._lock:
            if self._closed:
                return
            try:
                cursor = self.conn.cursor()
                cursor.execute(sql, (
                    item.id,
                    item.path,
                    item.name,
                    item.extension,
                    item.size,
                    item.dimensions[0],
                    item.dimensions[1],
                    item.created_date.isoformat() if item.created_date else None,
                    item.status.name
                ))
                self.conn.commit()
            except sqlite3.Error as e:
                logger.error(f"Failed to add or update image {item.path}: {e}")

    def get_image_by_id(self, image_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single image record by its ID."""
        sql = "SELECT * FROM images WHERE id = ?;"
        with self._lock:
            if self._closed:
                return None
            try:
                cursor = self.conn.cursor()
                cursor.row_factory = sqlite3.Row
                cursor.execute(sql, (image_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
            except sqlite3.Error as e:
                logger.error(f"Failed to get image by ID {image_id}: {e}")
                return None

    def get_images_by_ids(self, image_ids: List[str]) -> List[Dict[str, Any]]:
        """Retrieves multiple image records by their IDs."""
        if not image_ids:
            return []
        
        placeholders = ','.join('?' for _ in image_ids)
        sql = f"SELECT * FROM images WHERE id IN ({placeholders});"
        
        results = []
        with self._lock:
            if self._closed:
                return results
            try:
                cursor = self.conn.cursor()
                cursor.row_factory = sqlite3.Row
                cursor.execute(sql, image_ids)
                for row in cursor.fetchall():
                    results.append(dict(row))
            except sqlite3.Error as e:
                logger.error(f"Failed to get images by IDs: {e}")
        return results

    def get_all_image_paths_in_folder(self, folder_path: str) -> List[str]:
        """
        Retrieves a list of all image paths that are already in the database
        for a given folder. This is used to quickly find which files are new.
        """
        sql = "SELECT path FROM images WHERE path LIKE ? ESCAPE '!';"
        with self._lock:
            if self._closed:
                return []
            try:
                cursor = self.conn.cursor()
                # Escapa os curingas do LIKE (%, _) presentes no caminho da pasta,
                # para que sejam tratados como texto literal; o '%' final é o curinga desejado.
                escaped = (
                    folder_path.replace("!", "!!").replace("%", "!%").replace("_", "!_")
                )
                cursor.execute(sql, (f"{escaped}%",))
                return [row[0] for row in cursor.fetchall()]
            except sqlite3.Error as e:
                logger.error(f"Failed to get image paths for folder {folder_path}: {e}")
                return []

    def get_image_count(self) -> int:
        """Returns the total number of images in the catalog."""
        sql = "SELECT COUNT(*) FROM images;"
        with self._lock:
            if self._closed:
                return 0
            try:
                cursor = self.conn.cursor()
                cursor.execute(sql)
                return cursor.fetchone()[0]
            except sqlite3.Error as e:
                logger.error(f"Failed to get image count: {e}")
                return 0
            
    def get_all_image_ids(self) -> List[str]:
        """Returns a list of all image IDs in the catalog."""
        sql = "SELECT id FROM images;"
        with self._lock:
            if self._closed:
                return []
            try:
                cursor = self.conn.cursor()
                cursor.execute(sql)
                return [row[0] for row in cursor.fetchall()]
            except sqlite3.Error as e:
                logger.error(f"Failed to get all image IDs: {e}")
                return []
            
    def get_paginated_ids_and_thumbnails(self, offset: int, limit: int) -> List[Dict[str, Any]]:
        """
        Retrieves a 'page' of image data, ordered by path, for the virtualized gallery view.
        """
        return self.get_paginated_images(offset=offset, limit=limit, search_query="")

    def get_paginated_images(
        self, offset: int, limit: int, search_query: str = ""
    ) -> List[Dict[str, Any]]:
        """Recupera uma página do catálogo com suporte a busca segura por nome."""
        clean_q = (search_query or "").strip()
        if clean_q:
            escaped = clean_q.replace("!", "!!").replace("%", "!%").replace("_", "!_")
            sql = """
            SELECT id, path, name, extension, size, thumbnail_path, width, height, metadata_json
            FROM images
            WHERE name LIKE ? ESCAPE '!'
            ORDER BY path
            LIMIT ? OFFSET ?;
            """
            params = (f"%{escaped}%", limit, offset)
        else:
            sql = """
            SELECT id, path, name, extension, size, thumbnail_path, width, height, metadata_json
            FROM images
            ORDER BY path
            LIMIT ? OFFSET ?;
            """
            params = (limit, offset)

        results = []
        with self._lock:
            if self._closed:
                return results
            try:
                cursor = self.conn.cursor()
                cursor.row_factory = sqlite3.Row
                cursor.execute(sql, params)
                for row in cursor.fetchall():
                    results.append(dict(row))
            except sqlite3.Error as e:
                logger.error(f"Failed to get paginated results: {e}")
        return results

    def get_all_summaries(self, search_query: str = "") -> List[Dict[str, Any]]:
        """
        Retorna campos leves de todo o catálogo para filtragem virtualizada,
        contadores de qualidade e busca instantânea sem carregar imagens em memória.
        """
        clean_q = (search_query or "").strip()
        if clean_q:
            escaped = clean_q.replace("!", "!!").replace("%", "!%").replace("_", "!_")
            sql = """
            SELECT id, path, name, extension, size, thumbnail_path, width, height, metadata_json
            FROM images
            WHERE name LIKE ? ESCAPE '!'
            ORDER BY path;
            """
            params = (f"%{escaped}%",)
        else:
            sql = """
            SELECT id, path, name, extension, size, thumbnail_path, width, height, metadata_json
            FROM images
            ORDER BY path;
            """
            params = ()

        results = []
        with self._lock:
            if self._closed:
                return results
            try:
                cursor = self.conn.cursor()
                cursor.row_factory = sqlite3.Row
                cursor.execute(sql, params)
                for row in cursor.fetchall():
                    results.append(dict(row))
            except sqlite3.Error as e:
                logger.error(f"Failed to get catalog summaries: {e}")
        return results

    def delete_by_ids(self, image_ids: List[str]) -> int:
        """Remove registros apenas do catálogo SQLite, sem alterar arquivos no disco."""
        if not image_ids:
            return 0
        placeholders = ",".join("?" for _ in image_ids)
        sql = f"DELETE FROM images WHERE id IN ({placeholders});"
        with self._lock:
            if self._closed:
                return 0
            try:
                cursor = self.conn.cursor()
                cursor.execute(sql, image_ids)
                self.conn.commit()
                return cursor.rowcount
            except sqlite3.Error as e:
                logger.error(f"Failed to delete image records from catalog: {e}")
                return 0

    def update_field(self, image_id: str, field_name: str, value: Any):
        """
        Updates a single field for a given image ID.
        DANGEROUS: Ensure field_name is not from user input to avoid SQL injection.
        """
        # A simple whitelist to be safe
        allowed_fields = ["thumbnail_path", "preview_path", "metadata_json", "status"]
        if field_name not in allowed_fields:
            logger.error(f"Attempted to update a disallowed field: {field_name}")
            return

        sql = f"UPDATE images SET {field_name} = ? WHERE id = ?;"
        with self._lock:
            if self._closed:
                return
            try:
                cursor = self.conn.cursor()
                cursor.execute(sql, (value, image_id))
                self.conn.commit()
            except sqlite3.Error as e:
                logger.error(f"Failed to update field {field_name} for image {image_id}: {e}")

    def update_dimensions(self, image_id: str, width: int, height: int):
        """Updates stored width and height for an image record."""
        sql = "UPDATE images SET width = ?, height = ? WHERE id = ?;"
        with self._lock:
            if self._closed:
                return
            try:
                cursor = self.conn.cursor()
                cursor.execute(sql, (int(width), int(height), image_id))
                self.conn.commit()
            except sqlite3.Error as e:
                logger.error(f"Failed to update dimensions for image {image_id}: {e}")

