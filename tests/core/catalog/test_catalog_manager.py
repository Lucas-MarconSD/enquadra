"""
Tests for the Core Catalog Manager
==================================
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from core.catalog.catalog_manager import CatalogManager
from models.image_item import ImageItem


class TestCatalogManager(unittest.TestCase):
    """
    Test suite for the CatalogManager.
    """

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.db_path = Path(self.test_dir) / "test_catalog.db"
        self.catalog = CatalogManager(database_path=self.db_path)

    def tearDown(self):
        self.catalog.close()
        shutil.rmtree(self.test_dir)

    def test_catalog_creation(self):
        """Tests if the database file is created upon initialization."""
        self.assertTrue(self.db_path.exists(), "Database file was not created.")

    def test_add_and_get_image(self):
        """Tests adding an image to the catalog and retrieving it."""
        image_path = "C:/test/image1.jpg"
        item = ImageItem(name="image1.jpg", path=image_path, extension=".jpg", size=1234)
        self.catalog.add_images([item])

        self.assertEqual(self.catalog.get_image_count(), 1)
        all_ids = self.catalog.get_all_image_ids()
        self.assertEqual(all_ids, [item.id])

        retrieved_image = self.catalog.get_image_data_by_id(item.id)
        self.assertIsNotNone(retrieved_image)
        self.assertEqual(retrieved_image["path"], image_path)
        self.assertEqual(retrieved_image["id"], item.id)

    def test_pagination(self):
        """Tests the offset/limit pagination logic of the catalog."""
        items = [
            ImageItem(
                name=f"image_{i:02d}.jpg",
                path=f"C:/test/image_{i:02d}.jpg",
                extension=".jpg",
                size=1000 + i,
            )
            for i in range(25)
        ]
        self.catalog.add_images(items)
        self.assertEqual(self.catalog.get_image_count(), 25)

        first_page = self.catalog.get_paginated_view_data(offset=0, limit=10)
        self.assertEqual(len(first_page), 10)
        self.assertEqual(first_page[0]["path"], "C:/test/image_00.jpg")

        last_page = self.catalog.get_paginated_view_data(offset=20, limit=10)
        self.assertEqual(len(last_page), 5)
        self.assertEqual(last_page[0]["path"], "C:/test/image_20.jpg")


if __name__ == "__main__":
    unittest.main()
