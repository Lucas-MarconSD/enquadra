"""
Core Catalog: Image Repository
==============================

Handles all direct database interactions for the image catalog.
"""
import logging
import sqlite3
from typing import List, Dict, Any, Optional

from models.image_item import ImageItem # We can reuse the model for structure

logger = logging.getLogger(__name__)

class ImageRepository:
    """
    Provides a data access layer for the 'images' table in the SQLite database.
    """

    def __init__(self, connection: sqlite3.Connection):
        self.conn = connection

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
        try:
            cursor = self.conn.cursor()
            cursor.execute(sql)
            return [row[0] for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"Failed to get all image IDs: {e}")
            return []
            
    def get_paginated_ids_and_thumbnails(self, offset: int, limit: int) -> List[Dict[str, str]]:
        """
        Retrieves a 'page' of image data, specifically the id, path, name and thumbnail path,
        ordered by path. This is for the virtualized gallery view.
        """
        sql = """
        SELECT id, path, name, thumbnail_path, width, height, metadata_json
        FROM images
        ORDER BY path
        LIMIT ? OFFSET ?;
        """
        results = []
        try:
            cursor = self.conn.cursor()
            cursor.row_factory = sqlite3.Row
            cursor.execute(sql, (limit, offset))
            for row in cursor.fetchall():
                results.append(dict(row))
        except sqlite3.Error as e:
            logger.error(f"Failed to get paginated results: {e}")
        return results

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
        try:
            cursor = self.conn.cursor()
            cursor.execute(sql, (value, image_id))
            self.conn.commit()
        except sqlite3.Error as e:
            logger.error(f"Failed to update field {field_name} for image {image_id}: {e}")

    def update_dimensions(self, image_id: str, width: int, height: int):
        """Updates stored width and height for an image record."""
        sql = "UPDATE images SET width = ?, height = ? WHERE id = ?;"
        try:
            cursor = self.conn.cursor()
            cursor.execute(sql, (int(width), int(height), image_id))
            self.conn.commit()
        except sqlite3.Error as e:
            logger.error(f"Failed to update dimensions for image {image_id}: {e}")

